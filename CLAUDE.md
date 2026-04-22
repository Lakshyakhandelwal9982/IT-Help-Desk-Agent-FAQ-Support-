# IT Help Desk FAQ Support Agent — Project Context

## Project Overview
An AI-powered IT Help Desk chatbot for a hackathon/office environment.
BRD: `BRD_IT_HelpDesk_Agent_V1.pdf` | Agent Code: `AG-IT-0426-001`
Requested by: Swaroop (IT Dept) | Prepared by: Yogesh Y | Reviewed by: Rajib Basu

The agent handles IT queries instantly via chat, walks users through troubleshooting,
automates IT provisioning via tools, and escalates to human agents when needed.
Primary use case: high-demand events like hackathons where IT query volume spikes.

---

## Tech Stack

| Layer              | Technology                              |
|--------------------|-----------------------------------------|
| Backend / Agent    | Python + FastAPI                        |
| AI / LLM           | Claude API (claude-sonnet-4-6)          |
| Knowledge Base     | RAG — pgvector (PostgreSQL extension)   |
| Embeddings         | Anthropic embeddings / text-embedding   |
| Database           | SQLite (dev) → PostgreSQL (prod)        |
| Frontend           | React + Tailwind CSS                    |
| Auth / RBAC        | JWT tokens                              |
| Document Ingestion | PyPDF2, python-docx, pandas, pdfplumber |

---

## System Design Patterns

| Pattern                  | Where Used                                                        |
|--------------------------|-------------------------------------------------------------------|
| RAG                      | Core query answering — retrieve top 3-5 FAQ chunks → pass to LLM |
| Chain of Responsibility  | Query → Intent Match → Troubleshoot → Escalate                    |
| State Machine            | Session states: idle → active → troubleshooting → resolved/escalated |
| Approval Workflow        | Draft → Pending Review → Published/Rejected (articles & tools)    |
| Append-Only Event Log    | Immutable audit trail — every action is an event                  |
| RBAC                     | Role-based access control on every API endpoint                   |
| Repository Pattern       | DB access abstracted (ArticleRepo, SessionRepo, ToolRepo)         |
| Observer / Event Bus     | On escalation → notify agent; on approval → publish; on SLA breach → alert |
| Agentic Tool Use         | Agent orchestrates tools dynamically from Tool Registry           |

---

## Knowledge Base Architecture

### Two Sources — Same Vector Store
1. **Structured FAQs** — written via Admin Console by IT Content Owners
2. **Legacy Documents** — PDFs, Word docs, Excel, Confluence, SharePoint, Notion, etc.

### RAG Pipeline
```
Query → Embed → pgvector similarity search → Top 3-5 chunks → Claude → Answer
```

### Document Ingestion Pipeline
```
Upload (any format)
  → File type detection → Parser (PyPDF2 / python-docx / pandas / API)
  → Raw text extracted
  → Chunked (500 tokens, 50 token overlap)
  → Metadata tagged (source_file, page, chunk_id, ingested_at, status=pending_review)
  → Embedded → stored in pgvector
  → IT Content Owner reviews chunks
  → Approved → status=published → searchable
```

### Supported Legacy Sources
- PDF, Word, PPT, Excel/CSV — file upload
- Confluence, SharePoint, Notion, Google Drive — API sync (scheduled)
- Intranet/webpage — URL scraper on-demand
- Email threads — forward to ingestion email

### Conflict Resolution
- Priority: Structured FAQ > Recently reviewed legacy docs > Older legacy docs
- On conflict: Claude flags both sources to user, alerts IT Content Owner

### Scaling
- RAG keeps per-query cost fixed regardless of KB size
- KB can grow to 10,000+ articles — same token cost per query

---

## Agentic Tool Use

The agent is an **orchestrator** — tools are its hands.
Tools are loaded dynamically from Tool Registry on every conversation.
Add a new tool → agent uses it immediately. No redeployment needed.

### Current Tools (V1)
- `search_knowledge_base(query)` — RAG search
- `create_escalation(session_id, context)` — route to IT support queue
- `submit_access_request(user_id, resource, reason)` — manual provisioning flow

### Tool Roadmap
- V2: `provision_vpn_access`, `provision_drive_access`, `send_notification`
- V3: `provision_software_license`, `reset_user_password`, `check_asset_inventory`
- V4: `raise_hardware_replacement`, `check_ticket_status`, `revoke_access` (auto-scheduled)
- V5+: `onboard_new_employee`, `setup_dev_environment`, `configure_mfa`

### Fallback When No Tool Exists
- Unmatched tool request → logged in Gap Log → IT Engineer notified
- Agent informs user, raises manual request to right IT person
- Gap Log shows IT Engineers what to build next in Tool Builder

---

## Tool Builder Dashboard (No-Code)
IT Engineers create tools visually — zero code required.

### Tool Definition Fields
- Tool name + description (Claude reads description to decide when to use it)
- API endpoint + auth (API key / OAuth)
- Input parameters (name, type, required, description)
- Eligibility rules (e.g. user.role is not intern)
- Approval required (yes/no) + approval from (manager / IT Ops Lead)
- SLA hours, on-success message, on-failure message
- Fallback action if tool fails

### Tool Lifecycle
Draft → Test (sandbox) → Submit for Review → IT Ops Lead approves → Published → Live

### Tool Registry (List View)
Shows: tool name, category, status, call count, failure rate
Unmatched requests section → feeds IT Engineers with what to build next

---

## Access Request Workflow (with Certified Rules)

### Flow
```
User requests access
  → Agent checks eligibility rules
  → Creates AccessRequest record
  → Notifies approver (manager / IT Ops Lead)
  → Approver approves/rejects in Admin Console
  → On approve → agent calls provisioning tool → access granted
  → User notified + audit logged
  → Auto-revoke scheduled if temporary
```

### Certified Rules Per Tool
1. **Eligibility Check** — can this user request this resource?
2. **Approval Gate** —
   - Low risk (public drive read) → auto-approve
   - Medium risk (VPN, software license) → manager approval
   - High risk (admin access, root) → IT Ops Lead + Manager both approve
3. **Audit Log** — every tool call logged: who, what, when, outcome
4. Access requests expire in 30 days if not actioned
5. SLA: approver must respond within 4 business hours → SLA breach → alert manager's lead
6. Temporary access auto-revoked after event end date

---

## Multi-Step Troubleshooting Flow

Session holds state: `{ article_id, current_step, steps_done[] }`

```
Agent presents Step N
  → User: Resolved? Yes → close session → satisfaction rating → log
  → User: No → present Step N+1
  → All steps exhausted → escalate with full context package
```

Escalation package: user_id, query_text, article_id, steps_tried[], failure_point, priority

---

## Database Tables

```
users               → id, role, name, employment_type, manager_id
faq_articles        → id, title, category, content, steps[], status, version, author_id, review_date, context_tags[]
article_chunks      → id, article_id, chunk_text, embedding (vector), source_file, chunk_index
sessions            → id, user_id, status, created_at, closed_at
interaction_logs    → id, session_id, query_text, intent, article_id, response, escalated, rating, timestamp
escalations         → id, session_id, query_text, articles_tried[], steps_tried[], assigned_agent_id, status, resolution_ts
audit_logs          → id, session_id, user_id, event_type, article_id, outcome, reviewer_id, timestamp  [append-only]
gap_log             → id, session_id, query_text, tool_requested, timestamp
access_requests     → id, user_id, resource, reason, scope, duration, status, approver_id, created_at, expiry_at
tools               → id, name, description, endpoint, auth_type, params[], eligibility_rules[], approval_required, status
```

---

## Roles & RBAC

| Role                  | Access Level           | Key Permissions                                              |
|-----------------------|------------------------|--------------------------------------------------------------|
| User                  | Standard + Query       | Chat, browse FAQs, request escalation                        |
| IT Content Owner      | Elevated + Create      | CRUD articles, submit for review, view gap log               |
| IT Operations Lead    | Elevated + Approval    | Approve/reject articles & tools, full analytics + audit logs |
| IT Support Agent      | Standard + Action      | View + resolve escalations, record outcomes                  |
| IT Operations Manager | Elevated + Read        | All analytics, audit logs, SLA alerts, approve config        |
| IT Platform Engineer  | Full Configuration     | Tool Builder, channel integrations, thresholds, schemas      |

---

## UI Components (7)

| ID   | Component                | Users                              |
|------|--------------------------|------------------------------------|
| UI01 | Chat Interface           | End users                          |
| UI02 | IT Support Portal        | End users (browse FAQs)            |
| UI03 | IT Admin Console         | IT Content Owner, IT Ops Lead      |
| UI04 | Content Approval Queue   | IT Operations Lead                 |
| UI05 | Escalation Mgmt Queue    | IT Support Agent, IT Ops Manager   |
| UI06 | Analytics Dashboard      | IT Ops Manager, IT Ops Lead        |
| UI07 | Audit Log Viewer         | IT Ops Manager, Compliance         |
| UI08 | Tool Builder Dashboard   | IT Platform Engineer               |
| UI09 | Tool Registry            | IT Platform Engineer, IT Ops Lead  |

---

## Business Rules Summary

| BR     | Rule                                                                 |
|--------|----------------------------------------------------------------------|
| BR-001 | Query intake → embed → RAG → highest confidence article returned     |
| BR-002 | Troubleshooting: one step at a time, confirm before next step        |
| BR-003 | Escalation triggered on low confidence or user-confirmed failure     |
| BR-004 | No article published without recorded IT reviewer approval           |
| BR-005 | All interactions logged; unmatched queries go to gap log             |
| BR-006 | Audit logs append-only, immutable, exportable                        |

---

## Non-Functional Requirements

| NFR   | Target                                                               |
|-------|----------------------------------------------------------------------|
| NFR01 | Query response < 3s, step transition < 2s, report generation < 30min |
| NFR02 | Configurable concurrent sessions (TBD by event volume)               |
| NFR03 | TLS 1.2+, RBAC, immutable audit logs, 3-year retention               |
| NFR04 | 99.9% uptime during supported hours, no maintenance during events    |
| NFR05 | All config changes via admin console — zero code deployment          |
| NFR06 | Data privacy compliant, configurable retention period                |

---

## Sample FAQs (Initial Knowledge Base — 16 articles)
Location, asset collection, Equipment Issuance Form, system configs, Wi-Fi setup,
support hours, asset return, USB policy, laptop replacement, app crash recovery,
system freeze, restricted tools, laptop not turning on, Wi-Fi troubleshooting,
pre-installed apps, onboarding guide.

---

## Key Guardrails
1. No FAQ article published without recorded IT reviewer approval
2. Low-confidence queries must escalate — never auto-answer with bad match
3. Overdue articles hidden until re-approved
4. Every interaction logged — no query processed without log entry
5. User query data stays within approved internal systems only
6. Audit logs append-only — no record altered or deleted after creation
7. No tool published without IT Ops Lead approval
8. No access granted without approval recorded in system
