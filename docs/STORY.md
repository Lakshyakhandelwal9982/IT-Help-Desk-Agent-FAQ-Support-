# IT Help Desk Agent — A Day in the Life
**What we're building and what it actually does — told through one full day at the hackathon.**

---

## What This Agent Is

Imagine every employee at the company had their own personal IT specialist. Available instantly. Never sleeps. Never gets annoyed at the same question asked twenty times. Knows every piece of IT documentation ever written. Follows every company policy to the letter. Keeps a perfect record of everything.

That's what we're building.

It's an **AI-powered IT Help Desk Agent** that lives inside a chat window. Employees talk to it the way they'd talk to a person. It answers their questions, walks them through fixes, grants them access to things they need, and only brings in a human when it genuinely has to.

**Agent Code:** `AG-IT-0426-001`

---

## Meet the Cast

For this story, meet six people. Each one represents a role in the system. By the end of the day, all six of them will have touched the agent in some way.

| Name | Role | What they do |
|------|------|--------------|
| **Priya** | Employee / Participant | Works on her hackathon project, needs IT help |
| **Yogesh** | IT Content Owner | Writes and maintains FAQ articles |
| **Swaroop** | IT Operations Lead | Approves articles and tools |
| **Rahul** | IT Support Agent | Handles tickets that the bot can't solve |
| **Rajib** | IT Operations Manager | Watches dashboards, approves access, oversees SLAs |
| **Platform Engineer** | Builds automations in the Tool Builder | Creates new tools |

---

## 8:45 AM — Priya walks into the hackathon

Priya's a new hire, day one on the job, here for a week-long hackathon. She's excited and completely lost. Her welcome email said "IT Help Desk is in the bot — just open the chat."

She opens the chat window.

---

### 8:46 AM — "Where do I collect my laptop?"

```
  Priya:  Hi! I just arrived. Where do I collect my laptop?

    Bot:  Visit the Indira Nooyi Cabin, the first cabin on the left
          when entering the right wing of the office. You'll sign an
          Equipment Issuance Form when you collect the device.
          
          Was this helpful?  ⭐⭐⭐⭐⭐
```

**What happened behind the scenes:**

1. Her message was sent to the orchestrator
2. The orchestrator turned her words into a 1024-number fingerprint (an "embedding") via Voyage AI — about 200 milliseconds
3. The system searched all the published articles in the knowledge base for the ones with the most similar meaning fingerprints
4. Top match: the article titled *"Where can I collect an IT asset?"* — with high confidence (0.81)
5. The article's text was bundled up and passed to Claude along with Priya's question
6. Claude wrote an answer grounded in the article's content (it can't invent things — it only answers from what it was given)
7. An entry was written to the interaction log and the audit trail
8. Response delivered: 2.1 seconds from click to answer

She rates it 5 stars. Session closed.

---

### 9:10 AM — "What's the Wi-Fi password?"

```
  Priya:  How do I connect to the Wi-Fi?

    Bot:  I found a troubleshooting guide. Let's walk through it.

          Step 1 of 4: Go to Wi-Fi settings on your laptop.
          
          [✅ Done]  [❌ Need help]
```

This one's different — the matched article has a `steps` array, meaning it's a guided walkthrough, not a one-shot answer.

```
  Priya:  [clicks Done]

    Bot:  Step 2 of 4: Select the "Hackathon 2026" network
          from the list.
```

Priya's laptop connects. She clicks through steps 3 and 4 and marks it resolved.

**What's different here:**

The bot didn't dump all four steps at once. It presented them one at a time, waited for her to confirm, then moved to the next. This is a **state machine** — the session remembers exactly which step she's on between messages. If Priya closes the chat and comes back an hour later, it'll pick up where she left off.

The session state went: `ACTIVE → TROUBLESHOOTING → RESOLVED`.

---

## 10:35 AM — "My laptop won't turn on"

An hour later, Priya's laptop dies. Just won't power on.

```
  Priya:  My laptop isn't turning on at all. Nothing happens.

    Bot:  I found a troubleshooting guide. Let's try these one by one.

          Step 1 of 5: Check that the charger is properly plugged in.
          
          [✅ Fixed]  [❌ Still not working]
```

```
  Priya:  [clicks Still not working]

    Bot:  Step 2 of 5: Try a different power outlet.
```

```
  Priya:  [clicks Still not working]

    Bot:  Step 3 of 5: Check the charging indicator light on the laptop.
```

She clicks "still not working." No light. Step 4 tells her to press and hold the power button for 15 seconds. Nothing.

```
  Priya:  [clicks Still not working]

    Bot:  Step 5 of 5: If it still does not turn on, visit the
          IT Helpdesk Booth.

          [✅ Will do]  [❌ Something else]
```

Priya's frustrated. She's got three hours until the first demo. She clicks "Something else."

```
    Bot:  I've walked through all available steps and the issue
          isn't resolved. I've opened a support ticket with the full
          context for you.
          
          Ticket: #ESC-2026-04-21-0007
          Priority: Medium
          SLA: 4 hours
          
          A support agent will reach out shortly.
```

**What just happened:**

The bot didn't just give up — it packaged everything it learned for the human. The ticket that landed in Rahul's (IT Support Agent) queue already has:
- The original question
- Which article was matched
- All five steps that were tried, in order
- Where things failed (step 5 — hardware unresponsive)
- A 4-hour SLA clock

Rahul doesn't have to ask Priya to start over. He opens the ticket, sees everything at a glance, grabs a replacement laptop from the spares rack, and walks over. Ticket closed in 20 minutes.

In the audit trail, this entire exchange is now stamped permanently — 7 entries in total, covering query-received, intent-matched, five step-presented-and-confirmed events, and the escalation-triggered.

---

## 11:50 AM — Priya needs VPN access

Her new laptop's up. She's been told she can work from a café in the evening but she'll need VPN access to reach the company network.

```
  Priya:  I need VPN access so I can work from home tonight.

    Bot:  I can help with that. One moment.

          ✓ Checking eligibility... you're a full-time employee ✓
          ✓ VPN access requires manager approval.
          
          I've submitted a VPN access request to your manager.
          Request ID: #REQ-00142
          
          You'll be notified as soon as it's approved.
```

**Inside the loop:**

When Claude read Priya's question, it didn't just answer — it recognized she was asking for an *action*. It picked the `provision_vpn_access` tool from the Tool Registry and tried to call it.

Before the tool actually ran, the Tool Runner did two checks:

1. **Eligibility:** Is this user allowed to request VPN? Interns aren't, for example. Priya's a full-time employee. Pass.
2. **Approval gate:** VPN is medium-risk — it requires her manager's approval. So instead of calling the VPN API immediately, the system creates an Access Request record and notifies her manager.

Her manager approves in Teams five minutes later. *That* triggers the actual tool run — the VPN provisioning API is called, credentials are generated, Priya is notified. From her perspective it just worked. Under the hood, three safety nets protected the company.

Every step was audit-logged.

---

## 2:15 PM — Priya asks something the bot doesn't know

```
  Priya:  How do I configure my company Slack to forward
          mentions to my personal phone?

    Bot:  I couldn't find an answer to your question in our
          knowledge base. I've raised a ticket with the IT
          support team who will get back to you within 4 hours.
          
          Ticket: #ESC-2026-04-21-0011
```

Note what the bot *didn't* do. It didn't guess. It didn't invent a plausible-sounding answer. It didn't send her to a generic Stack Overflow link. It recognized that the best matching article in the knowledge base had a confidence score below the threshold — and refused to answer.

**This is the most important property of the system.** An AI that sometimes guesses is worse than useless in an IT context — it would tell employees to run commands that break their laptops. We traded "always say something" for "say something accurate or escalate."

But something else happened too. This question got written to the **Gap Log** with the label `no_article_match`. Yogesh (IT Content Owner) sees it at the end of the day when he checks the dashboard.

---

## 4:30 PM — Yogesh writes a new article

Yogesh opens the Admin Console. He sees the Gap Log:

| Question | Times asked | Last asked |
|----------|-------------|------------|
| How do I forward Slack mentions to my phone? | 1 | 2:15 PM today |
| What's the default Git config for our monorepo? | 3 | 1:40 PM today |
| How do I request a Tableau license? | 7 | yesterday |

He clicks the Tableau one first — seven requests means it's worth writing. He fills in the form:

- **Title:** How do I request a Tableau license?
- **Category:** Software Licensing
- **Content:** A short paragraph explaining the process.
- **Steps:** Four numbered steps covering the self-service portal.
- **Tags:** `software`, `analytics`

He saves. The article is now in **DRAFT** state. He clicks "Submit for Review."

Status flips to **PENDING_REVIEW**. It appears in Swaroop's approval queue. It is *not* yet searchable by the bot.

---

## 4:45 PM — Swaroop reviews and approves

Swaroop (IT Operations Lead) opens his approval queue. Three articles pending. He reads Yogesh's Tableau article, verifies the process is accurate, clicks Approve with a note: *"Looks good. Published."*

The system does several things atomically:
1. Article status changes to **PUBLISHED**
2. The text gets split into chunks (around 500 words each)
3. Each chunk is sent to Voyage AI and converted to a 1024-dimensional fingerprint
4. The chunks and fingerprints are stored in the vector database
5. Two audit entries are written: `CONTENT_APPROVED` and `ARTICLE_PUBLISHED`

Total elapsed time: under 10 seconds.

**The article is now live.** The very next employee who asks about Tableau licenses will find it. The system didn't need to be redeployed, didn't need a cache to expire, didn't need an engineer involved.

Also enforced automatically: Yogesh (the author) *cannot approve his own article*. If he'd tried, the system would have returned a 403 error. This rule is enforced at the API level — not just hidden in the UI.

---

## 5:00 PM — Rajib checks the dashboard

Rajib (IT Operations Manager) opens the Analytics dashboard to review how the day went.

### Resolution Summary — Today
| Metric | Value |
|--------|-------|
| Total queries | 247 |
| Resolved by bot | 194 (78.5%) |
| Escalated to humans | 53 (21.5%) |
| Avg user rating | 4.6 / 5 |
| SLA breaches | 0 |

### Top Categories
| Category | Queries |
|----------|---------|
| Network | 63 |
| Asset Management | 48 |
| Troubleshooting | 41 |
| System Setup | 29 |
| Access | 22 |

### Gap Log — Top Unanswered
| Question | Count |
|----------|-------|
| Slack mention forwarding | 1 |
| Monorepo Git config | 3 |
| Tableau licensing | 7 → *now addressed by new article* |

Rajib exports the audit log for the compliance team — they asked for a weekly CSV. He filters by event type `ACCESS_GRANTED` and date range, clicks Export. A clean CSV lands on his desktop.

He sends the file to compliance. Compliance can verify: every access granted today was approved by the right role, no one self-approved, no records look edited (they can't be — the table is append-only at the database level).

---

## 5:15 PM — The Platform Engineer builds a new tool

Rajib notices the `monorepo Git config` question keeps coming up (3 times today, 14 this week). It's not really an article — it's an automation opportunity. He pings the Platform Engineer.

The Platform Engineer opens the **Tool Builder** and creates a new tool:

- **Name:** `setup_monorepo_git_config`
- **Description:** *"Configure the standard monorepo Git settings for the current user — hooks, aliases, signing. Runs automatically on the user's behalf."*
- **API endpoint:** the internal developer-tools service
- **Parameters:** username, workstation ID
- **Eligibility:** must be a developer role
- **Approval:** auto (low risk)

She saves it, tests it in the sandbox, submits for review. Swaroop approves.

**The next developer who asks "how do I set up Git for the monorepo?" will get the tool executed for them automatically.** No engineer got looped in for each request.

---

## 6:00 PM — End of day

At day's end, the system has quietly handled 247 queries with no humans required for 78% of them. Three support agents handled the remaining 53. Two new knowledge articles were published (with proper review). One new automation tool went live. Every single action is permanently recorded in the audit log.

Priya, the new hire, got everything she needed without ever waiting in a queue. She rated her interactions 4.8 stars on average.

Nobody had a bad day.

---

## What Each Piece Contributed

This story touched every major part of the system. Here's the quick index:

| Story moment | What was exercised |
|--------------|-------------------|
| "Where do I collect my laptop?" | FAQ answering via RAG search |
| Wi-Fi setup | Multi-step walkthrough flow |
| Laptop won't turn on | Troubleshooting state machine + escalation with context |
| VPN request | Agentic tool use + eligibility check + approval gate |
| Slack question | Confidence threshold + gap log |
| Yogesh writes article | Content lifecycle (DRAFT → PENDING_REVIEW) |
| Swaroop approves | Approval workflow + auto-indexing + self-approval prevention |
| Rajib's dashboard | Analytics, audit log, CSV export |
| New Git config tool | Tool Builder + tool review workflow |

---

## Why This Matters

A chatbot that answers FAQs isn't new. What makes this agent different is the system *around* the chatbot:

- **It won't hallucinate.** The bot only answers from approved, reviewed content. Confidence too low? Escalate instead of guess.
- **It won't leak.** Role-based access control on every endpoint. Eligibility checks before every action. High-risk tools require dual approval.
- **It won't forget.** Every action — every query, match, approval, tool call — is written to an append-only audit log. Compliance-ready.
- **It can't be tampered with.** Audit records cannot be edited or deleted. Authors cannot approve their own work.
- **It gets better on its own.** The Gap Log surfaces what to write next. The Tool Registry surfaces what to automate next. The dashboards show what to fix first.

Put together: you get a support system that handles **most** of the workload autonomously, escalates intelligently, tracks everything, follows policy, and improves itself over time.

That's what we're building.

---

## The Plan

**What's shipping now (V1):**
- Chat interface for employees
- RAG-based question answering from structured FAQs and uploaded documents (PDF, Word, Excel, PowerPoint)
- Multi-step troubleshooting with state persistence
- Escalation workflow with full-context handoff and 4-hour SLA
- Content lifecycle (draft → review → publish) with two-step approval
- Tool Builder and Tool Registry — no-code automations
- Access Request workflow with eligibility rules and approval gates
- Six distinct role-based UIs
- Analytics dashboard for Ops Manager
- Append-only Audit Log with CSV export
- Background SLA monitor

**Next up:**
- Microsoft Teams bot integration (chat in the tool people already use)
- Slack adapter
- Confluence / SharePoint / Notion auto-sync
- Auto-revocation of expired temporary access

---

*This is the IT Help Desk Agent. It's not just a chatbot. It's an end-to-end IT operations system with AI as the front door.*
