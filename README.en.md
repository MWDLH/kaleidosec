# Kaleidosec

[简体中文](README.md) | English

> **Every angle, a different path.**
> *As the view shifts, the security landscape unfolds.*

Kaleidosec is a **penetration-testing decision mode** for AI agents. It ships no scanner, orchestrates no
tools, and generates no payloads. What it injects is a decision protocol: how to assess a target, how to
rank paths, how to ground each step in evidence, and when to stop.

The name comes from the kaleidoscope: change the identity, the entry point, or the angle, and the same
target shows a different attack surface.

Ships as a Claude Code plugin: one always-on decision protocol plus three hooks (session start, each
prompt, before each tool call). It enters in an engagement directory or on a clear signal — **once per
session** — and stays out of the way otherwise. It can also be used as a plain skill.

---

## Decision loop

```text
locate → consolidate evidence → rank candidate paths
→ run one bounded action → interpret the result → update state → re-rank
```

## Three core mechanisms

**Evidence discipline**
Keep what you saw separate from what you inferred. Fingerprints, version strings, scanner alerts and error
messages are never findings; only a reproduced result is. Every action is bound to confirmed facts, never
to "the tool happens to be available".

**Trade-off and stopping**
Start with the cheapest baseline: exposed surface, default credentials, unauthenticated endpoints, verbose
errors, obvious IDOR enumeration. Escalate only on four signals — a new identity, a new trust boundary,
self-contradicting evidence, or a goal that needs a cross-domain chain.
Before stopping, list the variables still unchanged: method, parameter, identity, entry point, protocol,
timing. Stop only when that list is empty; a parked path keeps its reactivation condition.

**Finding contract**
Every finding carries executable reproduction: a real command, its expected output, the precondition, plus
the three false-positive checks (environment, tool artifact, own side effects). Anything without them goes
to "unverified" and never enters the report.

Layering: hard boundaries, whether to inject, and the mandatory baseline are fixed by rules; route, depth
and stopping are left to the model.

| Common problem | Mechanism |
|---|---|
| Swapping tools on failure without diagnosing | 8-way failure classification; one variable per attempt |
| Treating scanner output as a finding | Evidence classes: fact / inference / hypothesis / unknown / rejected |
| Unverified guesses in the report | Finding contract: executable reproduction + false-positive checks |
| Restarting reconnaissance after a domain change | Module call stack + parent-path return |
| Drilling one path forever | Four path states; parking requires a reactivation condition |

## Safety boundary

High-impact actions require human confirmation. This layer outranks every workflow and depth decision —
pre-authorization cannot override it, and "approved earlier" is not approval now:

- **Persistence**: scheduled tasks, services, startup items, backdoors, account creation
- **Trust or privilege change**: domain admin, ACLs, certificate templates, IAM, token issuance
- **Production or control-plane mutation**: business config, WAF/EDR, security groups, routes, DNS
- **Irreversible or business-interrupting**: data deletion, bulk exfiltration, DoS validation, production DB writes
- **Durable change not covered above**: files left on a target, mass data writes, self-propagation; bounded, attributed, reverted test writes stay L1/L2 and are not re-confirmed

When no human is available, the branch is parked as "pending confirmation" — never silently downgraded or
self-approved.

The plugin refuses a small set of obviously high-impact shell commands (recursive delete, persistence,
credential dumping, bulk credential attempts) and any command reaching a host outside the recorded targets,
as a backstop. It covers only the most obvious forms and does not replace human judgment; when refused, run
it yourself, or set `KALEIDO_NO_GUARD=shell` to mute only the shell layer.

## Coverage

**8 attack surfaces, 6 cross-cutting capabilities.** When a signal appears, read one related card — even
at the lightest depth; never as a checklist. If a card cannot be read, continue with the model's own
knowledge instead of stalling.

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
Codex, invoked by description. dsh adaptation is planned for a later release.

## Repository

```text
kaleidosec/
|-- SKILL.md                    ← single always-on protocol (injection source)
|-- .claude-plugin/             ← plugin manifest + marketplace
|-- hooks/                      ← hooks.json + kaleido_gate.py (deterministic injection)
|-- skills/kaleidosec/          ← thin plugin skill entry
|-- modes/                      ← STANDARD / DEEP on-demand cards
|-- references/                 ← 14 domain & capability directories, each with a router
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
