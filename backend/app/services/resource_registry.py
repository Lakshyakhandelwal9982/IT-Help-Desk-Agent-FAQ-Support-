"""
Resource registry — stores resources (repos, AWS accounts, drives, DBs, VPN, etc.)
with their owners and approval requirements.

Uses the same vector embedding approach as the FAQ knowledge base: each published
resource has an embedding of "name + description" so a user's natural-language
request can be matched to the right resource via cosine similarity.
"""
from dataclasses import dataclass

from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, text

from app.models.resource_approver import ResourceApprover, ResourceStatus
from app.services.embedding import embed_texts, embed_query


@dataclass
class ResourceMatch:
    resource: ResourceApprover
    score: float


async def index_resource(resource: ResourceApprover, db: AsyncSession) -> None:
    """Embed the resource's name+description and save the vector."""
    text_for_embedding = f"{resource.resource_name}\n{resource.description}"
    embeddings = await embed_texts([text_for_embedding])
    resource.embedding = embeddings[0]
    await db.flush()


async def find_resource(
    query: str,
    db: AsyncSession,
    top_k: int = 3,
    embedding: list[float] | None = None,
) -> list[ResourceMatch]:
    """Given a natural-language query, return top-k matching published resources.
    If an embedding is provided, reuses it instead of calling Voyage AI again (saves quota).
    """
    if embedding is None:
        embedding = await embed_query(query)

    stmt = text("""
        SELECT id, 1 - (embedding <=> CAST(:embedding AS vector)) AS score
        FROM resource_approvers
        WHERE status = 'PUBLISHED' AND embedding IS NOT NULL
        ORDER BY embedding <=> CAST(:embedding AS vector)
        LIMIT :limit
    """)

    rows = (await db.execute(stmt, {"embedding": str(embedding), "limit": top_k})).fetchall()

    results: list[ResourceMatch] = []
    for row in rows:
        res_obj = (await db.execute(select(ResourceApprover).where(ResourceApprover.id == row.id))).scalar_one_or_none()
        if res_obj:
            results.append(ResourceMatch(resource=res_obj, score=float(row.score)))
    return results
