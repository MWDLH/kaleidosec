# Security Policy

## Intended use

Kaleidosec is intended only for systems, applications, accounts, and environments for which the operator has explicit authorization. This repository provides decision workflows and reference material; it does not grant permission to test any target.

Do not publish through issues or pull requests:

- live credentials, tokens, private keys, cookies, or hashes;
- client names, internal hostnames, IP addresses, source code, logs, or evidence;
- private vulnerability details affecting a third party;
- weaponized material unnecessary to reproduce a project problem.

Use sanitized synthetic examples.

## Local execution surface

When installed as a Claude Code plugin, this project registers three hooks that run a local Python
script (`hooks/kaleido_gate.py`): `SessionStart`, `UserPromptSubmit`, and `PreToolUse`. The script
requires Python 3.8+ available as `python`; if that interpreter is missing the hook command fails and no
protocol is injected.

What it reads, all read-only:

- `PreToolUse`: four checks. Two deny, two ask. `deny` is used where a confirmation would be silently
  auto-approved in `acceptEdits` / `bypassPermissions`; `ask` is used where a human should decide.
  1. **Shell (Bash or PowerShell) — destructive**: disk destruction and credential dumps are refused
     in any directory; recursive delete, persistence and bulk guessing inside an engagement → **deny**.
  2. **Shell — scope**: a host in the command that is not in `state.json` `targets` → **deny**
     (local and package-source hosts are exempt; with no `targets` recorded the check is silent).
  3. **Write/Edit into `.kaleidosec/findings/`**: executable reproduction, expected output, a
     verification level from the four-tier list that is not `疑似`, a `path` reference, and the three
     false-positive checks → **ask**.
  4. **Write/Edit into a report**: suspected wording without an explicit unverified section → **ask**.
  No check executes anything. All can be disabled with `KALEIDO_NO_GUARD=1`.

- JSON on stdin: the working directory; for `UserPromptSubmit`, the prompt text; for `SessionStart`,
  the session source (`startup` / `resume` / `clear` / `compact`); and a session identifier
  (`transcript_path` or `session_id`) used only to remember that this session was already injected.
- `SKILL.md` — the protocol it injects.
- `.kaleidosec` or `.pentest_session.json`, walking up to four parent directories and stopping at
  `$HOME`, to build a short state summary. A `.kaleidosec` **directory** counts as a marker only when
  it holds a parseable `state.json`; a directory of the same name without one is ignored, so a stray
  or unrelated folder cannot switch the mode on. These files are engagement state and may contain
  target names, scope, and findings.
- `CLAUDE.md` at the working directory, in up to four ancestor directories (stopping at `$HOME`),
  and at `~/.claude/CLAUDE.md` — only to detect an existing managed protocol block and classify it
  as current, stale, or unversioned. No other content from those files is used, and nothing from
  them is injected except a path-level notice.

What it writes: one small session file at `%TEMP%/kaleidosec/<key>.state` and a companion
`<key>.routes` (the OS temp directory, overridable with `KALEIDO_STATE_DIR`). They record only the
injection timestamp, the protocol path, and which routing cards were already hinted — no target data,
no prompt text, no conversation. Their only purpose is to stop the protocol being re-injected on every
message. It makes no network requests and the exit code is always 0.

What it prints into context:

| Situation | Output |
|---|---|
| Session start, engagement marker present | Full protocol plus a short resume summary |
| Session start, engagement-like workspace, no marker | Full protocol plus a hint to add a sentinel |
| Session start, compacted after injection | Full protocol, plus a marker-age notice when a sentinel exists |
| Session start, resumed | The state summary only — the transcript already holds the protocol |
| Session start, nothing matches | A ~65-token entry hint |
| Later prompt matching a routing signal, once per card | A one-line `[route]` hint naming the card to read |
| Later prompt in a session that already received the protocol | Nothing |
| First prompt in a session matching pentest signals | Full protocol |
| Anything else | Nothing |

One exception to every row: a **current** managed block in `<cwd>/CLAUDE.md` already supplies the
protocol, so the gate injects no protocol text at all (only the state summary, if any). Blocks found
anywhere else do not suppress injection — a block on disk is not proof that the host loaded it — and
are reported as a notice alongside the injected text.

`KALEIDO_FORCE=1` exists only for deliberate manual injection, overriding the "a `CLAUDE.md` block
already supplies the protocol" suppression; it is never required in normal use.

Review `hooks/hooks.json` and `hooks/kaleido_gate.py` before installing. The install-time trust prompt is
the security boundary: hooks run with your user privileges.

The plugin intentionally declares no `network.hosts` allowlist. The gate itself makes no network
requests; the operator acts on whatever authorized targets the user names, so a static host list
would be misleading. Scope control lives in `state.json` `targets` and the engagement's authorization
profile, not in a manifest allowlist.

## Reporting a project vulnerability

For vulnerabilities in the Skill, state helper, packaging, or documentation, prefer GitHub private vulnerability reporting when enabled. If unavailable, contact the repository owner privately before opening a public issue.

Include the affected file and revision, impact on activation, routing, state integrity, secret handling, or safety classification, sanitized reproduction steps, expected and actual behavior, and a proposed mitigation when available.

Do not test a suspected project issue against an external target.

## Scope

This policy covers Kaleidosec itself. Findings from an authorized engagement follow that engagement's disclosure and evidence-handling rules, not this repository's public issue process.

## Supported versions

Until tagged releases exist, only the latest revision is maintained. After releases begin, document the supported release line here.