# Test Scenarios — Comprehensive Chat Demo
**~35 articles + 8 registered resources covering every IT scenario**

---

## What's Seeded

### Knowledge Base Articles (~35)
Organized into 8 categories so the agent can answer questions across the full IT support range:

| Category | Articles | Example Questions |
|----------|----------|-------------------|
| **Network & Connectivity** | 6 | Wi-Fi setup, VPN, slow internet, DNS issues |
| **Authentication** | 5 | Password reset, MFA setup, account lockout, SSO |
| **Hardware** | 6 | Laptop won't boot, display issues, keyboard, printer, monitor |
| **Software** | 5 | App crashes, license issues, updates, installation |
| **Email & Collaboration** | 3 | Outlook, Teams audio/video, stuck Outbox |
| **Access Requests** | 4 | Drives, repos, production DB, removal |
| **Security** | 3 | Phishing, lost device, account compromise |
| **Performance** | 2 | Slow laptop, disk space |

### Resource Registry (8 published)
Ready for access request flows — all linked to appropriate owners:

| Resource | Owner | Approvals Needed |
|----------|-------|------------------|
| Corporate VPN | Platform Engineer | Owner + Manager |
| Payments Service (repo) | Platform Engineer | Owner + Manager |
| Backend Monorepo (repo) | Platform Engineer | Owner + Manager |
| Tableau License | Platform Engineer | Owner + Manager |
| JetBrains IDE Pack | Platform Engineer | Owner + Manager |
| Finance Q1 Drive | Rajib (Ops Manager) | Owner + Manager |
| Production User DB | Support Agent | Owner + Manager + Ops Lead |
| AWS Production Account | Support Agent | Owner + Manager + Ops Lead |

Demo User's manager is linked to **Rajib Basu** for manager-approval routing.

---

## Test Scenarios — Pick Any

Log in at [localhost:5173](http://localhost:5173) as `user@example.com` / `user123` and paste one of these into the chat.

### 🌐 Scenario 1 — Simple FAQ (no tool, just answer)

**Type:** *"How do I connect to the office Wi-Fi?"*

**Expect:** Step-by-step answer with 5 connection steps. Instant, confidence HIGH.

---

### 🔧 Scenario 2 — Troubleshooting (multi-step state machine)

**Type:** *"My laptop won't turn on"*

**Expect:** Step 1 of 5 with Yes/No buttons. Click **No** repeatedly to walk all steps, then the bot escalates with full context.

Or try:
- *"My screen is flickering"*
- *"Keyboard keys not responding"*
- *"External monitor not detected"*
- *"Printer is not printing"*

---

### 🔑 Scenario 3 — Password / MFA Help (no tool)

**Type:** *"I need to reset my password"*

**Expect:** 5-step walkthrough of the self-service portal.

Or:
- *"MFA code isn't working"*
- *"I got a new phone, how do I set up MFA?"*
- *"I'm locked out of my account"*

---

### 🔐 Scenario 4 — VPN Access Request (tool use + 2 approvers)

**Type:** *"I need VPN access to work from home this week"*

**Expect:**
- Bot calls `request_resource_access` tool
- Response: *"Your access request has been submitted (Request ID: ...). The approvers have been notified."*
- **2 approvals created**: Platform Engineer (owner) + Rajib Basu (Demo User's manager)

**Follow-up — approve as manager:**

Log out → log in as `manager@example.com` / `manager123`. Check approvals via API:
```bash
MGR_TOKEN=$(curl -s -X POST http://localhost:8000/api/auth/token -H "Content-Type: application/x-www-form-urlencoded" -d "username=manager@example.com&password=manager123" | python3 -c "import json,sys; print(json.load(sys.stdin)['access_token'])")

curl -s http://localhost:8000/api/access-requests/pending-for-me -H "Authorization: Bearer $MGR_TOKEN" | python3 -m json.tool
```

Copy `approval_id`, then approve:
```bash
curl -X POST http://localhost:8000/api/access-requests/approvals/APPROVAL_ID/decide \
  -H "Authorization: Bearer $MGR_TOKEN" -H "Content-Type: application/json" \
  -d '{"approve": true, "comment": "Approved for remote work"}'
```

Do the same as `engineer@example.com` / `engineer123` (the owner).

**After both approve:** Request status flips to `approved`. Verify:
```bash
USER_TOKEN=...
curl -s http://localhost:8000/api/access-requests/my -H "Authorization: Bearer $USER_TOKEN" | python3 -m json.tool
```

---

### 🗂️ Scenario 5 — Shared Drive Access (owner is the manager)

**Type:** *"I need access to the Finance Q1 drive for forecast reviews"*

**Expect:**
- Bot matches to `drive:finance-q1`
- Approval goes to Rajib (who's BOTH the owner AND Demo User's manager)
- The system is smart enough to create only ONE approval row (manager + owner are the same person)

---

### 🛡️ Scenario 6 — High-Risk: Production DB Access (3 approvers)

**Type:** *"I need read access to the production user database for debugging a bug"*

**Expect:**
- Bot matches to `db:prod-users`
- **3 approvals created**: Support Agent (owner), Rajib (manager), any Ops Lead
- Status stays `pending_approval` until all 3 say yes
- Any single rejection → entire request rejected

---

### 📦 Scenario 7 — Software License (simple flow)

**Type:** *"Can I get a Tableau license for analytics work?"*

**Expect:** Bot matches to `software:tableau`, routes to Engineer (owner) + Rajib (manager).

Or:
- *"I need a JetBrains IDE license"*
- *"I need access to the backend monorepo"*

---

### 📧 Scenario 8 — Email / Collaboration Troubleshooting

**Type:** *"Outlook isn't syncing my email"*

**Expect:** 5-step troubleshooting walkthrough.

Or:
- *"Teams audio isn't working"*
- *"I can't send emails — they're stuck in Outbox"*

---

### 🚨 Scenario 9 — Security Incident

**Type:** *"I just got a phishing email, what should I do?"*

**Expect:** 5 steps to report and protect yourself.

Or:
- *"I lost my laptop on the way home"*
- *"I see logins from a country I've never been to"*

---

### 🐌 Scenario 10 — Performance Issue

**Type:** *"My laptop has been very slow all week"*

**Expect:** 5-step diagnostic walkthrough (task manager → disk space → restart).

---

### ❓ Scenario 11 — Unanswered Question (falls through to escalation)

**Type:** *"Can I buy a new gaming mouse on company expense?"*

**Expect:** Bot admits it doesn't know and creates an escalation ticket with 4-hour SLA. Question is logged to the Gap Log for content planning.

---

## How To Watch It Work

### Audit Log (sees everything)
Log in as `manager@example.com` / `manager123` → **Audit Log** in sidebar.

Filter by event type to see:
- `QUERY_RECEIVED` — every message sent
- `INTENT_MATCHED` — which article was matched
- `STEP_PRESENTED` — troubleshooting steps presented
- `ACCESS_REQUESTED` — access request created
- `ACCESS_GRANTED` — approval completed
- `ESCALATION_TRIGGERED` — when the bot gave up

### Analytics Dashboard
Log in as Ops Manager → **Analytics** to see:
- Total query volume
- Resolution rate (by bot vs escalated)
- Top matched categories
- Gap log — questions with no match

### Escalations Queue
Log in as `support@example.com` / `support123` → **Escalations** to see any escalated tickets with full context.

---

## The "Wow Moment" Demo Path (5 minutes)

For a quick demo that shows EVERY major feature:

1. **Employee asks a simple question** → instant answer  
   > "How do I connect to the office Wi-Fi?"

2. **Employee reports a problem** → multi-step troubleshooting  
   > "My laptop won't turn on"  
   (Click No → No → No until escalation)

3. **Employee requests access** → agentic tool use + approval routing  
   > "I need VPN access to work from home this week"

4. **Switch to owner, approve** (via API) → watch request progress

5. **Switch to manager, approve** → request flips to `approved`

6. **Open Audit Log** → see the entire journey logged immutably

Total time: ~5 min. Touches RAG, state machine, agentic tool use, multi-approval routing, audit trail, role-based UIs.
