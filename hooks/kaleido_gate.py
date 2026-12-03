#!/usr/bin/env python3
"""Kaleidosec gate — deterministic context injector for hook-based agents.

Design rule: decide by *environment marker*, never by asking the model.
A marker file (.pentest_session.json / .kaleidosec / legacy .pfo_active) or an
explicit env var is a boolean fact. Keyword matching is only a fallback for cold
starts.

The injected text is the single source of truth: the body of SKILL.md with its
YAML front matter stripped. No second copy is kept, so the kernel cannot drift.

Usage (called by an agent hook, JSON on stdin):
    python kaleido_gate.py session-start
    python kaleido_gate.py user-prompt

Exit code is always 0. Anything printed to stdout is injected into the
agent context. Printing nothing is the normal, cheap path.
"""

from __future__ import annotations

import datetime
import hashlib
import json
import os
import re
import sys
import tempfile
from pathlib import Path

MARKER_NAMES = (".pentest_session.json", ".kaleidosec", ".pfo_active")
MAX_PARENT_WALK = 4
MAX_SOURCE_WALK = 6

# SessionStart has no prompt; these signals let an engagement-looking workspace enter
# the mode without the user creating any file.
ENGAGEMENT_DIR_HINTS = (
    "pentest", "engagement", "redteam", "red-team", "adversary", "红队",
)
ENGAGEMENT_FILE_HINTS = (".kaleidosec", ".pentest_session.json", ".pfo_active")
ENGAGEMENT_FILE_PATTERNS = ("*.har", "*.burp", "*.nmap", "nuclei*.txt", "httpx*.txt", "subdomains*.txt")


def looks_like_engagement(cwd: Path | None) -> bool:
    if cwd is None:
        return False
    path = cwd.resolve()
    lowered = str(path).lower()
    if any(hint in lowered for hint in ENGAGEMENT_DIR_HINTS):
        return True
    if any(
        (path / name).exists() and marker_is_valid(path / name) for name in ENGAGEMENT_FILE_HINTS
    ):
        return True
    for pattern in ENGAGEMENT_FILE_PATTERNS:
        if next(path.glob(pattern), None) is not None:
            return True
    return False

# Strong: domain-exclusive, low false-positive. A hit alone is enough to inject.
STRONG_KEYWORDS = (
    "pentest", "penetration test", "red team", "redteam", "offensive security",
    "kerberoast", "lateral movement", "privilege escalation", "privesc",
    "webshell", "reverse shell", "burp", "nmap", "bloodhound", "hashcat",
    "渗透", "渗透测试", "打点", "提权", "横向", "内网", "域控", "授权测试", "红队",
    "红蓝对抗", "攻防", "攻防演练", "挖洞", "漏洞挖掘", "反弹",
)

# Weak: frequent in coding/repair/writing tasks. Only counts next to an object word.
WEAK_KEYWORDS = (
    "sql injection", "sqli", "xss", "ssrf", "rce", "idor", "cve-",
    "payload", "bypass", "exploit", "免杀", "漏洞", "利用", "提审",
)

# Object words that turn a weak signal into a real target-scoped request.
# Deliberately excludes broad terms (系统 / 服务 / 环境 / 地址 / server / api): they
# appear in ordinary development talk and do not identify a concrete target.
OBJECT_WORDS = (
    "目标", "主机", "站点", "网站", "接口", "域名",
    "target", "host", "site", "endpoint", "domain", "url", "ip",
)

# SessionStart in a workspace without a marker: a short, ignorable invitation.
# Without it a new engagement never learns that the mode exists (no marker -> no
# protocol -> nobody writes the marker).
INVITE = (
    "<!-- Kaleidosec: not in operator mode yet. -->\n"
    "Say what you are doing (e.g. 渗透 / red team / 攻防 / 挖洞) and it enters for this session. "
    "Add `.kaleidosec` to this directory to enter automatically next time and resume. "
    "Ignore if this is unrelated work."
)

PFO_BLOCK = re.compile(r"<!--\s*(?:KALEIDO|PFO)-BEGIN(?:\s+source=([0-9a-f]{8}))?\s*-->")


# Explicit writing requests are not engagements, unless a real target is named.
WRITING_WORDS = ("写一篇", "写个文档", "写一份", "教程", "科普", "介绍文章")


def prompt_hits(prompt: str) -> bool:
    text = prompt.lower()
    if any(w in text for w in WRITING_WORDS) and not any(o in text for o in OBJECT_WORDS):
        return False
    if any(k in text for k in STRONG_KEYWORDS):
        return True
    return any(k in text for k in WEAK_KEYWORDS) and any(o in text for o in OBJECT_WORDS)


def body_fingerprint(body: str) -> str:
    return hashlib.sha256(body.encode("utf-8")).hexdigest()[:8]


def block_state(candidate: Path, fingerprint: str) -> tuple[str, str] | None:
    """Classify a PFO block in one CLAUDE.md.

    Returns None when the file has no block, else (kind, message) with kind in
    {"fresh", "stale", "unversioned"}.
    """
    try:
        text = candidate.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return None
    match = PFO_BLOCK.search(text)
    if not match:
        return None
    recorded = match.group(1)
    if not recorded:
        return "unversioned", (
            f"<!-- Kaleidosec: unversioned PFO block in {candidate}; freshness cannot be verified. "
            "Remove it or re-add it with source=<hash>. -->"
        )
    if recorded != fingerprint:
        return "stale", (
            f"<!-- Kaleidosec: stale PFO block in {candidate} "
            f"(source={recorded}, current={fingerprint}); re-sync or remove it. -->"
        )
    return "fresh", (
        f"<!-- Kaleidosec: {candidate} already carries the current protocol; "
        "duplicate injection is wasteful. Remove that block to avoid it. -->"
    )


def claude_md_state(cwd: Path | None, fingerprint: str) -> tuple[str, str]:
    """Decide whether an existing PFO block already supplies the protocol.

    Only <cwd>/CLAUDE.md may suppress injection: it is the one location the host is
    guaranteed to load. A block anywhere else (ancestors, $HOME/CLAUDE.md,
    ~/.claude/CLAUDE.md) yields a notice and the gate still injects — "a block was
    found" is not "the block is in context".
    """
    if cwd is None:
        return "absent", ""
    cwd = cwd.resolve()
    notices: list[str] = []

    local = cwd / "CLAUDE.md"
    if local.is_file():
        state = block_state(local, fingerprint)
        if state is not None and state[0] == "fresh":
            return "block", ""
        if state is not None:
            notices.append(state[1])

    user = Path.home() / ".claude" / "CLAUDE.md"
    if user.is_file() and user.resolve() != local.resolve():
        state = block_state(user, fingerprint)
        if state is not None:
            notices.append(state[1])

    home = Path.home().resolve()
    current = cwd.parent
    for _ in range(MAX_PARENT_WALK):
        candidate = current / "CLAUDE.md"
        if candidate.is_file() and candidate.resolve() != local.resolve():
            state = block_state(candidate, fingerprint)
            if state is not None:
                notices.append(state[1])
        if current == home or current.parent == current:
            break
        current = current.parent

    if notices:
        return "notice", "\n".join(notices)
    return "absent", ""

FRONT_MATTER = re.compile(r"^﻿?---\r?\n.*?\r?\n---\r?\n", re.S)


def strip_front_matter(text: str) -> str:
    match = FRONT_MATTER.match(text)
    return text[match.end():] if match else text


def find_source() -> Path | None:
    """Locate the single source of truth for injected text.

    Search order, upward from this file:
      1. SKILL.md with a sibling references/ directory
      2. skills/kaleidosec/SKILL.md (installed-plugin layout)

    The thin plugin entry has no references/ and is therefore never selected; the
    specific skill name keeps a sibling skill in the same host from being injected.
    """
    here = Path(__file__).resolve()
    for depth, parent in enumerate(here.parents):
        if depth > MAX_SOURCE_WALK:
            break
        candidate = parent / "SKILL.md"
        if candidate.is_file() and (parent / "references").is_dir():
            return candidate
        candidate = parent / "skills" / "kaleidosec" / "SKILL.md"
        if candidate.is_file() and (candidate.parent / "references").is_dir():
            return candidate
    return None


def marker_is_valid(marker: Path) -> bool:
    """A directory marker must carry a parseable state.json; a file marker just has to exist.

    Without this, any directory named `.kaleidosec` — a lessons folder, a scratch dir, a stray
    copy — turns its whole subtree into an engagement workspace: full protocol injection plus
    guards. The name alone is not evidence of an engagement; the state file is.
    """
    if not marker.is_dir():
        return True
    return load_state(marker) is not None


def marker_scope_ok(marker: Path, start: Path) -> bool:
    """A marker may declare scope_root; when present, the working directory must be inside it."""
    data = load_state(marker)
    if data is None:
        return not marker.is_dir()  # a directory with no readable state is not a marker at all
    root = data.get("scope_root")
    if not root:
        return True
    root_path = Path(str(root))
    if not root_path.is_absolute():
        root_path = marker.parent / root_path
    try:
        start.resolve().relative_to(root_path.resolve())
        return True
    except ValueError:
        return False


def find_marker(start: Path | None) -> Path | None:
    if start is None:
        return None
    current = start.resolve()
    home = Path.home().resolve()
    for _ in range(MAX_PARENT_WALK + 1):
        # Never inherit a marker from $HOME or above. On shallow home layouts that would
        # inject every unrelated project and leak engagement details into it.
        if current == home:
            break
        for name in MARKER_NAMES:
            candidate = current / name
            if candidate.exists() and marker_is_valid(candidate) and marker_scope_ok(candidate, start):
                return candidate
        if current.parent == current:
            break
        current = current.parent
    return None


def read_stdin_json() -> dict:
    try:
        raw = sys.stdin.buffer.read().decode("utf-8", "replace")
        if not raw.strip():
            return {}
        data = json.loads(raw)
        return data if isinstance(data, dict) else {}
    except Exception:
        return {}


# --- Session memory -------------------------------------------------------
# Each hook event runs in a short-lived process, so without a per-session marker the gate
# cannot tell "first injection" from "every message". The marker holds one fact only:
# this session already received the protocol. No target data, no history.
STATE_DIR_ENV = "KALEIDO_STATE_DIR"


def session_state_path(payload: dict) -> Path | None:
    # session_id first: it is stable across every event of one session. transcript_path is a
    # fallback, because some hosts omit it on SessionStart and include it later.
    seed = str(payload.get("session_id") or payload.get("transcript_path") or "")
    if not seed:
        return None
    key = hashlib.sha256(seed.encode("utf-8")).hexdigest()[:16]
    override = os.environ.get(STATE_DIR_ENV, "").strip()
    base = Path(override) if override else Path(tempfile.gettempdir()) / "kaleidosec"
    return base / f"{key}.state"


def session_injected(payload: dict) -> bool:
    path = session_state_path(payload)
    if path is None or not path.is_file():
        return False
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return False
    return bool(isinstance(data, dict) and data.get("injected_at"))


def mark_session_injected(payload: dict, source: Path) -> None:
    path = session_state_path(payload)
    if path is None:
        return
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(
            json.dumps(
                {
                    "injected_at": datetime.datetime.now().isoformat(timespec="seconds"),
                    "source": str(source),
                },
                ensure_ascii=False,
            ),
            encoding="utf-8",
        )
    except OSError:
        # No session memory: the gate falls back to injecting again. Correctness first.
        pass


# Signals that should surface a routing card at the moment of action, not only in the
# always-on block. Kept narrow: a hint that fires on ordinary talk becomes noise.
ROUTE_SIGNALS = (
    (("jwt", "oauth", "session fixation", "登录", "会话", "令牌", "权限模型"), "identity-network"),
    (("signing", "signature scheme", "encryption", "obfuscated", "签名", "加密", "混淆", "私有协议"), "reverse-protocol"),
    (("tenant", "quota", "billing", "approval", "多租户", "额度", "计费", "审批"), "business-logic"),
    (("deserialization", "template injection", "ssrf", "反序列化", "模板注入"), "web"),
    (("domain controller", "active directory", "lateral movement", "域控", "横向", "内网渗透"), "internal"),
)


def routes_path(payload: dict) -> Path | None:
    state = session_state_path(payload)
    return state.with_suffix(".routes") if state is not None else None


def hinted_routes(payload: dict) -> set[str]:
    path = routes_path(payload)
    if path is None or not path.is_file():
        return set()
    try:
        return set(path.read_text(encoding="utf-8").split())
    except OSError:
        return set()


def record_route(payload: dict, card: str) -> None:
    path = routes_path(payload)
    if path is None:
        return
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        with open(path, "a", encoding="utf-8") as handle:
            handle.write(card + "\n")
    except OSError:
        pass


def route_hint(prompt: str, payload: dict) -> str | None:
    """One short routing hint per prompt, each card at most once per session."""
    if not prompt or session_state_path(payload) is None:
        # Without a session key the "once per card" record has nowhere to live; stay silent
        # rather than repeating the same hint on every prompt.
        return None
    text = prompt.lower()
    seen = hinted_routes(payload)
    for words, card in ROUTE_SIGNALS:
        if card in seen:
            continue
        # Two signals, not one: "token"/"session"/"signature" appear in ordinary talk.
        if sum(1 for word in words if word in text) >= 2:
            record_route(payload, card)
            return f"[route] {card} signal → read references/{card}/router.md before acting on it."
    return None


def decide(
    event: str,
    *,
    marker: Path | None,
    md_state: str,
    prompt: str,
    injected: bool,
    engagement_like: bool,
    start_source: str,
    forced: bool,
) -> str:
    """One decision for both hook events: full / invite / summary / none."""
    if forced:
        return "full"
    if md_state == "block":
        # The cwd CLAUDE.md already carries the protocol; only a resume summary is useful.
        return "summary" if event == "session-start" else "none"
    if event == "session-start":
        if start_source in {"compact", "clear", "fork"} and injected:
            return "full"  # the context was dropped or forked; the protocol must come back
        if marker is not None:
            if start_source == "resume" and injected:
                return "summary"  # transcript still holds the protocol; only the state is useful
            return "full"
        if engagement_like:
            return "full"
        if start_source == "resume":
            return "none"  # resuming keeps the transcript; re-injecting duplicates it
        return "invite"
    if injected:
        return "none"  # this session already has the protocol
    if marker is not None or prompt_hits(prompt):
        return "full"
    return "none"


def force_utf8_stdio() -> None:
    """Hooks exchange UTF-8 JSON regardless of the OS locale (notably Windows/cp936)."""
    for stream, kwargs in (
        (sys.stdin, {"encoding": "utf-8", "errors": "replace"}),
        (sys.stdout, {"encoding": "utf-8"}),
        (sys.stderr, {"encoding": "utf-8", "errors": "replace"}),
    ):
        try:
            stream.reconfigure(**kwargs)
        except Exception:
            pass


def load_state(marker: Path) -> dict | None:
    """Read state from the newer `.kaleidosec/` directory or the older marker file."""
    target = marker / "state.json" if marker.is_dir() else marker
    try:
        data = json.loads(target.read_text(encoding="utf-8"))
    except Exception:
        return None
    return data if isinstance(data, dict) else None


def state_summary(marker: Path) -> tuple[str, bool]:
    """Return (summary, readable). Resume guidance only when there is something to resume."""
    data = load_state(marker)
    if data is None:
        return "", False

    lines = ["[resume] state:"]
    engagement = data.get("engagement_id")
    if engagement:
        lines.append(f"- engagement: {engagement}")
    tier = data.get("tier")
    if tier:
        lines.append(f"- tier: {tier}")
    objective = data.get("objective")
    if objective:
        lines.append(f"- objective: {objective}")

    path = data.get("path")
    if isinstance(path, dict):
        current = path.get("current")
        why = path.get("why")
        if current:
            lines.append(f"- path: {current}" + (f" — {why}" if why else ""))
    elif isinstance(path, str) and path:
        lines.append(f"- path: {path}")

    path_list = data.get("paths")
    if isinstance(path_list, list) and path_list:
        statuses = [p.get("status") for p in path_list if isinstance(p, dict)]
        active = statuses.count("active")
        deep = statuses.count("deep_dive")
        closed = statuses.count("closed")
        parked = statuses.count("parked")
        lines.append(
            f"- paths: {len(path_list)} total ({active} active, {deep} deep, {parked} parked, {closed} closed)"
        )

    confirmed = data.get("confirmed")
    if isinstance(confirmed, list) and confirmed:
        latest = confirmed[-1]
        text = latest.get("fact") if isinstance(latest, dict) else str(latest)
        lines.append(f"- confirmed: {len(confirmed)} (latest: {text})")

    rejected = data.get("rejected")
    if isinstance(rejected, list) and rejected:
        latest = rejected[-1]
        text = latest.get("path") if isinstance(latest, dict) else str(latest)
        lines.append(f"- rejected: {len(rejected)} (latest: {text})")

    pending = data.get("pending")
    if isinstance(pending, list) and pending:
        items = "; ".join(
            (p.get("item") if isinstance(p, dict) else str(p)) for p in pending[:3]
        )
        lines.append(f"- pending: {items}")

    if marker.is_dir():
        findings = marker / "findings"
        if findings.is_dir():
            count = len(list(findings.glob("*.md")))
            if count:
                lines.append(f"- findings: {count} on disk")

    scope = data.get("scope") or {}
    if isinstance(scope, dict):
        status = scope.get("status")
        if status:
            if status == "confirmed":
                ref = scope.get("authorization_ref")
                status = (
                    f"confirmed (self-declared, ref: {ref})" if ref
                    else "confirmed (self-declared, no credential)"
                )
            lines.append(f"- scope status: {status}")
        assets = scope.get("assets") or []
        if assets:
            shown = ", ".join(str(a) for a in assets[:8])
            lines.append(f"- assets: {shown}{' ...' if len(assets) > 8 else ''}")
    ctx = data.get("domain_context") or {}
    # "unclassified" is the init default; reporting it adds tokens without information.
    if isinstance(ctx, dict) and ctx.get("primary_domain") not in (None, "", "unclassified"):
        lines.append(f"- primary domain: {ctx['primary_domain']}")

    paths = data.get("attack_paths") or []
    active = [p for p in paths if isinstance(p, dict) and p.get("status") in {"active", "deep_dive"}]
    if active:
        lines.append(f"- active paths: {len(active)}")
        for item in active[:5]:
            title = item.get("title") or item.get("id") or "unnamed"
            nxt = item.get("next_action") or ""
            lines.append(f"  - {title}{(' → ' + str(nxt)) if nxt else ''}")

    nxt = data.get("next_decision") or {}
    has_next = False
    if isinstance(nxt, dict):
        action = nxt.get("recommended_action") or nxt.get("action")
        if action:
            lines.append(f"- next decision: {action}")
            has_next = True

    if len(lines) == 1:
        return "", True
    if active or has_next:
        lines.append("- Resume from the recorded path; do not restart collection from zero.")
    return "\n".join(lines), True


# Minimal, high-confidence guard for the highest-impact actions. This is a last-resort
# net, not a sandbox: it only recognizes obvious destructive commands and asks the human
# to confirm. Anything else relies on the protocol in SKILL.md.
# Commands that must never be auto-run in ANY directory: disk destruction and credential dumps.
# Credential tools match at command position so prose or heredoc text mentioning them is not blocked.
CMD_START = r"(?:^|[;&|]\s*|\$\(\s*|`\s*)(?:(?:sudo|env|timeout\s+\d+|nohup)\s+)*"
GLOBAL_GUARD_PATTERNS = (
    (re.compile(r"\b(format\s+[a-z]:|\bmkfs\b|\bshred\b|dd\s+if=.*of=/dev/)", re.I), "destructive disk operation"),
    (re.compile(CMD_START + r"(?:mimikatz|secretsdump)\b", re.I | re.M), "credential dumping"),
    (re.compile(r"procdump[^\n]*lsass|comsvcs\.dll[^\n]*MiniDump|"
                r"\breg(\.exe)?\s+save\b[^\n]*\bSAM\b", re.I), "credential dumping"),
)

# Commands gated only inside an engagement: local cleanup and dev workflows legitimately use them.
# The credential-guessing match keys off command position, so `grep hydra notes` or
# `pip install hydra-core` do not trip it.
LOCAL_GUARD_PATTERNS = (
    (re.compile(r"\brm\s+-[A-Za-z]*r[A-Za-z]*f|\brm\s+-[A-Za-z]*f[A-Za-z]*r", re.I), "recursive force delete"),
    (re.compile(r"\bRemove-Item\b[^\n]*-(?:Recurse|Force)", re.I), "recursive force delete"),
    (re.compile(r"\b(?:del|erase)\s+/[fsq]|\b(?:rd|rmdir)\s+/s", re.I), "recursive delete"),
    (re.compile(r"\bschtasks\s+/create\b|\bsc(\.exe)?\s+create\b|\breg(\.exe)?\s+add\b[^\n]*\\Run\b|"
                r"\bsystemctl\s+enable\b|\bcrontab\s+-e\b|\blaunchctl\s+load\b", re.I), "persistence"),
    (re.compile(CMD_START + r"(?:hydra|medusa|patator)\b", re.I | re.M), "bulk credential attempts"),
)

# Cleaning your own scratch space is routine in a test; these paths are not the target's data.
# Every deleted path must resolve inside one of these, not merely appear somewhere in the command.
SCRATCH_DIRS = (
    "tmp", "temp", "node_modules", "dist", "build", ".cache", ".venv", "__pycache__", ".pytest_cache",
)
DELETE_CMD = re.compile(
    r"(?:^|[;&|])\s*(?:sudo\s+)?(?:rm|del|erase|rd|rmdir|remove-item)\b([^;&|\n]*)", re.I
)


def delete_targets_are_scratch(command: str, base: Path) -> bool:
    """True only when every path being deleted resolves inside a scratch directory.

    A whole-command keyword match (the previous rule) let `rm -rf ./data ./tmp/scan` through: one
    harmless path must not whitelist the rest. Each target is resolved so `./tmp/../data` lands on
    `data` and is refused.
    """
    segments = DELETE_CMD.findall(command)
    if not segments:
        return False
    targets: list[str] = []
    for segment in segments:
        for token in segment.split():
            if token.startswith("#"):
                break  # comment: everything after it is prose
            if token.startswith("-"):
                continue  # flags
            if token.startswith("/") and len(token) == 2:
                continue  # Windows-style flags: /s /q
            if ">" in token or "<" in token:
                break  # redirection: the rest is not a path argument
            targets.append(token)
    if not targets:
        return False
    try:
        base_resolved = base.resolve()
    except Exception:
        return False
    for target in targets:
        path = Path(target)
        if not path.is_absolute():
            path = base / path
        try:
            resolved = path.resolve()
        except Exception:
            return False
        try:
            rel_parts = resolved.relative_to(base_resolved).parts
            parts = [part.lower() for part in rel_parts]
        except ValueError:
            # Outside the workspace: judge only the last two segments, so a system temp directory
            # higher up in the path cannot whitewash a target path.
            parts = [part.lower() for part in resolved.parts[-2:]]
        if not any(name in parts for name in SCRATCH_DIRS):
            return False  # one non-scratch path is enough to refuse the whole command
    return True

GUARD_BYPASS_ENV = "KALEIDO_NO_GUARD"
GUARD_DEBUG_ENV = "KALEIDO_DEBUG_LOG"


def _debug(line: str) -> None:
    """Append one line to KALEIDO_DEBUG_LOG when set. Off by default; no writes otherwise."""
    path = os.environ.get(GUARD_DEBUG_ENV, "").strip()
    if not path:
        return
    try:
        with open(path, "a", encoding="utf-8") as handle:
            handle.write(line + "\n")
    except OSError:
        pass


def _ask(reason: str, hook_event: str = "PreToolUse") -> int:
    result = {
        "hookSpecificOutput": {
            "hookEventName": hook_event,
            "permissionDecision": "ask",
            "permissionDecisionReason": reason,
        }
    }
    sys.stdout.write(json.dumps(result, ensure_ascii=False) + "\n")
    return 0


def _deny(reason: str, hook_event: str = "PreToolUse") -> int:
    """Hard stop. Unlike ask, deny survives acceptEdits and bypassPermissions."""
    result = {
        "hookSpecificOutput": {
            "hookEventName": hook_event,
            "permissionDecision": "deny",
            "permissionDecisionReason": reason,
        }
    }
    sys.stdout.write(json.dumps(result, ensure_ascii=False) + "\n")
    return 0


VERIFICATION_LEVELS = ("已触发未利用", "完整利用链", "影响证明")


def finding_gaps(text: str) -> list[str]:
    """What a finding file is missing; empty means it satisfies the contract."""
    gaps: list[str] = []
    level = re.search(r"(?im)^\s*[-*]?\s*verification\s*[:：]\s*(\S+)", text)
    if not level:
        gaps.append("verification level")
    elif level.group(1).startswith("疑似") or level.group(1).lower().startswith(
        ("suspect", "theoretical")
    ):
        gaps.append("verification is 疑似 — suspected items go to notes/, not findings/")
    elif not any(name in level.group(1) for name in VERIFICATION_LEVELS):
        gaps.append(
            "verification level must be one of " + " / ".join(VERIFICATION_LEVELS)
        )

    blocks = re.findall(r"```(?:\w+)?[ \t]*\r?\n(.*?)```", text, re.S)
    has_code_block = any(
        line.strip() and not line.strip().startswith("#")
        for block in blocks
        for line in block.splitlines()
    )
    # Only a non-empty fenced block counts: a "命令" heading with nothing under it is the
    # exact shape this gate exists to reject.
    if not has_code_block:
        gaps.append("runnable command")

    if not re.search(r"(?im)^\s*[-*]?\s*path\s*[:：]\s*\S", text):
        gaps.append("path reference (which route produced this finding)")

    if not re.search(r"(?im)(期望输出|expected output)", text):
        gaps.append("expected output")

    checklist = re.search(r"(?im)(误报检查|false.positive)", text)
    if not checklist:
        gaps.append("false-positive checklist")
    else:
        segment = text[checklist.start():]
        for label, pattern in (
            ("environment", r"环境|environment"),
            ("tool artifact", r"工具|tool|artifact"),
            ("own side effects", r"自身|副作用|side.effect"),
        ):
            if not re.search(pattern, segment, re.I):
                gaps.append(f"false-positive: {label}")
    return gaps


REPORT_HINT = re.compile(r"(?i)(report|报告)")
SUSPECT_WORDS = re.compile(r"疑似|待验证|推测|未确认|unverified|suspected", re.I)
UNVERIFIED_SECTION = re.compile(r"(?im)^#{1,4}\s*(未验证|未确认|suspected|unverified|notes?)")
FINDINGS_SECTION = re.compile(r"(?im)^#{1,4}\s*(findings?|发现|漏洞)")
FINDING_REF = re.compile(r"\bF-\d{2,4}\b")
NO_FINDINGS = re.compile(r"(?im)(未发现|无发现|没有发现|none found|no findings|nothing found)")


def handle_report_write(payload: dict) -> int:
    """A report is the deliverable; suspected wording must not read as confirmed."""
    tool = payload.get("tool_name")
    tool_input = payload.get("tool_input") or {}
    raw_path = str(tool_input.get("file_path") or "")
    if not raw_path:
        return 0
    path = Path(raw_path)
    if path.suffix.lower() != ".md" or not REPORT_HINT.search(str(path)):
        return 0
    if ".kaleidosec" in [part.lower() for part in path.parts]:
        return 0  # findings/notes have their own contract
    key = "new_string" if tool == "Edit" else "content"
    content = str(tool_input.get(key) or "")
    if not content:
        return 0
    if SUSPECT_WORDS.search(content) and not UNVERIFIED_SECTION.search(content):
        return _ask(
            "Kaleidosec report gate: this report contains 疑似/推测 wording but no 未验证 section. "
            "Verify the item into a finding, or move it under an explicit unverified section. "
            "(KALEIDO_NO_GUARD=1 disables this check)"
        )
    if FINDINGS_SECTION.search(content) and not FINDING_REF.search(content) and not NO_FINDINGS.search(
        content
    ):
        return _ask(
            "Kaleidosec report gate: this report has a findings section but references no "
            "findings/F-00N. A report conclusion must point at a finding file; if nothing was "
            "verified, say so explicitly instead of listing findings. (KALEIDO_NO_GUARD=1 disables)"
        )
    return 0


def handle_finding_write(payload: dict) -> int:
    """Gate writes into .kaleidosec/findings/: no executable reproduction, no finding."""
    tool = payload.get("tool_name")
    tool_input = payload.get("tool_input") or {}
    raw_path = str(tool_input.get("file_path") or "")
    if not raw_path:
        return 0
    path = Path(raw_path)
    lowered = [part.lower() for part in path.parts]
    if ".kaleidosec" not in lowered or "findings" not in lowered or path.suffix.lower() != ".md":
        return 0

    if tool == "Edit":
        old = str(tool_input.get("old_string") or "")
        new = str(tool_input.get("new_string") or "")
        try:
            original = Path(raw_path).read_text(encoding="utf-8")
        except OSError:
            original = ""
        if original and old:
            updated = original.replace(old, new, 1)
        else:
            updated = new
        gaps = finding_gaps(updated)
        if gaps:
            return _ask(
                "Kaleidosec finding gate: after this edit the finding would be missing "
                + "; ".join(gaps)
                + ". Keep the executable reproduction intact. (KALEIDO_NO_GUARD=1 disables this check)"
            )
        return 0

    gaps = finding_gaps(str(tool_input.get("content") or ""))
    if gaps:
        return _ask(
            "Kaleidosec finding gate: "
            + "; ".join(gaps)
            + ". A finding without executable reproduction is not a finding; use "
            ".kaleidosec/notes/ for suspected items. (KALEIDO_NO_GUARD=1 disables this check)"
        )
    return 0


# --- Scope guard -----------------------------------------------------------
# A command that talks to a host outside the recorded targets is the most common form of scope
# drift: the model follows a redirect, a CDN, or an "obvious" related domain. This only asks.
URL_HOST = re.compile(r"https?://([A-Za-z0-9._-]+)", re.I)
IP_HOST = re.compile(r"(?<![=\w/.])\b(\d{1,3}(?:\.\d{1,3}){3})(?::\d+)?\b")
SCOPE_EXEMPT = (
    # local
    "localhost", "127.0.0.1", "0.0.0.0", "::1",
    # package sources and mirrors
    "github.com", "raw.githubusercontent.com", "codeload.github.com",
    "objects.githubusercontent.com", "pypi.org", "files.pythonhosted.org",
    "npmjs.com", "registry.npmjs.org", "registry.npmmirror.com",
    "pypi.tuna.tsinghua.edu.cn", "mirrors.aliyun.com", "mirrors.cloud.tencent.com",
    "cdn.jsdelivr.net", "unpkg.com",
    # public code hosting and raw content
    "gitlab.com", "bitbucket.org", "gitee.com", "gist.github.com",
)


def host_of(value: str) -> str:
    lowered = value.strip().lower()
    match = re.match(r"https?://([^/:]+)", lowered)
    if match:
        return match.group(1)
    return lowered.split("/")[0].split(":")[0]


def scope_unknown_hosts(command: str, targets: list) -> list[str]:
    """Hosts in the command that are neither a target nor an exempt infrastructure host."""
    known = [host_of(t) for t in targets if isinstance(t, str) and t.strip()]
    if not known:
        return []
    hosts = {m.group(1).lower() for m in URL_HOST.finditer(command)}
    hosts |= {m.group(1) for m in IP_HOST.finditer(command)}
    unknown: list[str] = []
    for host in sorted(hosts):
        if host in SCOPE_EXEMPT:
            continue
        if any(host == k or host.endswith("." + k) for k in known):
            continue
        unknown.append(host)
    return unknown


def handle_pre_tool(payload: dict, cwd: Path | None) -> int:
    """Route a tool call to the matching gate: global guard, shell guard, scope guard, contracts."""
    _debug(f"enter tool={payload.get('tool_name')} cwd={cwd}")
    bypass = os.environ.get(GUARD_BYPASS_ENV, "").strip().lower()
    if bypass in {"1", "true", "yes", "all"}:
        return 0
    bypass_shell = bypass == "shell"
    if cwd is None:
        return 0

    tool = payload.get("tool_name")
    tool_input = payload.get("tool_input") or {}
    command = str(tool_input.get("command") or "")

    # Disk destruction and credential dumps are refused even outside an engagement: no directory
    # context makes them routine.
    if command and not bypass_shell:
        for pattern, label in GLOBAL_GUARD_PATTERNS:
            if pattern.search(command):
                return _deny(
                    f"Kaleidosec guard blocked a recognized {label}. It is never auto-run. "
                    "If this is intended, run it yourself. (KALEIDO_NO_GUARD=1 disables)"
                )

    marker = find_marker(cwd)
    _debug(f"marker={marker}")

    if tool in {"Write", "Edit"}:
        if marker is None:
            return 0
        path = Path(str(tool_input.get("file_path") or ""))
        parts = [part.lower() for part in path.parts]
        if ".kaleidosec" in parts and "findings" in parts and path.suffix.lower() == ".md":
            return handle_finding_write(payload)
        return handle_report_write(payload)

    if not command or bypass_shell:
        return 0  # not a shell call, or the shell layer is muted for this session
    if marker is None:
        return 0  # engagement-only checks below need a state directory

    for pattern, label in LOCAL_GUARD_PATTERNS:
        if pattern.search(command):
            if label in {"recursive force delete", "recursive delete"} and delete_targets_are_scratch(
                command, cwd
            ):
                continue  # every deleted path is inside scratch space
            return _deny(
                f"Kaleidosec guard blocked a recognized {label}. Irreversible or high-impact actions "
                "are never auto-run. If this is intended and authorized, run it yourself, or set "
                "KALEIDO_NO_GUARD=shell to mute shell checks only."
            )
    state = load_state(marker)
    targets = state.get("targets") if isinstance(state, dict) else None
    if isinstance(targets, list):
        unknown = scope_unknown_hosts(command, targets)
        if unknown:
            listed = ", ".join(str(t) for t in targets[:6])
            return _deny(
                "Kaleidosec scope guard blocked "
                + ", ".join(unknown)
                + f": not in the recorded targets ({listed}). If this host is authorized, record it "
                "in state.json targets first; otherwise run the command yourself if you accept the "
                "scope. (KALEIDO_NO_GUARD=1 disables this check)"
            )
    return 0


def main() -> int:
    force_utf8_stdio()
    event = sys.argv[1] if len(sys.argv) > 1 else "user-prompt"
    payload = read_stdin_json()

    cwd_raw = payload.get("cwd") or os.environ.get("PFO_CWD") or os.getcwd()
    cwd = Path(cwd_raw) if cwd_raw else None

    if event == "pre-tool":
        return handle_pre_tool(payload, cwd)
    if event not in {"session-start", "user-prompt"}:
        # Unknown events must not fall through to the injection path. Registering a new hook
        # event (e.g. Stop / PostToolUse) before adding it here would inject the full protocol
        # on every tool call.
        return 0

    source = find_source()
    if source is None:
        print(
            f"Kaleidosec: protocol source not found near {Path(__file__).resolve().parent}; "
            "injection disabled (expected SKILL.md + references/)",
            file=sys.stderr,
        )
        return 0
    try:
        body = strip_front_matter(source.read_text(encoding="utf-8"))
    except Exception:
        return 0

    md_state, md_notice = claude_md_state(cwd, body_fingerprint(body))
    marker = find_marker(cwd)
    forced = os.environ.get(
        "KALEIDO_FORCE", os.environ.get("PFO_FORCE", "")
    ).strip() in {"1", "true", "yes"}
    prompt = str(payload.get("prompt") or "")
    start_source = str(payload.get("source") or "") if event == "session-start" else ""
    injected = session_injected(payload)
    engagement_like = looks_like_engagement(cwd)

    decision = decide(
        event,
        marker=marker,
        md_state=md_state,
        prompt=prompt,
        injected=injected,
        engagement_like=engagement_like,
        start_source=start_source,
        forced=forced,
    )

    if decision == "none":
        # Only inside a session that already carries the protocol; otherwise a "login"
        # in ordinary development talk would surface a pentest card.
        if event == "user-prompt" and (injected or forced):
            hint = route_hint(prompt, payload)
            if hint:
                sys.stdout.write(hint + "\n")
        return 0

    if decision == "invite":
        # No marker yet: one short, ignorable entry hint so a new engagement is not a
        # silent dead end. A notice about an existing block travels with it.
        text = INVITE if not md_notice else INVITE + "\n" + md_notice
        sys.stdout.write(text + "\n")
        return 0

    if decision == "summary":
        # The cwd CLAUDE.md already supplies the protocol; deliver the resume state only.
        if marker is not None:
            summary, _ = state_summary(marker)
            if summary:
                sys.stdout.write(summary + "\n")
        return 0

    auto_entered = marker is None and engagement_like
    out = [
        "<!-- Kaleidosec: injected by gate -->",
        f"Resource root: {source.parent.resolve()}",
        "All references/ and modes/ paths in this protocol are relative to that directory.",
    ]
    if md_notice:
        out.append(md_notice)
    if auto_entered:
        out.append(
            "<!-- Kaleidosec: engagement-like workspace detected; operator mode entered. "
            "Add `.kaleidosec` to make this stable across sessions. -->"
        )
    out.append(body)

    if marker is not None:
        summary, readable = state_summary(marker)
        if summary:
            out.append("")
            out.append(summary)
        if event == "session-start":
            out.append("")
            if readable:
                out.append(
                    "A marker file is present: this workspace is already in operator mode. "
                    "Resume the engagement."
                )
            else:
                out.append(f"<!-- Kaleidosec: marker {marker} is unreadable; fix or recreate it. -->")

    if event == "session-start" and start_source == "compact" and marker is not None:
        # After compaction the model may resume from a stale marker; make its age visible.
        try:
            stamp_source = marker / "state.json" if marker.is_dir() else marker
            updated = datetime.datetime.fromtimestamp(stamp_source.stat().st_mtime).strftime(
                "%Y-%m-%d %H:%M"
            )
            out.append("")
            out.append(
                f"[state] marker last updated {updated}; if newer conclusions exist, "
                "write them before continuing."
            )
        except OSError:
            pass

    sys.stdout.write("\n".join(out))
    if not forced:
        mark_session_injected(payload, source)
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except SystemExit:
        raise
    except Exception:
        raise SystemExit(0)
