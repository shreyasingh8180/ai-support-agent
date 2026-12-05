from google import genai
from google.genai import types

from . import database  # noqa: F401  (loads .env)

MODEL = "gemini-embedding-001"
DIMENSIONS = 768


def embed(texts: list[str], task_type: str) -> list[list[float]]:
    client = genai.Client()  # reads GEMINI_API_KEY
    result = client.models.embed_content(
        model=MODEL,
        contents=texts,
        config=types.EmbedContentConfig(task_type=task_type, output_dimensionality=DIMENSIONS),
    )
    return [e.values for e in result.embeddings]
