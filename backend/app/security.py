import os

from fastapi import HTTPException, Security
from fastapi.security import APIKeyHeader

header = APIKeyHeader(name="X-API-Key", auto_error=False)

def require_key(key: str | None = Security(header)):
    expected = os.getenv("DEMO_API_KEY")
    if not expected or key != expected:
        raise HTTPException(status_code=401, detail="Invalid API key")