# BRD Gaps & Our Enhancements
**IT Help Desk Agent — AG-IT-0426-001**  
*What was missing from the BRD, and what we added on top to make this production-ready.*

---

## Part 1 — What's Missing from the BRD

The V1 BRD is a solid business document, but there are places where the business didn't commit to a decision. A developer cannot fill these in alone — they need Swaroop, Yogesh, Rajib in a room.

**A BRD is supposed to tell you *what* the business needs and *how well*. It is not supposed to tell you which database to use or which AI model to pick** — those are architecture choices downstream. So we're only listing things where the *business* left ambiguity, not where the document stayed rightly high-level.

### The 20 Real Gaps

#### A. Numbers the Business Never Committed To

| # | Gap | Why it blocks delivery |
|---|-----|-----------------------|
| 1 | **Confidence threshold value** is missing | BRD says "configured threshold" 6 times. 0.5 vs 0.75 are opposite UX decisions. Business must pick. |
| 2 | **SLA duration** unspecified | "SLA Escalation" mentioned — but 2 hours? 4 hours? Per priority? |
| 3 | **Priority levels** undefined | "Priority flag" referenced, no enum or criteria |
| 4 | **Review cycle duration** unspecified | 30/60/90 days? Per category? |
| 5 | **Capacity target** literally "TBD" (NFR-02) | Cannot size infrastructure without a number |
| 6 | **Data retention by type** not split | One 3-year blanket number; compliance may need different periods for interaction data vs audit vs gap log |
| 7 | **Rating scale** not defined | 5 stars? Thumbs? Mandatory? With comments? |

#### B. Scope Decisions the Business Avoided

| # | Gap | Why it blocks delivery |
|---|-----|-----------------------|
| 8 | **Channel platform** not chosen | "Chat Platform API" referenced abstractly — Teams vs Slack vs custom web are very different builds |
| 9 | **Authentication method** unspecified | SSO, Azure AD, email/password? Affects every screen |
| 10 | **Document ingestion scope** unclear | BRD only mentions articles authored in the console. Can we upload existing PDFs/Word/Excel? Business must say. |
| 11 | **Action-taking scope** unclear | BRD is pure FAQ. Can the bot provision VPN, reset passwords? Business must say. |

#### C. Happy Path Described, Edge Cases Skipped

| # | Gap | Why it blocks delivery |
|---|-----|-----------------------|
| 12 | **Low-confidence match UX** incomplete | BR-001 says "present closest match and ask user to confirm" — but then what? Yes → answer? No → escalate? |
| 13 | **Mid-flow troubleshooting** behaviors | Can user go back? Skip? Stop responding? Add context? |
| 14 | **Multiple intents in one query** | "My laptop won't start and I need VPN" — BRD assumes one intent |
| 15 | **Multi-turn context** | "What's the Wi-Fi?" then "What's the password?" — does the bot connect them? |
| 16 | **Gap → Article workflow** | Gap log is reviewed "on a schedule" — but no workflow from "we spotted a gap" to "article is drafted" |
| 17 | **Escalation handoff** mechanism | Real-time chat takeover? Ticket creation? Does user repeat context to the human? |

#### D. Role / Measurement Definitions

| # | Gap | Why it blocks delivery |
|---|-----|-----------------------|
| 18 | **Role inconsistency** | Platform Engineer in access table but not in HIL guidance; "Compliance Reviewer" in UI-07 but never defined; "Head of IT Operations" in reports-to but not a role |
| 19 | **First user bootstrap** | Who provisions the first Content Owner? Chicken-and-egg |
| 20 | **Metric definitions** vague | "User Satisfaction Score" — mean? weighted? "HIL Override Rate" as defined cannot be measured because no workflow creates the data |

### What This Means for Anyone Following Only the BRD

A team following only this document would ship a **V0.5 system**: FAQ-only, no action-taking, no way to ingest existing company documentation, unclear on confidence behavior, no SLA numbers, ambiguous on edge cases. Technically compliant but not production-ready.

---

## Part 2 — What We Added On Top

The BRD describes a classic FAQ bot. What we actually built is closer to an **IT Operations Platform with AI at the front door**. Here's what we added, why, and what changes because of it.

---

### 🔧 Enhancement 1 — Tool Builder + Agentic Tool Use

**The BRD gap:** It treats the agent as a read-only FAQ lookup system. Every real IT conversation is half "explain this" and half "just do this for me" — the BRD ignores the second half.

#### Our Intent
Make the bot able to **take actions**, not just explain them. And make new actions addable by IT Platform Engineers **without writing code**.

#### What It Actually Is
Two things working together:

1. **A Tool Registry** — a database of callable automations (e.g., "provision VPN", "reset password", "submit access request"). Each tool has:
   - A name and description (the description matters — the AI reads it to decide *when* to use the tool)
   - API endpoint and auth details
   - Input parameters
   - Eligibility rules (who can trigger it)
   - Approval requirements (auto-approve, manager, dual approval)

2. **An Agentic Loop** inside the agent — when Claude decides a user's request needs an action, it doesn't just answer; it calls the relevant tool. The orchestrator runs the tool (after eligibility and approval checks), feeds the result back to Claude, which then writes the final user-facing answer.

#### Example — What Changes for the User

**Without the Tool Builder (BRD-only):**
```
User:  I need VPN access for working from home this week.
  Bot: Here's our VPN access policy article [shows a 3-page doc].
       You'll need to email it-access@company.com with your manager in copy.
```

**With the Tool Builder (our enhancement):**
```
User:  I need VPN access for working from home this week.
  Bot: Checking eligibility... you're a full-time employee ✓
       VPN access requires manager approval — I've sent the request to Rajib.
       Request ID: REQ-00142. You'll be notified when approved.

[5 minutes later, Rajib approves in Teams]
  Bot: Your VPN access is now active. Credentials sent to your work email.
```

**Time saved:** Going from 4 hours (email, wait, follow-up) to 5 minutes. No support agent involved.

#### The Control Layer (Why This Isn't Dangerous)

Every tool call goes through three gates **before** the external API is ever called:

1. **Eligibility check** — interns can't request admin access; rules are enforced automatically
2. **Approval gate** — high-risk tools (admin access) require dual approval; medium-risk (VPN) need manager; low-risk (public drive read) auto-approve
3. **Audit trail** — every tool call, every approval, every outcome is logged to the append-only audit log

So we kept everything the BRD demanded (approval gates, audit trail, role restrictions) while *massively* expanding what the agent can do.

---

### 📄 Enhancement 2 — Legacy Document Ingestion

**The BRD gap:** It says articles are authored in the admin console. But every IT team has hundreds of existing PDFs, Word docs, Excel runbooks, and PowerPoint decks. Re-typing all of them into a console is a non-starter.

#### Our Intent
Let IT teams **upload the documentation they already have**, and have it become searchable in the same knowledge base as authored articles.

#### What It Actually Is
A pipeline that turns any common document into searchable chunks:

```
Upload PDF / Word / Excel / PowerPoint
    ↓
Detect file type, use the right parser to extract all text
    ↓
Split text into 500-word overlapping chunks
    ↓
Create a meaning fingerprint for each chunk (Voyage AI)
    ↓
Store chunks as "Pending Review"
    ↓
Ops Lead approves → chunks become searchable
```

Uploaded content follows the **same approval workflow** as authored articles — nothing becomes searchable until an Ops Lead approves.

#### Example — What Changes

**Without this (BRD-only):**
IT has a 47-page "Hackathon 2026 IT Runbook.pdf" with every policy, contact, and procedure. To make it searchable, someone would have to manually retype 47 articles into the admin console. Takes a week. Nobody does it. The runbook stays in a shared drive. When users ask the bot about anything in it, the bot says "I don't know."

**With this (our enhancement):**
```
Yogesh (Content Owner):  uploads "Hackathon 2026 IT Runbook.pdf" — drag and drop
System:                   extracts text, creates 68 chunks, embeds each one [~3 minutes]
Swaroop (Ops Lead):       opens the review queue, scans chunks, clicks "Approve document"
                          → all 68 chunks are live and searchable immediately

User at 9 AM:  What's the printer setup for the hackathon venue?
         Bot: [finds the right chunk in the runbook, answers accurately]
```

**Time saved:** Going from 1 week to 5 minutes to make existing documentation searchable.

#### Supported formats
PDF, Word (.docx), Excel (.xlsx), PowerPoint (.pptx), plain text, Markdown.

---

### 🔒 Enhancement 3 — Access Request Workflow

**The BRD gap:** It mentions "escalation to IT support" but has no concept of **structured access provisioning**. In reality, the most repetitive IT task is "please give me access to X".

#### Our Intent
Turn access provisioning from a manual ticket-and-wait process into a **policy-enforced workflow** where eligibility is checked automatically, approvals are routed to the right approver, and provisioning is triggered only when approved.

#### What It Actually Is
A complete request lifecycle with automatic state transitions:

```
User asks for access
   ↓
Eligibility check (user's role allows this? yes/no)
   ↓
Risk-based approval routing:
   • LOW risk  → auto-approve
   • MEDIUM    → manager approval
   • HIGH      → manager AND Ops Lead approval
   ↓
Request created with a 30-day expiry
   ↓
Approver sees it in their queue, approves or rejects
   ↓
On approval → tool is triggered → provisioning happens
   ↓
User notified → audit trail written
   ↓
Temporary access auto-revoked when expiry passes
```

#### Example — What Changes

**Without this (BRD-only):**
A user asks for access to the shared finance drive. The bot has no structured response. It creates a generic escalation ticket. A support agent reads it, emails the user, then emails the drive owner, then emails the manager to approve, then eventually manually adds the user. Takes 2 days. No policy enforcement — same agent could grant admin access to an intern because no eligibility check exists.

**With this (our enhancement):**
```
Intern user:  Can I have admin access to production?
         Bot: I've checked eligibility — your role cannot be granted admin production
              access per IT policy. I cannot submit this request.
              
              If you believe this is needed for your work, please speak to your
              manager about a role change first.

Full-time user:  I need access to the finance shared drive to review Q1 reports.
            Bot: I've submitted your access request.
                  Request ID: REQ-00143.
                  Approval routed to: finance drive owner (Kavita) and your manager.
                  Once both approve, access will be auto-provisioned.
                  Expires: 30 days from approval (event-scoped).
```

**What this prevents:** Out-of-policy access grants. Mis-routed approvals. Forgotten revocations. Audit-trail gaps.

---

### 🔄 Enhancement 4 — Gap Log → Action Loop

**The BRD gap:** It says the gap log is "reviewed on a configured schedule" but defines no workflow from "we spotted a gap" to "gap is addressed". It just sits there.

#### Our Intent
Make the gap log a **feedback loop** that directly drives content creation and automation building — so the system gets smarter week over week.

#### What It Actually Is
Two review paths depending on what the gap is:

1. **Content gap** → Content Owner drafts a new article from the gap entry with one click  
2. **Automation gap** → Platform Engineer sees this was a "tool wanted but doesn't exist" signal, builds the tool in the Tool Builder

Each path closes the loop: a new approved article or a new published tool makes the same question answer itself next time.

#### Example — What Changes

**Without this (BRD-only):**
The gap log grows into a list of 500 unanswered questions nobody looks at. Same questions get asked, bot can't answer, tickets pile up.

**With this (our enhancement):**

Week 1:
- Gap log shows "How do I request a Tableau license?" asked 7 times
- Yogesh (Content Owner) opens the gap, clicks "Create article", writes it, submits for review
- Swaroop approves → article is live

Week 2:
- The same question now gets answered instantly every time, zero escalations on it
- The gap log has new entries — the team addresses those

Over 3 months:
- Gap rate drops from 30% of queries to 5% as the knowledge base compounds

**What this creates:** A system that improves itself with almost no engineering effort.

---

### 🎨 Enhancement 5 — Production-Grade UI

**The BRD gap:** It lists 7 UI components but says nothing about quality, design system, responsive behavior, or accessibility. A team could ship a raw HTML form and technically comply.

#### Our Intent
Build interfaces that IT staff actually enjoy using — so adoption sticks and the system doesn't get abandoned for email chains.

#### What It Is
- Consistent design system (color tokens, typography, spacing, shadows)
- Smooth transitions and animations on state changes
- Skeleton loaders during data fetches (no layout jumps)
- Real-time feedback on user actions (toasts, inline errors)
- Role-adaptive sidebar — each role sees only what they can use
- Responsive layouts that work on laptop and tablet

Not fancy for fancy's sake — each piece reduces cognitive load for the user.

---

### 🔐 Enhancement 6 — Self-Approval Prevention (Enforced, Not Just Documented)

**The BRD gap:** BR-004 says "IT reviewer approval" is required. It doesn't explicitly say *someone cannot approve their own work*. A team could build a system where a Content Owner who also has Ops Lead role could approve their own article.

#### Our Intent
Make the separation of duties **enforced at the API level**, not just implied by role design.

#### What It Actually Is
Every approval endpoint (articles, tools, access requests) has a hard check: if the approver's user ID matches the author's user ID, the request is rejected with a 403 — even if the approver has the right role.

#### Example
```
Yogesh creates an article as Content Owner.
Yogesh is also granted the Ops Lead role (unusual but possible).
Yogesh tries to approve his own article.
System:  403 Forbidden — "You cannot approve your own article"
```

This closes a compliance gap that auditors would otherwise flag.

---

### 📊 Enhancement 7 — SLA Monitor (Background Service)

**The BRD gap:** Section 4.1 mentions "SLA Escalation for Unresolved Escalations generates an alert to the IT Operations Manager" — but gives no mechanism. A passive system would miss breaches unless a human manually checked.

#### Our Intent
Make SLA compliance **active, not passive**. The system watches itself.

#### What It Actually Is
A background process that wakes up every 5 minutes and checks: are there any open escalations past their SLA deadline? If yes, their status is flipped to `SLA_BREACHED` and the Ops Manager is alerted automatically.

#### Example
```
10:00 AM — Priya's laptop escalation created, 4h SLA → deadline 2:00 PM
2:05 PM  — SLA monitor wakes up, sees escalation still open past deadline
         → flips status to SLA_BREACHED
         → Rajib (Ops Manager) gets an alert
         → audit log records the breach
```

Without this, breaches go unnoticed until someone reports them.

---

## Part 3 — Summary

### What the BRD Gave Us
A solid foundation: core business rules, roles, approval workflows, audit requirements, the 16 starter FAQs, the metrics to aim for.

### What the BRD Left Ambiguous
About 20 business decisions — confidence threshold value, SLA numbers, priority levels, capacity, data retention per type, rating scale, channel platform, authentication method, edge-case flows, role consistency, scope of document ingestion and tools, metric definitions.

### What We Added Beyond the BRD

| Enhancement | What Problem It Solves |
|-------------|----------------------|
| **Tool Builder + Agentic Tool Use** | The bot can now *do* things, not just answer. New tools are built with no code. |
| **Legacy Document Ingestion** | Existing PDFs / Word / Excel / PPT become searchable without manual retyping. |
| **Access Request Workflow** | Access provisioning becomes policy-enforced with eligibility checks and approval gates. |
| **Gap Log → Action Loop** | The gap log becomes a feedback loop driving content and automation additions. |
| **Production-Grade UI** | Interfaces people actually want to use, with design system + a11y basics. |
| **Enforced Self-Approval Prevention** | Separation of duties enforced at the API, not just the role design. |
| **Active SLA Monitor** | SLA breaches are detected automatically instead of depending on human checks. |

### The Net Effect
The BRD describes a **V1 FAQ Support Agent**. What we've actually built is a **V1 IT Operations Platform** — the FAQ bot is now the front door to an end-to-end system that answers, acts, learns, and enforces policy.

Same rules. More power. Same compliance. Much bigger value.
