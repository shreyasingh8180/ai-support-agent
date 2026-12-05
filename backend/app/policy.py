from pgvector.sqlalchemy import Vector
from sqlalchemy import String, Text, select
from sqlalchemy.orm import Mapped, Session, mapped_column

from .database import Base
from .embeddings import DIMENSIONS, embed


class PolicyChunk(Base):
    __tablename__ = "policy_chunks"

    id: Mapped[int] = mapped_column(primary_key=True)
    source: Mapped[str] = mapped_column(String(100))
    content: Mapped[str] = mapped_column(Text)
    embedding: Mapped[list[float]] = mapped_column(Vector(DIMENSIONS))


def search_policy(db: Session, question: str, limit: int = 3) -> list[dict]:
    vector = embed([question], "RETRIEVAL_QUERY")[0]
    distance = PolicyChunk.embedding.cosine_distance(vector)
    rows = db.execute(select(PolicyChunk, distance).order_by(distance).limit(limit)).all()
    return [
        {"source": chunk.source, "content": chunk.content, "score": round(1 - d, 3)}
        for chunk, d in rows
    ]
