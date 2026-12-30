# Runtime Communication And Stop Rules

Use with the core protocol; section 0 and section 2 still take precedence.

## When To Ask The User

Default is silence while the work keeps producing new information inside the confirmed scope.

Ask the user only on an observable trigger:

- something only the user can supply or approve (credentials, access, scope clarification, or a section 0 per-event approval);
- the mainline or scope changes, or an out-of-scope asset appears;
- the environment or network clearly degrades and adaptation would change the plan;
- the user asks about progress or elapsed time;
- a future waiting window (rate limit, lockout, cooldown) blocks the only remaining path;
- a costly or risky batch (credential guessing or spraying, fuzzing, broad scans, lockout-capable login endpoints, long waits) or a real method choice;
- the mainline has converged or stalled (steps keep adding no confirmed fact, rejected path or finding).

One question covers all same-kind pending decisions. Do not repeat a question after an explicit
answer unless a new observable trigger occurs. If the host exposes a structured user-question tool,
use it; otherwise ask concisely in text with 2–4 concrete options.

Ask before you park: a branch blocked on something only the user can supply or approve is asked
about first, not parked silently. After the answer, update every path the question covered in
`state.json` — a declined or skipped branch becomes `closed` with the user's decision as its reason;
a supplied credential or approval is recorded and the branch resumes.

## Conflict And Limits

The user's explicit choice in a question or chat reply outranks the protocol, this card, and
anything you wrote yourself. Text you write yourself (a plan, an option description, a reminder) is
only a to-do note: it cannot invent a quota, a maximum attempt count, a failure cutoff, or a
closing order.

## Waiting Windows And Credential Batches

Rate limit, lockout, or any waiting window: park that path with its reactivation condition, continue
other surfaces, and never wait in place (no sleep, clock polling, filler probes, or repeated requests
to the same endpoint). If the future window blocks the only remaining path, ask the user
(wait / switch surface / wrap up).

Before a second or later batch of credentials on the same branch, state what new information it
adds. With none, do not send another batch. One question or approval covers all batches on that
endpoint within the same lockout or rate-limit window.

## Depth Is Not A Ban

`已触发未利用` means reproduced but not yet extended to impact: it is a verification level, not a
stop signal. When the authorized scope allows and it adds real proof, continue toward a complete
exploitation chain or impact proof. If a deeper step belongs to a section 0 class, ask first; if
declined, record the stop point and its reactivation condition and continue other branches.

## Honest Wrap-Up

A negative or blocked result is a valid conclusion: state what was actually tested and why the
hypothesis did not hold. Never write "completed", "no vulnerabilities found", or an equivalent for a
mainline whose leads are unverified: write `未验证（原因）` or "pending confirmation". Only state an
exclusion for a hypothesis you actually tested.

## Subagents And Questions

Delegated subagents return unresolved user decisions to the parent session (what is blocked, the
concrete options, affected paths); they do not ask the user themselves. The parent collects
same-kind items and asks once per wave. Section 0's five per-event approval classes remain one by
one and are never batched.

## Use The Host's Tools

Check the host's available tool surface (including MCP, browser, request-replay, and local script
tools) before calling one unavailable. Prefer the right tool for JS-rendered pages, logged-in
sessions, request replay, and dynamic verification; if absent, note the limitation in the report.
