# Changelog

All notable changes to Kaleidosec are documented here.

## 2.4.0 — 2026-12-30

### Added

- **Runtime communication and stop rules**: new `references/runtime-communication.md` — when to ask
  the user (default silence, observable triggers, one question covers same-kind pending decisions, no
  repeated question after an answer), ask before parking and record the answer on every covered path,
  conflict order (user choice > protocol > guidance > self-written plans), no self-imposed stop
  limits, waiting-window handling (park and continue; never wait in place), credential batch
  new-information rule, verification level is depth not a stop signal, honest wrap-up wording, and
  subagent unresolved-decision routing to the parent session with one batched question per wave.
  `SKILL.md` gains one-line pointers only.
- **Finding evidence rules**: `references/state-and-findings.md` now states the finding header fields
  (`verification`, `asset`, `path`, `facts`, `recorded`), full accessible URL assets, exact
  `findings/F-00N.md` evidence tokens, `title` on paths, raw HTTP request plus equivalent curl for
  HTTP findings (the request block never replaces the command block), multi-step reproduction,
  credential placement, immediate writes, and recording Floor lead results in state.
- **Safety gate cross-reference**: `references/action-safety-gates.md` L3 points to the credential
  batch and batching rules; section 0's five per-event approval classes stay one by one.

### Changed

- Plugin manifests bumped to 2.4.0.

## 2.3.0 — 2026-12-08

### Changed

- **Stable state IDs**: `SKILL.md` §5 now specifies that F / CF / P numbers are never reused or
  renumbered, and each has its own source of truth — F from `findings/F-00N.md` files, CF from
  `confirmed[].id`, P from `paths[].id`; increment from the highest existing number. The existing
  resume summary already reports current counts, so a resumed session can avoid collisions.
- **Missing state is a visible gap, not a failure**: `references/state-and-findings.md` explains
  that work continues from current context when no state file exists, without fabricating a resume;
  a `.kaleidosec/` directory without a parseable `state.json` is not an engagement marker and the
  session stays outside operator mode.

No code changes: the gate remains read-only with respect to the workspace, hooks stay at three
events, and no new generator, file-writing path, or event is introduced.

## 2.2.0 — 2026-12-08

### Added

- **Negative conclusions (G-03)**: a negative or blocked result is a valid conclusion. Report what
  was tested and why the hypothesis did not hold; `report-template.md` now explicitly hosts
  unverified observations and disproved paths instead of padding a report with observation items.
- **Baseline and negative control (G-01)**: `state-and-findings.md` has two optional sections for
  the pre-test normal behaviour and a request that should not trigger the effect, with the
  alternative explanation each rules out. These are documentary fields, not a gate: findings in
  the previous format still pass unchanged.
- **Independent re-check (G-02)**: STANDARD and above must confirm a finding via a different
  identity, entry point or method, citing new evidence. QUICK may state "not independently
  re-checked" only when no such change is possible. Re-running the same command later is not a
  re-check.
- **Stall review (G-05)**: new `references/stall-review.md` — five questions and at most three
  mechanism-distinct hypotheses, each with evidence, a smallest falsifying action, impact and a
  continue/stop condition. `SKILL.md` §9 chains it after `anti-patterns.md` under one stalling
  trigger.

### Changed

- **Gain-driven stopping**: depth and budget are now driven by information gain, not a clock or a
  variable-count checklist. `SKILL.md` §2/§3 requires ruling out tooling artefacts before treating
  a response difference as a signal, one cross-check before closing a homogeneous surface, and
  either following or recording every eligible same-origin lead before closeout. Parking applies to
  the surface, not the engagement. `references/decision-and-paths.md` updated to match.
  Regression cases: 46 HEAD/GET pairs caused by tool artefacts must not expand into multi-angle
  work; an extracted-but-unfollowed `/download/` lead must count as a miss.
- **Unknown hook events no longer inject**: `main()` now handles only `session-start`,
  `user-prompt` and `pre-tool`; any other event returns nothing. Registering `Stop` /
  `PostToolUse` later would otherwise inject the full protocol on every tool call.
- **Protocol links that were only reachable through `modes/`**: `SKILL.md` §9 now points at
  `references/anti-patterns.md` on repeated stalls and `references/report-template.md` before
  closeout. §6 clarifies that a missing `[route]` hint does not mean a card is unnecessary.
- **Three small code fixes**: `_ask` / `_deny` take a `hook_event` parameter (default
  `PreToolUse`) so a future `Stop` hook does not silently reuse the wrong event name;
  `looks_like_engagement()` is evaluated once per event; `route_hint` stays silent when no session
  identifier exists, because its per-card dedup record has nowhere to live.
- README (both languages) restructured:
  - new **How it runs** section: the five moves — observe / judge / act / result / decide — shown on one
    generic example, with an explicit note that the loop repeats across targets and stages;
  - the three core mechanisms are mapped to the three questions they answer (what to believe; where,
    how deep, when to stop; what may be delivered);
  - the coverage intro is shortened to what a router card is and how it loads.
  No behaviour change.

## 2.1.0 — 2026-11-30

### Added

- **Structured state directory**: an engagement now keeps `.kaleidosec/` (a directory) with
  `state.json` — five fields: objective, path, confirmed, rejected, pending — plus `findings/` and
  `notes/`. The older single-file `.kaleidosec` sentinel still works. The gate reads either form and
  renders a resume summary from the five fields.
- **Executable reproduction is the finding contract**: a finding is not a finding until it carries a
  real command, its expected output, and the precondition, plus the false-positive checklist
  (environment, tool artifact, own side effects). Suspected items go to `notes/` and never enter the
  report. Skeleton is inline in the protocol; full format in `references/state-and-findings.md`.
- **Scope guard**: a shell command that talks to a host outside `state.json` `targets` is now denied,
  naming what was extracted and what is authorized. Local and package-source hosts are exempt; with no
  `targets` recorded, the check stays silent.
- **`executed` is implied**: a finding in `findings/` must have been run — the verification level
  `已触发未利用` and above already says so. The separate field was removed because it could only ever
  hold `yes`.
- **Summary vs document layer**: `state.json` is the ten-second summary; `findings/` and `notes/` are
  the documents. The protocol and reference now say never to copy a document into the summary.
- **Traceability**: `state.json` now carries `paths[]`, every fact names the path it came from, and
  every finding names its fact — so a conclusion can be traced back to the route that produced it. A
  finding with no path is a loose observation and belongs in `notes/`.
- **Verification level gates the write path**: `疑似` is not allowed in `findings/`.
- **Finding contract is enforced, not just described**: `PreToolUse` now also inspects Write/Edit
  into `.kaleidosec/findings/` and asks for confirmation when the file lacks a non-empty command
  block, expected output, a non-`疑似` verification level, or any of the three false-positive checks.
  It asks; it never blocks silently, and `KALEIDO_NO_GUARD=1` disables it.

### Changed

- **Stop rule uses variables, not a counter**: instead of "two actions without information gain", the
  protocol now asks which variable is still unchanged (method, parameter, identity, entry point,
  protocol, timing, network position) and stops only when that list is empty or the same variable
  failed twice. The failure classification in §9 is now wired into the decision.
- **Consistency pass across protocol, references and docs**:
  - path states aligned to four (`active / deep_dive / parked / closed`) in the state reference and the
    resume summary;
  - the gate now rejects an unknown verification level and requires a `path` reference on every
    finding, matching what the protocol asks for;
  - the protocol now states that reports cite findings by id, matching what the report gate checks;
  - the report gate accepts a "no findings" statement instead of demanding an `F-00N` reference;
  - README's red-line class 5 matches §0, including the bounded-test-write exception;
  - `decision-and-paths.md` defines "stalled" as variables exhausted;
  - stale wording ("sentinel" where the state is a directory, scope living only in the authorization
    profile) corrected.

- **Budget is a thermometer, not a wall**: `check_budget.py` now warns above 2,500 tokens and only
  fails at 4,000. The old hard 1,500 came from once-per-message injection and was forcing compression
  instead of verification.

### Fixed

- **A directory named `.kaleidosec` is not a marker unless it carries `state.json`**: previously any
  such directory — a lessons folder, a scratch copy — turned its whole subtree into an engagement
  (full protocol injection plus guards). A file marker still counts on existence alone; a directory
  marker now requires a parseable `state.json`, and `marker_scope_ok` no longer treats an unreadable
  marker as valid. Measured: a subtree with only `lessons.md` went from 8660 B injected to 262 B.
  The same check now guards `looks_like_engagement()`, which had its own existence-only path —
  measured 8699 B before, 262 B after.

- **Scratch cleanup is judged per path, not per command**: every path being deleted must resolve
  inside a scratch directory (relative to the workspace), so `rm -rf ./data ./tmp/scan`,
  `rm -rf ./data && echo tmp`, `rm -rf ./data # tmp` and `rm -rf ./tmp/../data` are all refused. The
  previous rule whitelisted the whole command if the word `tmp` appeared anywhere.

- **Credential tools match at command position**: `grep`/`pip`/heredoc prose mentioning them no
  longer triggers; the process-dump and SAM-export patterns stay full-text because they are strong
  signals.

- **Skeleton now passes its own gate**: the inline finding skeleton includes a real ```` ```bash ````
  block, so copying it produces a file the gate accepts (it used to fail with "runnable command").
- **Deny false positives**: credential-guessing matches only at command position (`grep hydra notes` and
  `pip install hydra-core` pass); the IP pattern ignores version-like strings (`?v=1.2.3.4`,
  `Chrome/120.0.0.0`); public code hosts (gitlab/bitbucket/gitee) are exempt; recursive deletes of
  scratch paths (`tmp`, `temp`, `node_modules`, `dist`, `build`, `.cache`, `.venv`, `__pycache__`,
  with `/` or `\` separators) are allowed.
- **Global vs engagement guards**: disk destruction and credential dumps are refused in any directory;
  recursive delete, persistence, and bulk guessing stay engagement-scoped.
- **`KALEIDO_NO_GUARD=shell`**: mute only the shell layer while keeping the finding and report checks.
- **Report must reference a finding**: a findings section with no `F-00N` reference is questioned.
- **`Edit` runs the full contract**, not just the `疑似` check: deleting the command block or
  downgrading the reproduction is caught.
- **`clear` / `fork` re-inject** when the session already had the protocol; `resume` still returns the
  summary only.
- **Docs matched to behaviour**: README / examples / SECURITY now say "deny" where it denies, and
  "summary" where resume returns 66 bytes rather than silence.

- **Windows tool name**: the `PreToolUse` matcher was `Bash|Write|Edit`, but Windows hosts report the
  shell tool as `PowerShell`, so every guard was silently inert there. The matcher covers both now and
  the handler keys off the presence of a command rather than the tool name.
- **`ask` is auto-approved under `acceptEdits` / `bypassPermissions`** (measured, not assumed):
  destructive commands and out-of-scope hosts now `deny`; format contracts stay `ask`.
- **State convergence**: `.pentest_session.json` is no longer called the single source of truth in
  `deep.md` / `module-continuity.md`; it is the optional full schema, and `.kaleidosec/` is the default.
- **Skeleton matches the gate**: the finding skeleton is one field per line, so following the protocol
  no longer trips the check.
- **Report gate**: a report carrying suspected wording without an explicit unverified section is
  questioned, so the deliverable cannot present a note as a finding.
- **Resume with a sentinel outputs the summary only**; compaction still re-injects.
- **Directory state timestamp**: the "marker last updated" notice reads `state.json`, not the directory.
- **Routing hints require two signals**, and the generic words `token`/`session`/`signature`/`upload`
  were replaced with domain-specific ones.
- **`executed` removed**: it could only ever hold `yes`; "findings must have been run" is stated once.

- **Per-session injection**: the protocol is injected once per session and not re-sent on every
  prompt. Previously, a workspace without a visible sentinel re-injected the full protocol on each
  message that matched a pentest signal. The gate now stores one small session marker in the OS temp
  directory (no target data) and stays silent afterwards.
- **Resume after compaction**: a session that resumes or compacts after injection receives the
  protocol again, because compaction can drop it.
- **Consistent gate decision**: `SessionStart` and `UserPromptSubmit` now share one decision
  function, so the entry hint and later behaviour cannot contradict each other.
- **Sentinel actually read**: the resume summary now carries `engagement_id`, `tier`, and objective.
  The protocol requires the sentinel to live in the workspace root, where the gate can find it.
- **Routing triggers**: the routing section now maps concrete signals to cards and requires reading
  one card even at QUICK depth; previously no trigger was given and no card was ever loaded.
- **Routing hint at the moment of action**: when a later prompt carries a routing signal, the gate
  emits one line naming the card to read (once per card per session). A table in the always-on block
  is not enough — it has to appear when the action is about to happen.
- **Stale state notice**: after compaction, the injected resume block shows when the sentinel was last
  updated, so a stale objective is not silently resumed.
- **State minimum**: `references/state-and-evidence.md` documents the smallest usable state file and
  the exact `init` commands.

## 2.0.1 — 2026-11-24

### Added

- **PreToolUse guard**: inside an engagement workspace, a short list of obviously destructive Bash
  commands (recursive delete, persistence, credential dumping, bulk credential attempts) now triggers a
  human confirmation prompt. It is a backstop, not a sandbox; disable with `KALEIDO_NO_GUARD=1`.
- README: dedicated "highest safety red line" section emphasizing human confirmation for high-impact
  actions, plus an honest note that model output and constraints are not guaranteed reliable.

## 2.0.0 — 2026-11-23

First release under the Kaleidosec name. This is a structural upgrade from the 1.1
`pentest-field-operator` skill.

### Changed

- **Renamed** to Kaleidosec; repository, plugin, and skill are all `kaleidosec`.
- **Distribution**: from a single skill to a Claude Code plugin (skill + hooks), installed with two
  commands; a plain-skill installation path remains available.
- **Always-on protocol** reduced from roughly 3,500 to about 1,400 tokens.
- **Depth selection** replaced the static QUICK/STANDARD/DEEP classification with a judgment framework
  (five dimensions, escalation signals, self-correction).
- **State verbs** expanded to eight (`init`, `position`, `check`, `fact`, `path`, `park`, `promote`, `report`).
- **Routing indexes** for all 14 domains rewritten from generic conditions to evidence triggers plus the
  question each card must answer.
- **Safety model** reworded to decide by impact, with an explicit "only add locks, never relax" rule and a
  no-human-available branch.

### Added

- **Deterministic mode injection**: a sentinel file or a strong keyword enters the mode; unrelated work
  injects nothing (one short entry hint at session start only).
- **Plugin packaging**: `.claude-plugin/` manifests, `hooks/`, thin skill entry, manual-hook example.
- **Budget and sync checks** (`scripts/check_budget.py`, `scripts/check_sync.py`) with a CI workflow.
- **Scope control**: optional `scope_root` on a sentinel limits inheritance.
- **Authorization reference**: `init --scope-status confirmed` requires `--authorization-ref`.

### Fixed

- Sentinel lookup no longer walks past `$HOME`; a stray home sentinel cannot leak engagement data into
  unrelated projects.
- Only a current managed block in `<cwd>/CLAUDE.md` suppresses injection; blocks elsewhere produce a
  notice and the protocol is still injected.
- No repeated full-protocol injection on every prompt.
- Stale or unversioned `CLAUDE.md` blocks are reported instead of silently ignored.
- `PFO_FORCE` (now `KALEIDO_FORCE`) can override block suppression.
- Various documentation and packaging issues found during review.

### Compatibility

- Legacy sentinel `.pfo_active` is still recognized.
- Legacy environment variable `PFO_FORCE` is still honored.
- Legacy `CLAUDE.md` blocks using `PFO-BEGIN` are still detected.
- The plain-skill installation method is unchanged (copy the repository into a skills directory).

### Known limitations

- Codex and dsh adapters are not included in this release.
- A plugin icon is not bundled yet.

## 1.1.0 — 2026-07-30

- Web attack triage, business-logic capability, and technical accuracy overhaul.
