# BRD-020 — Implementation Gap Document

**BRD:** BRD-020 AI Infused SDLC SRE Agent (V1, 14/04/2026)
**Reviewer:** Naman
**Date:** 2026-04-21
**Scope:** Behavioral / integration gaps — scenarios that will occur during implementation but are not specified in the BRD.

---

## 1. HIL Response Gaps

| # | Scenario | BRD says | Decision needed |
|---|---|---|---|
| 1.1 | HIL-2 approver doesn't reply at all | Nothing | Timeout duration → escalate to whom → auto-action fallback? |
| 1.2 | HIL-2 approver replies "not sure, escalate" | Nothing | Define explicit "defer" action |
| 1.3 | Multiple approvers get pinged, only one responds | Nothing | First response wins? Need quorum? |
| 1.4 | Approver approves, then revokes before execution | Nothing | Can action be canceled mid-flight? |
| 1.5 | HIL-3 (postmortem) never signed off | Nothing | Does draft auto-publish after N days? Stay draft forever? |

---

## 2. Agent-Level Failure Gaps

| # | Scenario | Decision needed |
|---|---|---|
| 2.1 | SREAgent itself crashes mid-incident | Who detects? Native platform alerts still fire? |
| 2.2 | SREAgent's LLM call fails (Claude API down) | Fallback to rule-based RCA? Skip RCA and just notify? |
| 2.3 | SREAgent's remediation made it worse | Auto-rollback of agent action? Who has kill switch? |
| 2.4 | Multiple SREAgent instances fight over same incident (HA split-brain) | Leader election? Locking strategy? |

---

## 3. Signal / Data Gaps

| # | Scenario | Decision needed |
|---|---|---|
| 3.1 | Prometheus says healthy, Datadog says unhealthy | Which source wins? Tie-breaker logic? |
| 3.2 | Metrics pipeline lagging by 5 min | Do we still declare incident on stale data? |
| 3.3 | Observability platform itself is down | How do we distinguish "no signal = healthy" vs "blind"? |
| 3.4 | Alert fires but logs are missing | RCA with partial evidence? Lower confidence? |

---

## 4. Concurrency / Conflict Gaps

| # | Scenario | Decision needed |
|---|---|---|
| 4.1 | Release Agent deploying while SREAgent wants to rollback | Who wins? Coordination protocol? |
| 4.2 | Two P1 incidents on same service at once | Merge? Parallel handling? Priority rule? |
| 4.3 | Incident resolves itself while HIL approval pending | Cancel request? Auto-close? |
| 4.4 | Engineer manually fixes while agent still analyzing | Agent detects self-resolution? |

---

## 5. Playbook Gaps

| # | Scenario | Decision needed |
|---|---|---|
| 5.1 | Playbook partially executes then fails | Rollback partial changes? State recovery? |
| 5.2 | Playbook takes longer than expected | Timeout? Let it run? Escalate? |
| 5.3 | Two playbooks match the same incident | Which one runs? Sequence? |
| 5.4 | Playbook needs credentials that rotated | Auth failure handling? |

---

## 6. RCA Confidence Gaps

| # | Scenario | Decision needed |
|---|---|---|
| 6.1 | Confidence threshold number | Exact cutoff — 50%? 70%? 80%? |
| 6.2 | Multiple RCA hypotheses at similar confidence | Show top 1 or all? |
| 6.3 | Zero viable hypotheses | "I don't know" response vs. force a guess |
| 6.4 | Claude hallucinates an RCA | Validation step before showing to engineer? |

---

## 7. Notification Gaps

| # | Scenario | Decision needed |
|---|---|---|
| 7.1 | Slack + PagerDuty both down | Email fallback? SMS? |
| 7.2 | On-call schedule has a gap (no one assigned) | Who gets paged? |
| 7.3 | Engineer on vacation but still primary on-call | Auto-skip logic? |
| 7.4 | Alert storm — 50 incidents in 2 min | Batch notifications? Throttling? |

---

## 8. Data / Privacy Gaps

| # | Scenario | Decision needed |
|---|---|---|
| 8.1 | Log contains PII (email, credit card) | Mask before sending to Claude? Redact in UI? |
| 8.2 | User exercises GDPR deletion right | Conflict with 36-month audit retention — which wins? |
| 8.3 | Incident evidence needs to cross regions (EU → US LLM) | Data residency handling? |

---

## 9. Demo-Specific Gaps (Hackathon)

| # | Scenario | Decision needed |
|---|---|---|
| 9.1 | Live K8s cluster fails during demo | Pre-recorded fallback? Mocked signals? |
| 9.2 | Claude API slow during demo | Cached responses for known scenarios? |
| 9.3 | Judge asks "what if X" and X isn't built | Disclaimer list of "V2 scope" items ready |

---

## 10. Lifecycle Gaps

| # | Scenario | Decision needed |
|---|---|---|
| 10.1 | Service deprecated — how is it removed from monitoring? | De-onboarding flow not in BRD |
| 10.2 | Playbook becomes stale / wrong | Review cadence? Auto-flag unused playbooks? |
| 10.3 | SLO target changes mid-incident | Recalculate error budget retroactively? |

---

## Top 5 to Lock Before Building

1. **HIL-2 timeout rule** — e.g., 10 min no response → escalate to secondary → 20 min → VP Engineering → never auto-act
2. **Confidence threshold** — e.g., ≥ 75% = show to engineer with recommendation; < 75% = escalate without RCA recommendation
3. **Agent failure fallback** — native observability platform alerts stay on as always-on safety net
4. **Playbook conflict resolution** — FIFO with lock on target resource
5. **PII masking** — regex-based redaction before any LLM call

---

*This document captures gaps not addressed in BRD-020 V1. To be reviewed with Rais Ahamad (BRD Author) and Raj Kumar (Business Requestor) before implementation kickoff.*
