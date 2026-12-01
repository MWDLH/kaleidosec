# Engagement Report Template

## Executive Summary

State objective, tested scope, achieved proof, key attack chains, material business impact, and major limitations in language appropriate to the audience.

## Scope And Method

Record assets, identities or roles, environments, exclusions, time window, access supplied, test depth, and methods used. Separate tested, partially tested, unreachable, and deferred surfaces.

## Attack Surface And Coverage

Summarize discovered assets, identities, trust boundaries, management planes, data flows, and coverage gaps.

## Attack Chains

For each chain, show current access, evidence-backed steps, prerequisite at each step, final impact, confidence, and where the chain was stopped. Mark unverified links as hypotheses.

## Findings

Every finding here must reference its finding file (`findings/F-00N.md`) and carry its verification
level. A conclusion with no finding file does not belong in this section — it goes under **Unverified
Observations** below.

For each finding include identifier, title, severity and rationale, affected assets, prerequisites, evidence, reproduction at an appropriate level, impact, chain relationships, detection considerations, remediation, and retest method.

## Unverified Observations

Anything suspected but not reproduced lives here, labelled as unverified. It must never be described
with the language of a confirmed finding.

## Parked And Rejected Paths

Record high-value paths not completed, why they were parked, reactivation conditions, and important hypotheses disproved during testing.

## Change And Cleanup Ledger

List every persistent change, creator action, affected asset, rollback instruction, rollback result, retained artifact, and owner for unresolved cleanup.

## Handoff

Provide current state, remaining blockers, recommended next actions, sensitive artifact locations, and final state checkpoint reference.
