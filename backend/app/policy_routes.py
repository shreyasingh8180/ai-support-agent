from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from .database import get_db
from .policy import search_policy

router = APIRouter()


@router.get("/policies/search")
def policy_search(q: str, db: Session = Depends(get_db)):
    return search_policy(db, q)
