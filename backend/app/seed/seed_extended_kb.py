"""
Extended knowledge base seed — ~35 articles + 8 resources covering every major IT scenario.

Idempotent: skips entries that already exist (by title for articles, resource_key for resources).
Safe to re-run.

Run: cd backend && .venv/bin/python3 -m app.seed.seed_extended_kb
"""
import asyncio
from datetime import datetime, timedelta

from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, insert

from app.database import AsyncSessionLocal
from app.models.user import User, UserRole
from app.models.article import FAQArticle, ArticleStatus
from app.models.resource_approver import (
    ResourceApprover, ResourceType, ResourceStatus, ApprovalMode,
    ResourceRiskLevel, ResourceScope, resource_owners_table,
)
from app.services.knowledge_base import index_article
from app.services.resource_registry import index_resource


EXTENDED_ARTICLES: list[dict] = [
    # ─── Network & Connectivity ───────────────────────────────────────────────
    {
        "title": "How do I connect to the office Wi-Fi?",
        "category": "Network",
        "content": "To connect to the office Wi-Fi network from your laptop or phone, follow these steps. The office SSID is 'Corp-Internal' for employees and 'Corp-Guest' for visitors.",
        "steps": [
            "Open Wi-Fi settings on your device.",
            "Select the 'Corp-Internal' network.",
            "Enter your corporate email address as the username.",
            "Enter your corporate password.",
            "Accept the certificate prompt if shown.",
        ],
        "is_troubleshooting": False,
        "context_tags": ["office", "network"],
    },
    {
        "title": "Wi-Fi is not working on my laptop",
        "category": "Troubleshooting",
        "content": "If Wi-Fi stops working, walk through these steps in order. Most issues resolve by step 3.",
        "steps": [
            "Toggle Wi-Fi off and on from the system tray.",
            "Forget the network, then reconnect with your credentials.",
            "Restart your laptop.",
            "Confirm with a colleague that office Wi-Fi is up — if only you are affected, continue.",
            "If still failing, visit the IT Helpdesk or raise a ticket.",
        ],
        "is_troubleshooting": True,
        "context_tags": ["network", "wifi"],
    },
    {
        "title": "I need VPN access for remote work",
        "category": "Access",
        "content": "Corporate VPN access is available to full-time employees and approved contractors. Raise the request through me and your manager will be notified for approval. Once approved, IT provisions the VPN profile on your device and emails setup instructions.",
        "steps": None,
        "is_troubleshooting": False,
        "context_tags": ["access", "vpn", "remote"],
    },
    {
        "title": "VPN keeps disconnecting",
        "category": "Troubleshooting",
        "content": "Repeated VPN drops usually point to network instability, client version, or MFA token expiry.",
        "steps": [
            "Confirm your internet connection is stable (open any website).",
            "Update the VPN client to the latest version from the Software Portal.",
            "Sign out of the VPN client and sign in again to refresh the MFA token.",
            "Switch network — if on Wi-Fi, try mobile hotspot, or vice versa, to isolate the issue.",
            "If drops persist, escalate to IT Support with the VPN client logs attached.",
        ],
        "is_troubleshooting": True,
        "context_tags": ["network", "vpn", "remote"],
    },
    {
        "title": "Cannot access internal websites",
        "category": "Troubleshooting",
        "content": "Internal sites like confluence.corp, jira.corp, or the intranet require either office network or active VPN.",
        "steps": [
            "Check if you're connected to office Wi-Fi or the VPN. Internal sites are not reachable over public internet.",
            "Try opening a different internal site — if all fail, it's a VPN/network issue.",
            "Restart your VPN client.",
            "Flush DNS: run 'ipconfig /flushdns' on Windows or 'sudo dscacheutil -flushcache' on macOS.",
            "If only one site fails, the site itself may be down — ask a teammate or check status.corp.",
        ],
        "is_troubleshooting": True,
        "context_tags": ["network", "intranet"],
    },
    {
        "title": "Internet is slow on my laptop",
        "category": "Troubleshooting",
        "content": "Slow internet can be network congestion, background downloads, or a failing device driver.",
        "steps": [
            "Run a speed test at fast.com and note the result.",
            "Check Task Manager / Activity Monitor for processes using high network — pause Dropbox/OneDrive sync if needed.",
            "Restart your Wi-Fi by toggling off and on.",
            "Try a wired Ethernet connection to rule out Wi-Fi issues.",
            "If speeds are consistently below 10 Mbps in office, raise a ticket with the speed test screenshot.",
        ],
        "is_troubleshooting": True,
        "context_tags": ["network", "performance"],
    },

    # ─── Authentication & Account ─────────────────────────────────────────────
    {
        "title": "How do I reset my password?",
        "category": "Authentication",
        "content": "You can reset your corporate password yourself through the self-service portal. You'll need access to your registered MFA device.",
        "steps": [
            "Go to https://passwordreset.corp",
            "Enter your corporate email address.",
            "Complete MFA verification (phone or authenticator app).",
            "Choose a new password meeting policy: 12+ chars, mixed case, number, symbol.",
            "Sign out of all devices and sign back in with the new password.",
        ],
        "is_troubleshooting": False,
        "context_tags": ["authentication", "password"],
    },
    {
        "title": "I'm locked out of my account",
        "category": "Troubleshooting",
        "content": "Account lockouts happen after 5 failed password attempts. Auto-unlock after 30 minutes; for immediate unlock, follow these steps.",
        "steps": [
            "Wait 30 minutes and try again — most lockouts self-clear.",
            "If urgent, call the IT Helpdesk and verify your identity.",
            "The support agent will manually unlock your account.",
            "Once unlocked, reset your password using the self-service portal if you're unsure of it.",
            "Review recent login activity in your Security dashboard for any suspicious attempts.",
        ],
        "is_troubleshooting": True,
        "context_tags": ["authentication", "account"],
    },
    {
        "title": "MFA code is not working",
        "category": "Troubleshooting",
        "content": "MFA rejection is usually clock drift between your phone and the MFA server, or an outdated enrollment.",
        "steps": [
            "Ensure your phone's time is set to automatic/network time (Settings → Date & Time).",
            "In the authenticator app, pull down to refresh the code — then enter the newest code immediately.",
            "If you switched phones recently, re-enroll the new device at mfa.corp/enroll.",
            "If the app shows no codes, check you're looking at the right account.",
            "If none of the above work, contact IT Helpdesk for a temporary bypass code.",
        ],
        "is_troubleshooting": True,
        "context_tags": ["authentication", "mfa"],
    },
    {
        "title": "How do I set up MFA on a new phone?",
        "category": "Authentication",
        "content": "When you get a new phone, you need to re-enroll MFA because the authenticator secret is tied to the previous device.",
        "steps": [
            "Install Microsoft Authenticator or Google Authenticator on the new phone.",
            "Go to https://mfa.corp/enroll on a laptop or desktop.",
            "Sign in and verify identity via SMS or recovery code.",
            "Scan the QR code shown on screen with your authenticator app.",
            "Confirm the 6-digit code to finish enrollment and remove the old device.",
        ],
        "is_troubleshooting": False,
        "context_tags": ["authentication", "mfa"],
    },
    {
        "title": "SSO login keeps failing",
        "category": "Troubleshooting",
        "content": "SSO (single sign-on) failures usually trace to stale browser sessions, expired tokens, or incorrect URL.",
        "steps": [
            "Sign out of all browser sessions and clear cookies for *.corp domain.",
            "Use an incognito/private window to test a clean session.",
            "Confirm you're going to the correct SSO URL (sso.corp, not a phishing lookalike).",
            "Try a different browser.",
            "If still failing, raise a ticket with the exact error message and a screenshot.",
        ],
        "is_troubleshooting": True,
        "context_tags": ["authentication", "sso"],
    },

    # ─── Hardware ─────────────────────────────────────────────────────────────
    {
        "title": "My laptop won't turn on",
        "category": "Troubleshooting",
        "content": "Follow the power troubleshooting flow in order. Most cases are power or battery related.",
        "steps": [
            "Check that the charger is firmly plugged into both the laptop and wall outlet.",
            "Try a different power outlet to rule out a dead socket.",
            "Check the charging indicator light — no light means no power reaching the device.",
            "Press and hold the power button for 15 seconds to force a hard reset, then release and try turning on.",
            "If it still doesn't turn on, visit the IT Helpdesk Booth for hardware check or replacement.",
        ],
        "is_troubleshooting": True,
        "context_tags": ["hardware", "laptop"],
    },
    {
        "title": "Screen is flickering or blank",
        "category": "Troubleshooting",
        "content": "Flickering or blank screen is usually a display driver issue or external display conflict.",
        "steps": [
            "Unplug all external monitors and cables.",
            "Press Windows+Ctrl+Shift+B (Windows) or Cmd+Option+P+R (Mac) to reset the display.",
            "Update your display drivers from Device Manager / System Update.",
            "Try reducing the refresh rate to 60Hz in Display Settings.",
            "If screen stays blank even after restart, visit IT Helpdesk for hardware diagnosis.",
        ],
        "is_troubleshooting": True,
        "context_tags": ["hardware", "display"],
    },
    {
        "title": "External monitor is not detected",
        "category": "Troubleshooting",
        "content": "External display connection issues — cable, port, or driver are the usual suspects.",
        "steps": [
            "Disconnect and reconnect the display cable at both ends.",
            "Try a different cable if available — HDMI and DisplayPort cables fail often.",
            "Try a different port on the laptop (USB-C vs HDMI vs dock).",
            "Press Windows+P (Windows) or F7 (Mac) to force display detection.",
            "Restart the laptop with the monitor connected and powered on.",
        ],
        "is_troubleshooting": True,
        "context_tags": ["hardware", "display", "monitor"],
    },
    {
        "title": "Keyboard keys not responding",
        "category": "Troubleshooting",
        "content": "Dead keys are either stuck, a driver issue, or a hardware failure. External keyboards may have battery or connection issues.",
        "steps": [
            "Unplug and reconnect the keyboard (for external keyboards).",
            "Replace batteries if wireless.",
            "Try the keyboard on a different laptop to confirm it's not a software issue.",
            "For built-in keyboards, boot into Safe Mode — if keys work there, it's a driver/software conflict.",
            "If still failing, request a hardware replacement.",
        ],
        "is_troubleshooting": True,
        "context_tags": ["hardware", "keyboard"],
    },
    {
        "title": "Printer is not printing",
        "category": "Troubleshooting",
        "content": "Printer issues usually trace to queue, connection, or toner.",
        "steps": [
            "Open the print queue and clear any stuck jobs.",
            "Restart the Print Spooler service (Windows) or print app (Mac).",
            "Confirm the printer is powered on and shows no error light.",
            "Check paper and toner levels.",
            "If all clear and still failing, unplug the printer for 30 seconds, power back on, and retry.",
        ],
        "is_troubleshooting": True,
        "context_tags": ["hardware", "printer"],
    },
    {
        "title": "How do I request a laptop replacement?",
        "category": "Hardware",
        "content": "Laptop replacements are issued for confirmed hardware failure, age (>3 years), or defined role requirements. IT Support will verify hardware failure before replacement.",
        "steps": [
            "Raise a ticket describing the issue.",
            "Visit the IT Helpdesk with your laptop for hardware diagnosis.",
            "If hardware failure is confirmed, a loaner is issued immediately.",
            "Data migration from old to new laptop is scheduled within 2 business days.",
            "Sign the updated Equipment Issuance Form when collecting the new device.",
        ],
        "is_troubleshooting": False,
        "context_tags": ["hardware", "laptop", "replacement"],
    },

    # ─── Software & Applications ──────────────────────────────────────────────
    {
        "title": "Application keeps crashing",
        "category": "Troubleshooting",
        "content": "Application crashes are most often outdated versions, corrupted preferences, or conflicting processes.",
        "steps": [
            "Restart the application — about 30% of crashes resolve.",
            "Restart your laptop — clears memory leaks and locked files.",
            "Update the application to the latest version.",
            "Delete or rename the app's preferences/cache folder — it'll regenerate clean on next launch.",
            "If still crashing, uninstall and reinstall the app.",
        ],
        "is_troubleshooting": True,
        "context_tags": ["software", "crash"],
    },
    {
        "title": "I need a software license or new application installed",
        "category": "Access",
        "content": "Licensed software like Tableau, Figma, Adobe Creative Cloud, JetBrains, or others can be requested through me. Manager approval is required; some enterprise licenses additionally need Ops Lead approval. Once approved, IT provisions the license and emails installation instructions.",
        "steps": None,
        "is_troubleshooting": False,
        "context_tags": ["access", "software", "license"],
    },
    {
        "title": "How do I install approved software?",
        "category": "Software",
        "content": "All standard software is available through the company Software Portal. No admin rights required — just click install.",
        "steps": [
            "Open the Software Portal from the Start menu (Windows) or Self Service (Mac).",
            "Browse or search for the application you need.",
            "Click Install — the portal handles licensing and deployment.",
            "If the app isn't listed, it requires a license request through this bot.",
            "After install, launch the app and sign in with your corporate SSO.",
        ],
        "is_troubleshooting": False,
        "context_tags": ["software", "install"],
    },
    {
        "title": "Can't install updates",
        "category": "Troubleshooting",
        "content": "Failed updates are usually disk space, corrupted update cache, or network issues during download.",
        "steps": [
            "Check you have at least 10 GB free disk space.",
            "Restart your laptop and retry the update.",
            "Clear the update cache — Windows Update Troubleshooter on Windows, or 'softwareupdate --clear-catalog' on Mac.",
            "Ensure you're on a stable network (Wi-Fi or Ethernet, not VPN).",
            "If a specific update keeps failing, raise a ticket with the error code.",
        ],
        "is_troubleshooting": True,
        "context_tags": ["software", "update"],
    },
    {
        "title": "Software license expired or won't activate",
        "category": "Troubleshooting",
        "content": "Expired or unactivated licenses often resolve by re-signing in; if not, the license may need a refresh from IT.",
        "steps": [
            "Sign out of the application and sign back in with your corporate SSO.",
            "Check the Software Portal to confirm you still have the license assigned.",
            "If the license was for a specific project/event, it may have been auto-revoked per policy.",
            "Raise a request through this bot to renew or extend the license.",
            "For shared/floating licenses, another user may be occupying your seat — wait a few minutes and retry.",
        ],
        "is_troubleshooting": True,
        "context_tags": ["software", "license"],
    },

    # ─── Email & Collaboration ────────────────────────────────────────────────
    {
        "title": "Outlook is not syncing email",
        "category": "Troubleshooting",
        "content": "Outlook sync issues are usually profile corruption, cached credentials, or connectivity.",
        "steps": [
            "Click Send/Receive → Update Folder to force a sync.",
            "Check your internet connection (open any website).",
            "Sign out of Outlook and sign back in.",
            "Repair the Outlook profile: Control Panel → Mail → Show Profiles → Properties → Data Files → Rebuild.",
            "If still failing, try the Outlook Web App (outlook.office.com) to confirm email is reaching the server.",
        ],
        "is_troubleshooting": True,
        "context_tags": ["email", "outlook"],
    },
    {
        "title": "Can't send emails — stuck in Outbox",
        "category": "Troubleshooting",
        "content": "Stuck outbox is usually an attachment too large, authentication issue, or offline mode.",
        "steps": [
            "Check Work Offline toggle in Outlook — make sure it's OFF.",
            "Check attachment size — most attachments above 25 MB are rejected. Use OneDrive link instead.",
            "Open the stuck email and click Send again.",
            "If authentication prompt appears, sign in with your corporate password.",
            "Still stuck? Delete the draft, re-compose, and send.",
        ],
        "is_troubleshooting": True,
        "context_tags": ["email", "outlook"],
    },
    {
        "title": "Teams audio or video is not working",
        "category": "Troubleshooting",
        "content": "Teams AV issues are usually device permissions or the wrong device selected.",
        "steps": [
            "In Teams, click your profile picture → Settings → Devices. Confirm the correct speaker, mic, and camera are selected.",
            "Click 'Make a test call' to verify.",
            "Grant Teams microphone and camera permissions in OS settings (Privacy → Microphone / Camera).",
            "Close other apps that might be using the camera or mic (Zoom, browser tabs).",
            "Restart Teams completely (sign out, quit, relaunch).",
        ],
        "is_troubleshooting": True,
        "context_tags": ["collaboration", "teams"],
    },

    # ─── Access Requests ──────────────────────────────────────────────────────
    {
        "title": "I need access to a shared drive",
        "category": "Access",
        "content": "Shared drives like the Finance drive, HR policies folder, Marketing assets folder, etc. require owner approval. Tell me which drive you need and why, and I'll route the request.",
        "steps": None,
        "is_troubleshooting": False,
        "context_tags": ["access", "drive"],
    },
    {
        "title": "I need access to a code repository",
        "category": "Access",
        "content": "Access to private repos on the corporate GitHub org requires repo owner approval plus your manager's approval. Tell me which repo and the work context.",
        "steps": None,
        "is_troubleshooting": False,
        "context_tags": ["access", "repository", "github"],
    },
    {
        "title": "I need access to production database for debugging",
        "category": "Access",
        "content": "Production database access is HIGH-RISK and requires dual approval from the DB owner, your manager, AND an IT Ops Lead. Access is time-limited (default 7 days) and all queries are logged. Tell me which DB and the specific debugging need.",
        "steps": None,
        "is_troubleshooting": False,
        "context_tags": ["access", "database", "production"],
    },
    {
        "title": "How do I remove access I no longer need?",
        "category": "Access",
        "content": "Removing access you no longer need is good practice and reduces risk surface. Tell me which access to revoke — the system auto-logs the revocation for audit.",
        "steps": [
            "List the resources you want to remove access from.",
            "The request is logged to the audit trail.",
            "IT processes the removal within 1 business day.",
            "You receive confirmation via email when access is revoked.",
            "Review your remaining access quarterly — I can show you a summary on request.",
        ],
        "is_troubleshooting": False,
        "context_tags": ["access", "removal", "offboarding"],
    },

    # ─── Security ─────────────────────────────────────────────────────────────
    {
        "title": "I received a suspicious or phishing email",
        "category": "Security",
        "content": "Do not click any links, download attachments, or reply. Report the email immediately using the steps below.",
        "steps": [
            "Do NOT click links, reply, or download attachments.",
            "In Outlook, click the 'Report Phishing' button in the toolbar — this forwards to security@corp for analysis.",
            "If no button is available, forward the email as an attachment to phishing@corp.",
            "Delete the email from your inbox after reporting.",
            "If you already clicked a link or entered credentials, immediately reset your password and report to IT Security.",
        ],
        "is_troubleshooting": False,
        "context_tags": ["security", "phishing"],
    },
    {
        "title": "My laptop was lost or stolen",
        "category": "Security",
        "content": "Act immediately to minimize risk. IT can remotely wipe the device once reported.",
        "steps": [
            "Report the loss to IT Helpdesk and your manager within 1 hour — call, don't email.",
            "IT will remotely wipe the device and revoke all active sessions.",
            "Reset your corporate password immediately from any other device.",
            "File an incident report at security.corp/report with location and time of loss.",
            "If stolen, also file a police report and send the report number to IT Security.",
        ],
        "is_troubleshooting": False,
        "context_tags": ["security", "lost", "stolen"],
    },
    {
        "title": "I see suspicious activity on my account",
        "category": "Security",
        "content": "Signs of account compromise: unexpected login notifications, emails you didn't send, MFA prompts you didn't trigger, missing files.",
        "steps": [
            "Reset your password immediately at passwordreset.corp.",
            "Sign out of all active sessions — Settings → Security → Sign out everywhere.",
            "Review recent login activity for unfamiliar locations or devices.",
            "Enable or review MFA on your account.",
            "Report the incident to IT Security with timestamps and a description.",
        ],
        "is_troubleshooting": False,
        "context_tags": ["security", "account"],
    },

    # ─── Performance ──────────────────────────────────────────────────────────
    {
        "title": "My computer is very slow",
        "category": "Troubleshooting",
        "content": "Most slowness is background processes, disk space, or startup clutter.",
        "steps": [
            "Open Task Manager (Ctrl+Shift+Esc) or Activity Monitor (Cmd+Option+Esc) and check for high CPU/memory processes.",
            "Close or force-quit any process using >50% CPU that shouldn't be.",
            "Check disk space — stay below 90% full. Clear Downloads and Trash.",
            "Restart the laptop — clears memory leaks and temporary files.",
            "If slowness persists for a week+, run the Performance Report from the Support Portal and attach it to a ticket.",
        ],
        "is_troubleshooting": True,
        "context_tags": ["performance"],
    },
    {
        "title": "I'm running out of disk space",
        "category": "Troubleshooting",
        "content": "Clear space by removing downloads, caches, and unused apps. Target <80% disk usage.",
        "steps": [
            "Empty the Trash / Recycle Bin.",
            "Clear the Downloads folder — move important files to OneDrive/Drive, delete the rest.",
            "Uninstall apps you no longer use.",
            "Clear browser cache — Chrome/Edge Settings → Privacy → Clear browsing data.",
            "For Mac, use Storage Management to find and remove large unused files.",
        ],
        "is_troubleshooting": True,
        "context_tags": ["performance", "storage"],
    },
]


SAMPLE_RESOURCES: list[dict] = [
    {"key": "vpn:corporate", "name": "Corporate VPN", "type": ResourceType.VPN, "owner_email": "engineer@example.com",
     "desc": "Corporate VPN access for remote work. Grants encrypted access to internal network and intranet resources.",
     "require_manager": True, "require_ops_lead": False, "risk": ResourceRiskLevel.MEDIUM},
    {"key": "github:acme/payments-service", "name": "Payments Service", "type": ResourceType.REPO, "owner_email": "engineer@example.com",
     "desc": "Core payments microservice handling transaction processing, billing, subscriptions, and refunds.",
     "require_manager": True, "require_ops_lead": False, "risk": ResourceRiskLevel.MEDIUM},
    {"key": "github:acme/backend-monorepo", "name": "Backend Monorepo", "type": ResourceType.REPO, "owner_email": "engineer@example.com",
     "desc": "Main backend monorepo with all microservices, shared libraries, and infrastructure-as-code.",
     "require_manager": True, "require_ops_lead": False, "risk": ResourceRiskLevel.MEDIUM},
    {"key": "db:prod-users", "name": "Production User Database", "type": ResourceType.DB, "owner_email": "support@example.com",
     "desc": "Primary production PostgreSQL database with user profiles, authentication, and PII. HIGH RISK.",
     "require_manager": True, "require_ops_lead": True, "risk": ResourceRiskLevel.HIGH},
    {"key": "drive:finance-q1", "name": "Finance Q1 Shared Drive", "type": ResourceType.DRIVE, "owner_email": "manager@example.com",
     "desc": "Finance team Q1 reports, budgets, and forecasting models. Restricted to finance team and approved reviewers.",
     "require_manager": True, "require_ops_lead": False, "risk": ResourceRiskLevel.MEDIUM},
    {"key": "software:tableau", "name": "Tableau Analytics License", "type": ResourceType.SOFTWARE, "owner_email": "engineer@example.com",
     "desc": "Tableau Creator or Explorer license for building dashboards and analyzing data. Limited paid seats.",
     "require_manager": True, "require_ops_lead": False, "risk": ResourceRiskLevel.LOW},
    {"key": "software:jetbrains", "name": "JetBrains All-Products Pack", "type": ResourceType.SOFTWARE, "owner_email": "engineer@example.com",
     "desc": "JetBrains IDEs including IntelliJ IDEA, PyCharm, WebStorm, DataGrip. For engineering roles.",
     "require_manager": True, "require_ops_lead": False, "risk": ResourceRiskLevel.LOW},
    {"key": "aws:prod-us-east-1", "name": "AWS Production Account", "type": ResourceType.AWS_ACCOUNT, "owner_email": "support@example.com",
     "desc": "AWS production account hosting all customer-facing services. Console access is HIGH RISK.",
     "require_manager": True, "require_ops_lead": True, "risk": ResourceRiskLevel.HIGH},
]


async def _get_user_by_email(db: AsyncSession, email: str) -> User:
    result = await db.execute(select(User).where(User.email == email))
    return result.scalar_one()


async def seed_articles(db: AsyncSession) -> None:
    content_owner = await _get_user_by_email(db, "content@example.com")
    ops_lead = await _get_user_by_email(db, "opslead@example.com")
    review_due = datetime.utcnow() + timedelta(days=90)

    print("\n=== SEEDING ARTICLES ===")
    created = 0
    skipped = 0
    for art in EXTENDED_ARTICLES:
        existing = await db.execute(select(FAQArticle).where(FAQArticle.title == art["title"]))
        if existing.scalar_one_or_none():
            skipped += 1
            continue
        article = FAQArticle(
            title=art["title"],
            category=art["category"],
            content=art["content"],
            steps=art["steps"],
            is_troubleshooting=art["is_troubleshooting"],
            context_tags=art["context_tags"],
            status=ArticleStatus.PUBLISHED,
            author_id=content_owner.id,
            reviewer_id=ops_lead.id,
            last_reviewed_at=datetime.utcnow(),
            review_due_date=review_due,
        )
        db.add(article)
        created += 1
    await db.commit()
    print(f"Articles: {created} created, {skipped} already existed")

    print("\nEmbedding new articles (this may take a while — Voyage AI free tier is 3 RPM, we auto-retry on rate limit)...")
    result = await db.execute(select(FAQArticle).where(FAQArticle.status == ArticleStatus.PUBLISHED))
    all_articles = list(result.scalars().all())
    total = len(all_articles)
    for i, a in enumerate(all_articles, 1):
        from app.models.article import ArticleChunk
        has_chunks = (await db.execute(select(ArticleChunk).where(ArticleChunk.article_id == a.id))).scalar_one_or_none()
        if has_chunks:
            print(f"  [{i}/{total}] SKIP (already indexed): {a.title}")
            continue
        await index_article(a, db)
        await db.commit()
        print(f"  [{i}/{total}] INDEXED: {a.title}")


async def seed_resources(db: AsyncSession) -> None:
    print("\n=== SEEDING RESOURCES ===")
    ops_lead = await _get_user_by_email(db, "opslead@example.com")
    created = 0
    skipped = 0
    for r in SAMPLE_RESOURCES:
        existing = await db.execute(select(ResourceApprover).where(ResourceApprover.resource_key == r["key"]))
        if existing.scalar_one_or_none():
            skipped += 1
            continue

        owner = await _get_user_by_email(db, r["owner_email"])
        resource = ResourceApprover(
            resource_key=r["key"],
            resource_name=r["name"],
            resource_type=r["type"],
            description=r["desc"],
            approval_mode=ApprovalMode.ANY_OWNER,
            require_manager=r["require_manager"],
            require_ops_lead=r["require_ops_lead"],
            risk_level=r["risk"],
            default_scope=ResourceScope.PERMANENT,
            status=ResourceStatus.PUBLISHED,
            created_by=owner.id,
            reviewed_by=ops_lead.id,
            reviewer_comment="Seeded resource",
        )
        db.add(resource)
        await db.flush()
        await db.execute(insert(resource_owners_table).values(
            resource_id=resource.id, user_id=owner.id
        ))
        await db.commit()

        # Embed for semantic matching
        fresh = (await db.execute(
            select(ResourceApprover).where(ResourceApprover.id == resource.id)
        )).scalar_one()
        await index_resource(fresh, db)
        await db.commit()
        print(f"  Added + indexed: {r['name']} (owner: {r['owner_email']})")
        created += 1
    print(f"Resources: {created} created, {skipped} already existed")


async def link_demo_user_manager(db: AsyncSession) -> None:
    user = await _get_user_by_email(db, "user@example.com")
    mgr = await _get_user_by_email(db, "manager@example.com")
    if user.manager_id != mgr.id:
        user.manager_id = mgr.id
        await db.commit()
        print(f"\nLinked {user.name} → manager: {mgr.name}")


async def main():
    async with AsyncSessionLocal() as db:
        await seed_articles(db)
        await seed_resources(db)
        await link_demo_user_manager(db)
    print("\n=== DONE ===")


if __name__ == "__main__":
    asyncio.run(main())
