# Kaleidosec

[简体中文](README.md) | English

> **Every angle, a different path.**
> *As the view shifts, the security landscape unfolds.*

Kaleidosec is a **penetration-testing decision mode** for AI agents. It ships no scanner, orchestrates no
tools, and generates no payloads. What it injects is a decision protocol: how to assess a target, how to
rank paths, how to ground each step in evidence, when to ask you, and when to stop.

The name comes from the kaleidoscope: change the identity, the entry point, or the angle, and the same
target shows a different attack surface.

Ships as a Claude Code plugin: one always-on decision protocol plus three hooks (session start, each
prompt, before each tool call). It enters in an engagement directory or on a clear signal — **once per
session** — and stays out of the way otherwise. It can also be used as a plain skill.

---

## How it works

Kaleidosec does not execute for you; it changes how you advance. Treat every action as a controlled experiment: change one variable at a time, and let the result tell you whether the path holds.

**The loop.** Five steps per round; the scene changes, the structure does not:

| Step | Do | Decide |
|---|---|---|
| Observe | The result is not what you expected | — |
| Judge | Is the path closed, or is the method / identity / environment / prerequisite wrong | — |
| Act | Change one variable only, keep everything else fixed | Method, parameter, identity, entry, timing |
| Result | Did the result follow the variable | Yes → that variable is the key; no → the path is likely closed |
| Decide | More variables? Keep going. None left? Stop | Record the reactivation condition, move to the next path |

Each round's output becomes the next round's observation. Every step writes to `state.json`; an interrupted session resumes from that file.

**Three rules** apply throughout every step — they are not extra steps:

- **Evidence discipline — what to believe.** Fingerprints, version strings, scanner alerts and errors are things you saw, not conclusions; only a reproduced result counts, and every action binds to confirmed facts.
- **Trade-off and stopping — where, how deep, when to stop.** Start with the cheapest baseline (exposed surface, default credentials, unauthenticated endpoints, verbose errors); escalate only on four signals — a new identity, a new trust boundary, self-contradicting evidence, or a goal that needs a cross-domain chain. Before stopping, list the variables still changeable; stop when none remain, and a parked path keeps its reactivation condition.
- **Finding contract — what may be delivered.** Each finding carries executable reproduction (a real command, expected output, precondition; HTTP findings also attach the raw request and the equivalent curl) and three false-positive checks (environment, tool artifact, own side effects); a finding is written as soon as it is verified, credentials stay in the local finding file only, and anything without these goes to "unverified", never to the report.

| Common problem | Mechanism |
|---|---|
| Swapping tools on failure without diagnosing | 8-way failure classification; one variable per attempt |
| Treating scanner output as a finding | Evidence classes: fact / inference / hypothesis / unknown / rejected |
| Unverified guesses in the report | Finding contract: executable reproduction + false-positive checks |
| Restarting reconnaissance after a domain change | Module call stack + parent-path return |
| Drilling one path forever | Four path states; parking requires a reactivation condition |
| Waiting in place or silently working around missing credentials or rate limits | Ask first with options; the answer is written back to state; waiting windows are never waited in place |
| Calling an unfinished test "completed" or "no findings" | Unverified mainlines are written as "unverified (reason)"; exclusions only for hypotheses actually tested |

## Communication and closing out

While work is producing new information, it stays quiet and does not narrate step by step. It asks you only on observable situations, with concrete options:

| Trigger | What it does |
|---|---|
| You can supply or approve something: credentials, access, scope clarification | Concrete options (provide / approve / skip and continue other branches / wrap up) and waits for your answer |
| Blocked by rate limiting or account lockout with no independent path left | Asks: wait for the window / switch surface / wrap up — never waits in place |
| A costly or risky batch: credential attempts, broad scans, login or lockout-capable endpoints | States the expected cost or risk first, then options (run as scoped / narrow / change method / skip / wrap up) |
| The environment or network clearly degrades and adaptation would change the plan | Measures once, states it in one line, then adapts; options when your decision is needed |
| The mainline has converged or steps keep adding no new information, or you ask about progress | Stops and opens a new branch with options: keep digging / switch surface / wrap up |
| The mainline or scope changes, or an out-of-scope asset appears | Options: keep the mainline / switch surface / narrow scope / wrap up |

- **Ask before parking**: a branch blocked on something only you can supply or approve is asked about first; your answer is written back to `state.json` — a declined or skipped branch records its reason and reactivation condition, and a supplied credential or approval resumes it.
- **One question covers same-kind items**: a question covers every pending decision of the same kind, and answered questions are not repeated; subagents do not ask you directly — unresolved decisions go back to the parent session and are asked once. The five high-impact classes in Safety boundary stay per-event and are never batched.
- **Conflict order**: your explicit choice > the protocol's hard boundaries and stopping rules > this plugin's guidance > plans or option text the model wrote itself. The model cannot invent limits such as "try at most N times" or "wrap up after a failure".
- **Waiting windows**: a path blocked by rate limiting or lockout is parked with its reactivation condition and other surfaces continue; never wait in place (no sleeping, clock polling or filler probes).
- **Depth is not a stop line**: `已触发未利用` is a verification level, not a stop signal; within the authorized scope work continues toward a full exploit chain or impact proof, and a deeper step that belongs to the five high-impact classes in Safety boundary is asked about first.
- **Honest wrap-up**: a mainline that was not actually verified is written as "unverified (reason)" or "pending confirmation" — never "no findings" or "completed"; exclusions are stated only for hypotheses actually tested.

> Note: these are prompt conventions; the model can still miss or deviate. The deterministic parts are hook injection and the command guard.

## Safety boundary

High-impact actions require human confirmation. This layer outranks every workflow and depth decision —
pre-authorization cannot override it, and "approved earlier" is not approval now:

- **Persistence**: scheduled tasks, services, startup items, backdoors, account creation
- **Trust or privilege change**: domain admin, ACLs, certificate templates, IAM, token issuance
- **Production or control-plane mutation**: business config, WAF/EDR, security groups, routes, DNS
- **Irreversible or business-interrupting**: data deletion, bulk exfiltration, DoS validation, production DB writes
- **Durable change not covered above**: files left on a target, mass data writes, self-propagation; bounded, attributed, reverted test writes stay L1/L2 and are not re-confirmed

When something needs you to supply or approve, it asks first with concrete options; when no human is
available, the branch is parked as "pending confirmation" — never silently downgraded or self-approved.

The plugin refuses a small set of obviously high-impact shell commands (recursive delete, persistence,
credential dumping, bulk credential attempts) and any command reaching a host outside the recorded targets,
as a backstop. It covers only the most obvious forms and does not replace human judgment; when refused, run
it yourself, or set `KALEIDO_NO_GUARD=shell` to mute only the shell layer.

## Coverage

**14 domains (8 attack surfaces + 6 cross-cutting capabilities), one router card each** — stating which
signal enters, what must be answered first, and in what order to verify. Read one when its signal
appears; never traverse a directory; if a card cannot be read, continue with the model's own knowledge.

| Surface | Coverage |
|---|---|
| **Web/API** | SQLi, XSS, CSRF, SSRF, SSTI, deserialization, JWT, OAuth, GraphQL, race conditions, file upload, command injection |
| **Mobile** | Android components, iOS Keychain/ATS, WebView, deep links, certificate pinning bypass, backend APIs |
| **Internal/AD** | Kerberos attacks, ACL abuse, AD CS, lateral movement, credential extraction, LOLBins, domain trust hopping |
| **Cloud/Containers** | AWS/Azure/GCP IAM escalation, metadata service, K8s RBAC, container escape, serverless, storage exposure |
| **AI security** | Prompt injection, tool-calling abuse, RAG poisoning, file/URL handling, model supply chain |
| **Supply chain** | CI/CD pipeline attacks, OIDC abuse, dependency confusion, runner hijacking, IaC analysis, artifact registries |
| **Mini-programs** | wx.login trust chain, cloud-function authorization, WebView, payment logic, platform identity |
| **Infrastructure** | Redis/MongoDB/ES exposure, VPN, default credentials, thick clients, network appliances |

| Capability | Coverage |
|---|---|
| **Code audit** | Entry-to-sink data-flow audit; per-language "safe by default vs unsafe by default" differences |
| **Reverse engineering** | Native binaries, Java/.NET decompilation, Frida hooks, custom protocols and state machines |
| **PoC development** | Bounded validation scripts, failure diagnosis, per-class templates and tool selection |
| **Identity & network** | Credential types, tunneling and pivoting patterns, network-position modeling, credential prioritization |
| **Defense evasion** | AMSI/AppLocker/LSA Protection diagnosis, EDR behavior understanding, controlled adaptation |
| **Business logic** | State-machine abuse, workflow bypass, semantic violations, incentive abuse, cross-platform analysis |

## Installation

Requires Python 3.8+ available as `python` (on macOS/Linux with only `python3`, see
[`examples/claude-hook/`](examples/claude-hook/)).

```
/plugin marketplace add MWDLH/kaleidosec
/plugin install kaleidosec --marketplace MWDLH/kaleidosec
```

Takes effect in a **new session**. Just say what you are doing (e.g. "pentest this site",
"check the domain controller", "run nmap") and the mode enters automatically; opening a
workspace that looks like an engagement (name containing pentest / engagement / red-team, or
containing `.har` / `.burp` / nmap output) also enters it. Create `.kaleidosec/state.json` (objective,
current path, confirmed facts, rejected directions, pending items) only if you want a fixed workspace and
cross-session resume.

To skip the plugin, wire the hooks manually via
[`examples/claude-hook/`](examples/claude-hook/), or use it as a plain skill:

```bash
git clone https://github.com/MWDLH/kaleidosec.git ~/.claude/skills/kaleidosec
```

## Host support

Claude Code supports both plugin and manual-hook auto-entry. As a plain skill it works in Claude Code and
Codex, invoked by description. For dsh, install the separate adapter [MWDLH/kaleidosec-dsh](https://github.com/MWDLH/kaleidosec-dsh): one 「渗透决策模式」 Agent preset; selecting it puts the protocol in context via `persona.prefix`.

## Repository

```text
kaleidosec/
|-- SKILL.md                    ← single always-on protocol (injection source)
|-- .claude-plugin/             ← plugin manifest + marketplace
|-- hooks/                      ← hooks.json + kaleido_gate.py (deterministic injection)
|-- skills/kaleidosec/          ← thin plugin skill entry
|-- modes/                      ← STANDARD / DEEP on-demand cards
|-- references/                 ← 14 domain & capability directories, each with a router + cross-cutting cards and examples
|-- scripts/                    ← optional state helper + budget/sync checks
|-- examples/claude-hook/       ← manual hook fallback
|-- CHANGELOG.md / CONTRIBUTING.md / SECURITY.md / LICENSE
```

## Authorization and disclaimer

Intended only for security testing, red-team exercises and attack-defense assessments for which you hold
explicit authorization. You must ensure lawful authorization for every target and accept full
responsibility for your actions. Do not retain unredacted client data, credentials, evidence or target
information in reports or commits.

Output and constraints are not guaranteed to be reliable. The model can misjudge or misoperate; any
high-impact or sensitive action should be reviewed by a human, who bears the risk. The guard only reduces
the chance of obvious mistakes and is not a security guarantee.

## License

[MIT](LICENSE)
