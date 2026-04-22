# IT Help Desk Agent — Low-Level Design
**Document Code:** AG-IT-0426-001-LLD  
**Version:** 1.0 — April 2026  
**Audience:** Anyone who wants to understand how this works, inside

---

## 1. Purpose of This Document

The HLD tells you *what we're building and why*. This document tells you *how the pieces inside actually work* — walked through in plain English, with diagrams, no code.

If you follow this end-to-end, you'll understand:
- What every moving part does
- Where data lives and why
- What happens when a user sends a message
- What happens when a document is uploaded
- How the agent decides when to call a tool
- How we prevent mistakes, fraud, and data loss

---

## 2. The Big Picture — Four Layers

Everything in the system falls into one of four layers. Each layer has a single job and only talks to the layer directly below it.

![System Architecture](images/hld-architecture.svg)

### Layer 1 — What the User Sees
This is the chat window, the admin console, the approval queue — anything rendered in a browser. It's a thin layer: it shows information and collects clicks. All the real thinking happens below.

### Layer 2 — The Receptionist
When a click or a chat message comes in from Layer 1, the receptionist checks who's asking (are they logged in? who are they?), makes sure they're allowed to do this (an employee can't approve articles), and hands the request to the right specialist in Layer 3.

### Layer 3 — The Specialists
This is where the work happens. There are eight specialists, each with their own job. They handle things like: answering chat questions, managing articles, processing document uploads, running automations, writing audit logs.

### Layer 4 — The Memory
Everything the system knows is stored here: users, articles, conversations, escalations, audit trails. Plus two external brains — one that converts text into searchable fingerprints (Voyage AI), and one that generates the actual answers (Claude).

---

## 3. The Eight Specialists

![Service Layer](images/lld-services.svg)

These are the inner workings. Each specialist does one thing well.

### The Orchestrator
This is the brain of the system. When a user sends a message, the orchestrator decides what to do with it.

It asks the knowledge engine to find relevant information. It sends that information to Claude along with the user's question. It watches what Claude says — if Claude wants to run a tool, the orchestrator runs it. If Claude is done, the orchestrator packages the answer and sends it back.

Think of it as a smart receptionist who knows who to call for every kind of question.

### The Knowledge Engine
Its job is simple: given a question, find the 5 pieces of knowledge most likely to contain the answer.

It doesn't read text the way humans do. Instead, it converts every piece of text into a list of 1024 numbers — a "fingerprint" of the meaning. When someone asks a question, it converts the question into the same kind of fingerprint and finds the pieces of content whose fingerprints are most similar.

This is why it works even if your question uses totally different words than the answer. "Wi-Fi isn't working" and "I can't get online" have similar meaning fingerprints even though the words are different.

### The Embedding Service
This is the tool that creates the fingerprints. It calls Voyage AI to convert text into numbers.

We use it in two situations: when a user asks a question (convert the question), and when a new document is uploaded (convert each chunk so it can be found later).

Voyage AI's free tier limits us to 3 requests per minute. If we hit that limit, we wait 22 seconds and try again. If it still fails, we double the wait time and try again — up to 4 times total.

### The Session Manager
A session is one conversation between a user and the bot. It remembers:
- Whose conversation this is
- What state we're in (are we mid-troubleshooting? did we resolve the issue?)
- If we're troubleshooting, which step we're on

Without this, the bot would have no memory between messages. Every "Yes" or "No" answer to a troubleshooting step needs to know what step we were on.

### The Tool Runner
Some IT tasks aren't questions — they're actions. "Give me VPN access." "Reset my password." "Order me a new laptop."

The tool runner handles these. It knows how to call external systems (VPN provisioning APIs, access management systems, etc.) safely. Before it calls anything, it checks:
- Is this user eligible for this tool? (Interns can't request admin access.)
- Does this need approval? (VPN needs manager approval; reading a public doc doesn't.)
- If approval is needed, create the approval request and wait.

Every tool call is logged so we know who requested what, when, and whether it worked.

### The Audit Logger
Every important thing that happens in the system gets written here. A query received. An article approved. A tool called. A user logged in.

The special thing about this logger: records can never be edited or deleted. Only created. This means if compliance asks "did John really approve this VPN request?", we can answer definitively.

### The Document Ingestion Pipeline
When an IT staff member uploads a PDF, Word doc, Excel sheet, or PowerPoint, this pipeline handles it:

1. It detects what kind of file it is
2. It uses the right parser to extract all the text
3. It splits the text into chunks of about 500 words (with some overlap so we don't cut important sentences in half)
4. It asks the embedding service to create a fingerprint for each chunk
5. It saves the chunks and fingerprints so they can be searched

Uploaded content starts as "pending review" — it can't be used in answers until an Ops Lead approves it.

### The SLA Monitor
This runs in the background, checking every 5 minutes for any escalations that are past their deadline. When it finds one, it flips the status to "SLA Breached" and alerts the Ops Manager.

It's a watchdog that never sleeps, so nothing falls through the cracks.

---

## 4. What the System Remembers

![Database Schema](images/lld-schema.svg)

The system's memory is split into eleven different "notebooks". Each notebook has one kind of thing in it.

### People & Conversations
- **Users notebook** — Every person who can log in. Has their name, email, role (Employee, Content Owner, etc.), and who their manager is.
- **Sessions notebook** — Every conversation someone has with the bot. Includes what state it's in (active, troubleshooting, resolved).
- **Interaction notebook** — Every single question asked and answer given. What the user asked, what article was matched, what confidence we had, whether it resolved, how they rated it.

### Knowledge
- **Articles notebook** — The hand-written FAQ articles. Title, category, content, optional steps, status (draft/published/etc), who wrote it, who reviewed it.
- **Chunks notebook** — The searchable units. Each chunk is about 500 words plus a fingerprint. Articles get split into multiple chunks. Documents also contribute chunks here.
- **Documents notebook** — Uploaded PDFs, Word docs, etc. with metadata about when they were uploaded and who approved them.

### Operations
- **Escalations notebook** — Tickets where the bot couldn't help and needs a human. Includes the original question, what was tried, when it was raised, the SLA deadline, which agent is handling it.
- **Access Requests notebook** — Pending and completed requests for access to tools or resources. Who asked, what for, who approved, when it expires.
- **Tools notebook** — The registry of automations the bot can run. Each entry has a name, description, API endpoint, eligibility rules, approval requirements.

### Compliance
- **Audit notebook** — The immutable log of everything that happens. Every row is timestamped. Rows can never be changed or deleted.
- **Gap notebook** — Questions the bot couldn't answer. Used by content owners to figure out what articles to write next.

---

## 5. A Complete Example — "My laptop won't turn on"

Let's follow one query all the way through.

![Query Flow](images/hld-dataflow.svg)

### What the user sees
```
9:47 AM  User types: "My laptop won't turn on"
```

### What happens behind the scenes

**Step 1 — The message arrives**  
The browser sends the message to the receptionist (Layer 2). The receptionist checks the user's login token — it's valid. The user is an employee. Employees are allowed to send chat messages. The message is passed to the orchestrator.

**Step 2 — Is this part of an ongoing conversation?**  
The orchestrator asks the session manager: does this user have an active conversation already? In this case, no — so a new session is created, marked "Active".

**Step 3 — Create a fingerprint of the question**  
The orchestrator sends "My laptop won't turn on" to the embedding service. The embedding service sends it to Voyage AI, which returns a list of 1024 numbers — the meaning fingerprint of that question. This takes about 200 milliseconds.

**Step 4 — Search the knowledge base**  
The knowledge engine compares this fingerprint against every chunk in the database. It returns the 5 chunks whose fingerprints are most similar. The top match is a chunk from the article "My laptop is not turning on. What should I do?" — similarity score 0.72.

**Step 5 — Is the match good enough?**  
- Score above 0.50 → we're confident, proceed to answer
- Score above 0.35 → uncertain but plausible, still try
- Below 0.35 → no real match, escalate to a human

Our 0.72 is confident. Proceed.

**Step 6 — Build context and ask Claude**  
The orchestrator packages the 5 matching chunks along with the user's question and sends everything to Claude. It also includes the current list of available tools ("search_knowledge_base", "create_escalation", etc.) in case Claude decides to use one.

**Step 7 — Claude reads and decides**  
Claude reads the context and recognizes this is a troubleshooting article with 5 steps. It returns structured JSON saying: "This is a troubleshooting flow. Present one step at a time."

**Step 8 — Start the troubleshooting flow**  
The orchestrator sees Claude flagged this as troubleshooting. It flips the session state to "Troubleshooting", notes we're on step 0, and sends only the first step back to the user.

### What the user sees next
```
9:47 AM  Bot: I found a troubleshooting guide.

         Step 1 of 5: Check that the charger is properly plugged in.
         Did this resolve your issue?
         
         [✅ Yes, fixed]  [❌ No]
```

**Step 9 — User clicks No**  
The message goes back to the orchestrator with a flag: "step didn't resolve". The orchestrator sees we're mid-troubleshooting, so it skips all the AI stuff — no embedding, no Claude. It just advances the step counter and returns step 2.

```
9:48 AM  Bot: Step 2 of 5: Try a different power outlet.
             Did this resolve your issue?
```

**Step 10 — User clicks Yes**  
The orchestrator flips the session to "Resolved", logs the resolution to the audit log, and asks for a rating.

```
9:49 AM  Bot: Great, glad that resolved it!
             How would you rate this support interaction?
             ⭐ ⭐ ⭐ ⭐ ⭐
```

User clicks 5 stars. Done. The entire interaction took under 2 minutes, no humans involved.

### What if the troubleshooting didn't work?

If the user clicks No on every step, the orchestrator packages everything:
- The original question
- Which article was matched
- All five steps that were tried
- Where things failed

This package becomes an **escalation** with a 4-hour SLA clock. A support agent sees it in their queue and opens it — they see the full context without having to ask the user to repeat themselves.

---

## 6. How Articles Get Published

The workflow is deliberately a funnel — nothing becomes searchable without review.

**Stage 1 — Drafting**  
An IT Content Owner opens the Admin Console, writes a new article, gives it a title, category, body, optional numbered steps. They save it as a draft.

**Stage 2 — Submitting for review**  
When they're happy with it, they click "Submit for Review". The article's state changes to "Pending Review". It's now visible in the Ops Lead's approval queue.

**Stage 3 — Review**  
The Ops Lead opens the queue, reads the article, and either approves or rejects with a comment. **They cannot approve their own articles** — this is enforced by the system.

**Stage 4 — Publishing (if approved)**  
When approved, the system:
- Marks the article as Published
- Splits it into chunks
- Creates a fingerprint for each chunk
- Stores everything in the searchable knowledge base
- Writes an audit log entry

The article is now live — the next user query can surface it.

**Stage 5 — Review cycles**  
Every article has a review-due date (default 90 days). When that date passes, the article's status flips to "Overdue" and it's hidden from search until someone re-reviews it. This keeps the knowledge base fresh — a VPN guide from 2 years ago isn't trusted just because nobody touched it.

---

## 7. How Documents Get Ingested

Different from articles: documents are unstructured content the company already has.

**Stage 1 — Upload**  
A Content Owner drags a PDF (or Word doc, Excel sheet, PowerPoint) into the Admin Console. It gets uploaded.

**Stage 2 — Extract text**  
The system detects the file type and uses the right tool to pull out all the text. For PDFs, it reads every page. For Word, every paragraph. For Excel, every cell. For PowerPoint, every slide.

**Stage 3 — Chunk it**  
A 50-page PDF is too big to be one searchable unit. The system splits it into overlapping windows of about 500 words each. The overlap ensures we don't cut an important sentence in half.

**Stage 4 — Fingerprint every chunk**  
Each chunk gets its own meaning fingerprint via Voyage AI. A 50-page doc might become 60–80 chunks.

**Stage 5 — Save as pending**  
All the chunks are saved, but marked "Pending Review". They aren't yet searchable.

**Stage 6 — Ops Lead reviews**  
The Ops Lead opens the document review screen. They can scan the chunks, approve the document overall, or reject it. Once approved, the chunks go live — they become searchable in the same knowledge base as the articles.

---

## 8. How Tools Work

A "tool" is an automation the bot can trigger — granting VPN access, resetting a password, ordering a laptop replacement.

### How a tool gets created
Platform Engineers open the Tool Builder — a visual form. They fill in:
- **Name and description** — the description is important, because Claude reads it to decide when to use the tool
- **API endpoint** — the actual URL to call
- **Authentication type** — API key, bearer token, OAuth
- **Parameters** — what information the tool needs
- **Eligibility rules** — who can use this (e.g. "not an intern")
- **Approval level** — auto-approve, manager approval, or dual approval
- **Success/failure messages** — what to tell the user

Tools also go through DRAFT → PENDING_REVIEW → PUBLISHED. Platform Engineers can't approve their own tools.

### How the bot uses a tool
When a user says something like "I need VPN access for this week", the orchestrator sends the question to Claude along with the list of available tools. Claude reads the tool descriptions and decides: "I should call the VPN provisioning tool."

Claude returns a "tool call" with the user's details. The orchestrator:

1. **Looks up the tool** in the registry
2. **Checks eligibility** — is this user a full-time employee? Yes. Proceed.
3. **Checks approval** — VPN requires manager approval. 
   - Creates an access request
   - Notifies the manager
   - Tells Claude: "Approval required, request ID #abc123"
4. **Claude tells the user**: "I've submitted your VPN access request to your manager. Request ID abc123. You'll be notified once approved."

Separately, the manager approves the request. That triggers the actual tool execution — the VPN system is called with the user's details, and VPN access is granted. The user gets a notification.

### What if the tool doesn't exist yet?
Claude returns "I can't automate that." The request is logged to the Gap notebook with a tag about what tool was missing. Platform Engineers review the gap log every week and build the tools that would have helped.

---

## 9. How the Roles Actually Work

Every screen and every action is gated by role. Here's what each role can do, and what protects those boundaries.

| Role | What They Can See | What They Can Do |
|------|-------------------|------------------|
| Employee | Chat · Public FAQ library | Ask questions, request access |
| Content Owner | + Admin Console · Gap Log | Create/edit articles, upload documents |
| Ops Lead | + Approval Queue | Approve articles and tools (but not their own) |
| Support Agent | + Escalation Queue | Take and resolve escalations |
| Ops Manager | + Analytics · Audit Log | View all dashboards, approve access requests |
| Platform Engineer | + Tool Builder | Build new tools, configure integrations |

### How the boundaries are protected
Three layers of defense:

1. **The UI hides what you can't use.** A Content Owner never sees the Tool Builder menu item.
2. **The API rejects the request anyway.** Even if someone figures out the URL, the receptionist (Layer 2) checks the role before passing the request on.
3. **The action checks specifics.** Even an Ops Lead approving an article gets blocked if they happen to be the author.

---

## 10. How We Keep a Record

Every meaningful action writes a line to the audit log. At minimum, each line records:
- **When** it happened (exact timestamp)
- **Who** did it (which user)
- **What** kind of event it was (query received, article approved, tool called, etc.)
- **Why** or **outcome** (resolved / escalated / approved / rejected)

The audit log has around 20 event types:
- `QUERY_RECEIVED`, `INTENT_MATCHED`, `ARTICLE_RETURNED`
- `STEP_PRESENTED`, `STEP_CONFIRMED`
- `ESCALATION_TRIGGERED`, `ESCALATION_RESOLVED`
- `CONTENT_SUBMITTED`, `CONTENT_APPROVED`, `CONTENT_REJECTED`
- `ARTICLE_PUBLISHED`, `ARTICLE_RETIRED`
- `TOOL_CALLED`, `TOOL_PUBLISHED`
- `ACCESS_REQUESTED`, `ACCESS_GRANTED`, `ACCESS_REVOKED`
- `USER_LOGIN`, `RATING_SUBMITTED`, `ANALYTICS_GENERATED`

### What makes this useful
- **Compliance exports** — Ops Managers can filter by date range or event type and download a CSV. For auditors.
- **Investigations** — If something goes wrong ("who approved this article?"), there's a definitive record.
- **Trust** — Records can't be edited or deleted. Even the database admin can't.

---

## 11. How We Handle Things Going Wrong

Real systems fail. Here's what we've planned for.

### Voyage AI is rate-limited
The embedding service waits 22 seconds, then 44, then 88, then 120, and tries again. If after 4 tries it still fails, the user gets a friendly message saying "something's slow, try again in a moment."

### Claude returns garbage
Sometimes AI responses aren't valid JSON. We try to clean it up (strip code fences, etc.). If that fails, we fall back to treating the whole response as the answer.

### A tool's external API is down
The tool runner catches the failure, increments the tool's failure counter (so we can spot problem tools), and returns the tool's configured "failure message" to the user.

### A user's session expired
The browser gets a 401 response. The frontend automatically redirects to the login screen. When they log back in, they can continue.

### A tool tries to give an intern admin access
Eligibility check catches it before the tool is ever called. The user sees "You're not eligible for this resource."

### An escalation sits unaddressed
The SLA monitor wakes up every 5 minutes, finds any escalations past their deadline, and flips them to "SLA Breached". The Ops Manager is alerted.

### Someone tries to delete audit history
The database user the app connects with doesn't have DELETE permission on the audit table. Even a rogue admin would need to change database permissions — which itself is audited at the database level.

---

## 12. What Happens at Startup

When the system boots up (locally or in production):

1. **PostgreSQL starts** — our database with the pgvector extension enabled
2. **Migrations run** — on first boot, all 11 tables get created
3. **Demo data loads** (in dev only) — 6 demo users, 16 FAQ articles
4. **Each article is embedded** — chunks are created and fingerprinted via Voyage AI
5. **The backend starts** — FastAPI listens on port 8000
6. **The SLA monitor starts** — a background task that wakes every 5 minutes
7. **The frontend starts** — serves the React app on port 5173
8. **First user logs in** — they get a JWT token valid for 8 hours

At this point the system is fully operational.

---

## 13. How We'd Add New Things

### Adding a new FAQ category
Just add articles with the new category name. No code changes. The category field is free text.

### Adding a new employee role
This is a bigger change — it needs a new enum value, a new role-check helper, and deciding which existing screens the new role can see. A few hours of work.

### Adding a new automation (e.g. reset MFA)
No code changes. Platform Engineer opens the Tool Builder, fills in the form, submits for review. Ops Lead approves. Tool is live. The agent picks it up automatically.

### Supporting a new document type (e.g. Google Docs)
Add a parser for the new format. Everything else — chunking, fingerprinting, review, publishing — works automatically.

### Adding Microsoft Teams as an interface
Add a new endpoint that receives Teams messages, maps the Teams user to an internal user, calls the same orchestrator the web app uses, and formats the response as a Teams card. The agent itself doesn't change.

---

## 14. The Vocabulary

A few terms you'll see everywhere. None of them are scary once you know what they mean.

| Term | What It Means |
|------|---------------|
| **RAG** | The whole technique — look up relevant content, pass it to the AI as context, get an answer grounded in real content |
| **Embedding / Fingerprint** | A list of 1024 numbers representing the meaning of a piece of text |
| **Chunk** | A 500-word slice of an article or document with its own fingerprint |
| **Session** | One conversation thread between a user and the agent |
| **Escalation** | A ticket created when the bot can't resolve something and a human is needed |
| **Gap Log** | Record of questions with no matching content — feeds content planning |
| **Tool Registry** | The list of automations the agent can trigger |
| **SLA** | Response time commitment — 4 hours for escalations |
| **Confidence score** | How similar a question is to the best-matching content (0 to 1) |
| **Audit log** | Immutable record of every important action — used for compliance |
| **Agentic loop** | The bot calls a tool, reads the result, possibly calls another tool, until it's done |

---

## 15. Summary

If you take one thing from this document, make it this: the system is designed around five simple promises.

1. **We never make things up.** The bot answers from approved content only.
2. **Nothing goes live without review.** Articles and tools require Ops Lead approval.
3. **We remember everything.** Every action is logged, immutably.
4. **We escalate when we can't help.** Unmatched queries become tickets with full context.
5. **We stay within bounds.** Roles, eligibility rules, and approval gates prevent out-of-policy actions.

Everything else — the fingerprints, the chunks, the agentic loops, the state machines — is machinery built to keep those five promises.
