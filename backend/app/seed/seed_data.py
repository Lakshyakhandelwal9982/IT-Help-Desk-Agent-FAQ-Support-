import asyncio
import uuid
from datetime import datetime, timedelta

from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, text

from app.database import AsyncSessionLocal, engine, Base
from app.core.auth import hash_password
from app.models.user import User, UserRole, EmploymentType
from app.models.article import FAQArticle, ArticleStatus
from app.services.knowledge_base import index_article


SEED_USERS = [
    {"email": "user@example.com",          "name": "Demo User",           "role": UserRole.USER,                  "employment_type": EmploymentType.FULL_TIME,  "password": "user123"},
    {"email": "content@example.com",        "name": "Yogesh Y",            "role": UserRole.IT_CONTENT_OWNER,      "employment_type": EmploymentType.FULL_TIME,  "password": "content123"},
    {"email": "opslead@example.com",        "name": "Swaroop",             "role": UserRole.IT_OPERATIONS_LEAD,    "employment_type": EmploymentType.FULL_TIME,  "password": "opslead123"},
    {"email": "support@example.com",        "name": "Rahul IT",            "role": UserRole.IT_SUPPORT_AGENT,      "employment_type": EmploymentType.FULL_TIME,  "password": "support123"},
    {"email": "manager@example.com",        "name": "Rajib Basu",          "role": UserRole.IT_OPERATIONS_MANAGER, "employment_type": EmploymentType.FULL_TIME,  "password": "manager123"},
    {"email": "engineer@example.com",       "name": "Platform Engineer",   "role": UserRole.IT_PLATFORM_ENGINEER,  "employment_type": EmploymentType.FULL_TIME,  "password": "engineer123"},
]

SEED_FAQS = [
    {
        "title": "Where is the IT Helpdesk Booth?",
        "category": "Location",
        "content": "The IT Helpdesk Booth is located at the Indira Nooyi Cabin, the first cabin on the left side when you enter the right wing of the office.",
        "steps": None,
        "is_troubleshooting": False,
        "context_tags": ["office", "hackathon"],
    },
    {
        "title": "Where can I collect an IT asset?",
        "category": "Asset Management",
        "content": "Visit the Indira Nooyi Cabin, the first cabin on the left when entering the right wing of the office.",
        "steps": None,
        "is_troubleshooting": False,
        "context_tags": ["office", "hackathon"],
    },
    {
        "title": "What is the Equipment Issuance Form?",
        "category": "Asset Management",
        "content": "It is a document used to record and track IT assets such as laptops and accessories issued to users during the hackathon. It must be signed at the time of collection.",
        "steps": None,
        "is_troubleshooting": False,
        "context_tags": ["hackathon"],
    },
    {
        "title": "What are the default system configurations provided?",
        "category": "System Setup",
        "content": "Standard setup includes the operating system, browser, VS Code, Git, and required SDKs.",
        "steps": None,
        "is_troubleshooting": False,
        "context_tags": ["hackathon"],
    },
    {
        "title": "How do I connect to the hackathon Wi-Fi?",
        "category": "Network",
        "content": "Follow the steps below to connect to the hackathon Wi-Fi network.",
        "steps": [
            "Go to Wi-Fi settings on your laptop.",
            "Select the 'Hackathon 2026' network from the list.",
            "Enter the shared password provided by the IT team.",
            "If you do not have the password, visit the IT Helpdesk Booth.",
        ],
        "is_troubleshooting": False,
        "context_tags": ["hackathon"],
    },
    {
        "title": "What are the IT support working hours during the hackathon?",
        "category": "Support Hours",
        "content": "IT support is available from 8 AM to 8 PM, Monday to Saturday, from 20 April to 2 May.",
        "steps": None,
        "is_troubleshooting": False,
        "context_tags": ["hackathon"],
    },
    {
        "title": "How do I return an IT asset?",
        "category": "Asset Management",
        "content": "Visit the IT Helpdesk Booth to return your asset and complete the paperwork.",
        "steps": [
            "Visit the IT Helpdesk Booth at the Indira Nooyi Cabin.",
            "Hand over the asset to the IT team.",
            "Sign the Equipment Issuance Form to confirm the return.",
            "Keep your copy of the signed form.",
        ],
        "is_troubleshooting": False,
        "context_tags": ["office", "hackathon"],
    },
    {
        "title": "Can I use personal USB devices on my laptop?",
        "category": "Policy",
        "content": "No. Personal USB devices are not permitted as per Centific standard process.",
        "steps": None,
        "is_troubleshooting": False,
        "context_tags": ["office", "hackathon"],
    },
    {
        "title": "What is the process to replace a faulty or failed laptop?",
        "category": "Hardware",
        "content": "Visit the IT Booth to report and get your laptop replaced.",
        "steps": [
            "Visit the IT Booth at the Indira Nooyi Cabin.",
            "Report the issue to the IT team.",
            "The IT team will troubleshoot the device.",
            "If a hardware failure is confirmed, a replacement device or spare part will be issued.",
            "The Equipment Issuance Form will be updated for the new asset.",
        ],
        "is_troubleshooting": True,
        "context_tags": ["hackathon"],
    },
    {
        "title": "An application crashed during coding. How do I recover?",
        "category": "Troubleshooting",
        "content": "Steps to recover from an application crash.",
        "steps": [
            "Restart the application.",
            "Restore your work from the autosave if available.",
            "If the application continues to crash, restart your laptop.",
            "If the issue persists, visit the IT Helpdesk Booth.",
        ],
        "is_troubleshooting": True,
        "context_tags": ["hackathon"],
    },
    {
        "title": "My system froze. What should I do?",
        "category": "Troubleshooting",
        "content": "Steps to recover from a frozen system.",
        "steps": [
            "Force restart by holding the power button until the device turns off.",
            "Wait 10 seconds, then press the power button to turn it back on.",
            "After restart, open only the essential applications.",
            "If the system freezes again, visit the IT Helpdesk Booth.",
        ],
        "is_troubleshooting": True,
        "context_tags": ["office", "hackathon"],
    },
    {
        "title": "Are there any restricted websites or tools?",
        "category": "Policy",
        "content": "Avoid unsafe or non-compliant tools. Follow the Mentor Guidelines provided at the start of the hackathon.",
        "steps": None,
        "is_troubleshooting": False,
        "context_tags": ["hackathon"],
    },
    {
        "title": "My laptop is not turning on. What should I do?",
        "category": "Troubleshooting",
        "content": "Steps to troubleshoot a laptop that will not power on.",
        "steps": [
            "Check that the charger is properly plugged in.",
            "Try a different power outlet.",
            "Check the charging indicator light on the laptop.",
            "Press and hold the power button for 10 to 15 seconds, then try turning the laptop on again.",
            "If it still does not turn on, visit the IT Helpdesk Booth.",
        ],
        "is_troubleshooting": True,
        "context_tags": ["office", "hackathon"],
    },
    {
        "title": "Wi-Fi is not working on my laptop. How do I fix it?",
        "category": "Troubleshooting",
        "content": "Steps to troubleshoot Wi-Fi connectivity issues.",
        "steps": [
            "Turn Wi-Fi off and then on again from the system tray.",
            "Forget the network and reconnect using the shared password.",
            "Restart the device.",
            "If the issue continues, contact the IT team at the booth.",
        ],
        "is_troubleshooting": True,
        "context_tags": ["office", "hackathon"],
    },
    {
        "title": "What applications are pre-installed on my system?",
        "category": "System Setup",
        "content": "Please contact the IT Helpdesk Booth for the full list of pre-installed applications for your device. This article will be updated with the complete list before the event.",
        "steps": None,
        "is_troubleshooting": False,
        "context_tags": ["hackathon"],
    },
    {
        "title": "How do I start my work and who should I contact?",
        "category": "Onboarding",
        "content": "Please refer to the onboarding guide provided by your mentor. For IT-related queries, visit the IT Helpdesk Booth or raise a query through this support agent.",
        "steps": None,
        "is_troubleshooting": False,
        "context_tags": ["hackathon"],
    },
]


async def seed(db: AsyncSession):
    await db.execute(text("CREATE EXTENSION IF NOT EXISTS vector"))
    await db.commit()

    result = await db.execute(select(User).limit(1))
    if result.scalar_one_or_none():
        print("Seed data already exists. Skipping.")
        return

    print("Seeding users...")
    users: dict[str, User] = {}
    for u in SEED_USERS:
        user = User(
            email=u["email"],
            name=u["name"],
            role=u["role"],
            employment_type=u["employment_type"],
            hashed_password=hash_password(u["password"]),
        )
        db.add(user)
        users[u["role"].value] = user

    await db.flush()

    content_owner = users[UserRole.IT_CONTENT_OWNER.value]
    ops_lead = users[UserRole.IT_OPERATIONS_LEAD.value]
    review_due = datetime.utcnow() + timedelta(days=90)

    print("Seeding FAQ articles...")
    for faq in SEED_FAQS:
        article = FAQArticle(
            title=faq["title"],
            category=faq["category"],
            content=faq["content"],
            steps=faq["steps"],
            is_troubleshooting=faq["is_troubleshooting"],
            context_tags=faq["context_tags"],
            status=ArticleStatus.PUBLISHED,
            author_id=content_owner.id,
            reviewer_id=ops_lead.id,
            last_reviewed_at=datetime.utcnow(),
            review_due_date=review_due,
        )
        db.add(article)

    await db.commit()
    print(f"Seeded {len(SEED_USERS)} users and {len(SEED_FAQS)} FAQ articles.")

    print("Embedding articles into vector store...")
    result = await db.execute(select(FAQArticle).where(FAQArticle.status == ArticleStatus.PUBLISHED))
    articles = result.scalars().all()
    for i, article in enumerate(articles):
        await index_article(article, db)
        print(f"  Indexed ({i+1}/{len(articles)}): {article.title}")
    await db.commit()
    print("Done. Knowledge base ready.")


async def main():
    async with AsyncSessionLocal() as db:
        await seed(db)


if __name__ == "__main__":
    asyncio.run(main())
