# IT Help Desk Agent — High-Level Design
**Document Code:** AG-IT-0426-001  
**Version:** 1.0 — April 2026  
**Requested by:** Swaroop · IT Department  
**Prepared by:** Yogesh Y  ·  **Reviewed by:** Rajib Basu

---

## 1. What We Are Building

An **AI-powered IT Help Desk assistant** that answers employee IT questions instantly over chat, walks them through troubleshooting one step at a time, raises access requests on their behalf, and hands off to human support only when it genuinely needs to.

Think of it as giving every employee their own personal IT specialist who is available 24/7, never has a queue, and always follows the right process.

### The Problem We Are Solving

During high-pressure events like our hackathons, the IT helpdesk gets hit with hundreds of the same questions — *"What's the Wi-Fi password?"*, *"My laptop won't turn on"*, *"Where do I collect my assets?"*. Our support team ends up answering the same five questions all day instead of helping with the real problems.

At the same time:
- New joiners wait days for simple access (VPN, Drive, software licenses)
- Knowledge is buried across Confluence, PDFs, Slack, and people's heads
- There's no record of who asked what, so we can't improve
- No one has time to audit what the support team actually did

### What Success Looks Like

| Before | After |
|--------|-------|
| 5-minute wait for "where's the Wi-Fi?" | Answered in under 3 seconds |
| Same question asked 100× per day | Answered once, stored forever |
| Manual VPN provisioning takes 4 hours | Request raised and approved in 10 minutes |
| No audit trail of support actions | Every action logged, immutable, exportable |
| Knowledge scattered everywhere | One searchable brain, reviewed and approved |

---

## 2. Who Uses This System

Six types of people, each with different goals:

| Role | What They Do |
|------|-------------|
| **Employee (End User)** | Asks IT questions in chat, follows troubleshooting steps, requests access to tools |
| **IT Content Owner** | Writes FAQ articles, uploads legacy documents (PDFs, Word), keeps knowledge fresh |
| **IT Operations Lead** | Reviews and approves articles before they go live, approves new automations |
| **IT Support Agent** | Takes on escalated queries when the bot can't solve them, records outcomes |
| **IT Operations Manager** | Watches dashboards, tracks SLA breaches, approves risky access requests |
| **IT Platform Engineer** | Builds new automation tools (VPN provisioning, password reset, etc.) with no code |

Everyone sees a different UI based on their role — an employee only sees Chat, while a Platform Engineer sees the full Tool Builder and configuration screens.

![System Architecture](images/hld-architecture.svg)

---

## 3. How It Works — The Big Picture

### A Day in the Life of an Employee

```
  9:15 AM  — "How do I connect to the Wi-Fi?"
            → Bot finds the FAQ → answers instantly in 2 seconds

 10:30 AM  — "My laptop won't turn on"
            → Bot identifies this is a troubleshooting flow
            → Walks user through 5 steps, one at a time
            → User confirms step 3 worked → bot closes the ticket

  2:00 PM  — "I need VPN access to work from home this week"
            → Bot checks the user's role is eligible (full-time employees only)
            → Raises an access request to the manager
            → Manager approves in Teams → VPN auto-provisioned
            → User notified

  4:45 PM  — "How do I reset my Windows 11 domain trust?"
            → Bot has no matching article → does not guess
            → Logs this as a "content gap" for IT to address
            → Escalates to a human support agent with context
            → 4-hour SLA clock starts
```

### The Three Things the Agent Does

**1. Answers questions using the company's own knowledge.**  
The agent does not make things up. It searches an internal knowledge base of approved articles and documents, finds the most relevant pieces, and writes an answer based only on what it found. If there's no good match, it says so — it does not guess.

**2. Takes actions on behalf of the user.**  
For common IT tasks (granting access, provisioning software, resetting passwords), the agent calls real automation tools. Every action is checked for eligibility first — an intern cannot request admin access. High-risk actions require human approval.

**3. Hands off to humans when it should.**  
If the knowledge base has no match, or if the user says "no, that didn't fix it" through all troubleshooting steps, the agent creates a ticket with the full context (what was tried, what failed) and routes it to a support agent with a 4-hour response SLA.

---

## 4. The Knowledge Brain

The agent's answers are only as good as the knowledge it searches. We built two ways to feed it:

### A. Structured FAQs (written by IT Content Owners)
IT staff write articles directly in an Admin Console. Each article has a title, category, the answer, and optionally numbered steps (for troubleshooting guides). Articles go through a **review → approve → publish** workflow so nothing gets published without an IT Lead's sign-off.

### B. Legacy Documents (uploaded from anywhere)
If the company already has a 50-page runbook PDF or a Word document with VPN instructions, we can upload it. The system:
1. Extracts all the text
2. Breaks it into bite-sized chunks (about 500 words each)
3. Turns each chunk into a numerical representation called an **embedding** (a fingerprint of its meaning)
4. Stores both the chunk and its embedding in the database

When a user asks a question, we turn their question into the same kind of fingerprint and find the 5 closest-matching chunks. This is called **Retrieval-Augmented Generation (RAG)** — we retrieve real content from our KB and augment the AI's answer with it.

### Why This Matters
- The agent **cannot hallucinate** — it only answers from your approved content
- Adding 10,000 articles doesn't slow it down or make each query more expensive
- Content owners see which questions have no matching article (the "gap log") and know exactly what to write next

---

## 5. The Troubleshooting Flow

Troubleshooting is different from answering an FAQ — it needs a back-and-forth. The system handles this as a **state machine**:

![Query Flow](images/hld-dataflow.svg)

```
User: "My laptop won't turn on"

Bot: Step 1 of 5 — Check that the charger is properly plugged in.
     Did this resolve your issue?          [Yes]  [No]

User: [clicks No]

Bot: Step 2 of 5 — Try a different power outlet.
     Did this resolve your issue?          [Yes]  [No]

User: [clicks Yes]

Bot: Great, glad that resolved it! ⭐⭐⭐⭐⭐
     Please rate this interaction.
```

If the user clicks "No" on every step, the bot packages everything that was tried (which article, which steps failed, what the user originally asked) and creates an escalation. The human agent opens the ticket and immediately sees the full context — they don't start from scratch.

---

## 6. The Tool System

Answering questions is only half of what IT does. The rest is **taking actions** — granting access, provisioning software, resetting passwords.

### The Tool Builder (No-Code)
Instead of asking engineers to write custom code for each automation, we built a visual Tool Builder. IT Platform Engineers define:

- **What the tool does** (a description — the AI reads this to decide when to use it)
- **How to call it** (API endpoint, auth type)
- **Who can use it** (eligibility rules — e.g. "not an intern")
- **Approval requirements** (auto-approve, manager approval, or dual approval)
- **Messages** (success message, failure message, fallback)

Once published, the agent can start using the new tool **immediately** — no redeployment needed.

### Example Tools (in order of rollout)

**Launch (V1):** search_knowledge_base, create_escalation, submit_access_request  
**Phase 2:** provision_vpn_access, provision_drive_access, send_notification  
**Phase 3:** provision_software_license, reset_user_password  
**Phase 4:** raise_hardware_replacement, check_ticket_status  
**Phase 5+:** onboard_new_employee, setup_dev_environment, configure_mfa

### What Happens When a Tool Doesn't Exist
If a user asks something the agent can't automate, it gets logged to a **Gap Log**. Engineers see "we had 47 requests for Power BI licenses this month" and know exactly what to build next.

---

## 7. Approval and Compliance

### Every Article Is Reviewed
Content goes through `DRAFT → PENDING_REVIEW → PUBLISHED`. An Ops Lead must approve before anything becomes searchable. Authors cannot approve their own work.

### Every Action Is Logged
Every single thing that happens — a query received, an article matched, a step presented, an escalation triggered, a tool called — is written to an **append-only audit log**. These records cannot be updated or deleted. Ops Managers can filter and export them as CSV at any time for compliance.

### Every Sensitive Access Is Gated
Risk levels:
- **Low risk** (read-only public drive) → auto-approved
- **Medium risk** (VPN, software license) → manager approval
- **High risk** (admin access, root) → both manager and Ops Lead must approve

Access requests expire automatically if not actioned in 30 days. Temporary access (for events) is auto-revoked when the event ends.

### SLA Monitoring
When an escalation is created, a 4-hour SLA clock starts. A background monitor checks every 5 minutes — if an escalation is still open past its deadline, its status is flipped to `SLA_BREACHED` and the Ops Manager is alerted.

---

## 8. Where It Runs

```
     ┌───────────────────────────────────────────────┐
     │              Employee's Browser               │
     │                                               │
     │   React + Tailwind  →  Clean, fast UI         │
     └──────────────────────┬────────────────────────┘
                            │
                            ▼
     ┌───────────────────────────────────────────────┐
     │         FastAPI Backend (Python)              │
     │                                               │
     │   Handles auth, routes, agent orchestration   │
     └──────────────────────┬────────────────────────┘
                            │
            ┌───────────────┼───────────────┐
            ▼               ▼               ▼
       PostgreSQL     Voyage AI        Claude
       + pgvector     (embeddings)     (reasoning)
```

- **Today:** running locally for the hackathon demo
- **Next:** will move to Azure App Service for the real rollout
- **Next+1:** will add a **Microsoft Teams bot** so people don't even need to open a browser — they just message the bot in Teams

---

## 9. The V1 Release Plan

### What's Shipping Now
- Chat interface for employees (web)
- RAG-based question answering
- Multi-step troubleshooting flow
- Article creation and approval workflow
- Legacy document upload (PDF, Word, Excel, PowerPoint)
- Escalation queue with SLA tracking
- Access request workflow with approval gates
- Tool Builder and Tool Registry
- 6-role RBAC across every screen
- Analytics dashboard and audit log viewer

### What's Coming Next
- Microsoft Teams bot integration (Q3)
- Slack adapter (Q3)
- Confluence / SharePoint / Notion auto-sync (Q4)
- Auto-revocation of expired temporary access (Q4)
- Multi-language support (2027)

### What We Are Deliberately Not Doing in V1
- Voice interface
- Email thread ingestion
- Integration with ticketing systems (ServiceNow, Jira)
- Custom model fine-tuning

---

## 10. Why These Choices

### Why RAG instead of fine-tuning?
Fine-tuning a model on your docs costs money every time your docs change. RAG just points the model at your current docs — update the article, the next query sees the update. Zero lag, zero retraining.

### Why no-code tools?
Every IT team grows a long tail of small automations. If every one needs an engineer, you get a 6-month backlog. The Tool Builder lets IT Engineers ship a new automation in an afternoon.

### Why immutable audit logs?
Compliance. An audit log that can be edited after the fact has no legal weight. By making it append-only at the database level, we guarantee the record matches reality.

### Why role-based UIs?
Showing an employee the Tool Builder would confuse them. Showing a Platform Engineer the consumer chat would bore them. Each role sees exactly what they need, nothing more.

### Why Claude specifically?
Claude Sonnet follows complex multi-step instructions well, handles structured JSON output reliably, and supports **tool use** natively — the agent can decide to call a VPN provisioning tool mid-conversation and we don't have to write glue code.

---

## 11. What Could Go Wrong (and What We Did About It)

| Risk | Mitigation |
|------|-----------|
| AI gives a wrong answer | Only answers from approved KB content. Never invents facts. |
| Low-quality match but agent still answers | Confidence threshold — below 0.35, auto-escalate to human |
| Someone publishes a harmful article | Two-step approval. Authors can't approve their own work. |
| Rogue tool grants admin access to everyone | Eligibility rules + approval gates per tool. High-risk requires dual approval. |
| AI rate limits during peak hour | Exponential backoff retry on embeddings + LLM calls |
| Escalation sits for days | SLA monitor flips to `SLA_BREACHED` after 4 hours, alerts Ops Manager |
| Someone tampers with history | Audit log is append-only at the DB permission level |

---

## 12. Quick Reference

- **Agent code:** AG-IT-0426-001
- **Current version:** V1.0 (April 2026)
- **Languages supported:** English only (V1)
- **Target response time:** < 3 seconds
- **Target availability:** 99.9% during business hours, no maintenance during events
- **Data retention:** 3-year audit log retention
- **Concurrent session limit:** Configurable by event volume
