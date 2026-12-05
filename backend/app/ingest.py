"""Load the policy files into the database. Run: python -m app.ingest"""
from pathlib import Path

from sqlalchemy import delete, text

from .database import SessionLocal, engine
from .embeddings import embed
from .policy import PolicyChunk

POLICY_DIR = Path(__file__).resolve().parent.parent / "policies"


def chunk_file(path: Path) -> list[str]:
    """One chunk per paragraph, with the document title added for context."""
    blocks = [b.strip() for b in path.read_text(encoding="utf-8").split("\n\n") if b.strip()]
    title = blocks[0].lstrip("# ")
    return [f"{title}: {block}" for block in blocks[1:]]


def ingest():
    chunks = [(p.name, c) for p in sorted(POLICY_DIR.glob("*.md")) for c in chunk_file(p)]
    vectors = embed([c for _, c in chunks], "RETRIEVAL_DOCUMENT")

    with engine.begin() as conn:
        conn.execute(text("CREATE EXTENSION IF NOT EXISTS vector"))
    PolicyChunk.__table__.create(engine, checkfirst=True)

    with SessionLocal() as db:
        db.execute(delete(PolicyChunk))  # safe to run again after editing policies
        db.add_all(
            PolicyChunk(source=s, content=c, embedding=v) for (s, c), v in zip(chunks, vectors)
        )
        db.commit()
    print(f"Stored {len(chunks)} policy chunks.")


if __name__ == "__main__":
    ingest()
