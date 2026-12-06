from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from .agent import build_agent
from .auth import get_current_user
from .database import get_db
from .models import Message, User

router = APIRouter()


class ChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=1000)


@router.post("/chat")
def chat(request: ChatRequest, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    # The customer comes from the login token, never from the request body.
    if user.customer_id is None:
        raise HTTPException(status_code=403, detail="Only customers can use the chat")
    customer_id = user.customer_id

    query = (
        select(Message).where(Message.customer_id == customer_id).order_by(Message.id.desc()).limit(10)
    )
    history = [(m.role, m.content) for m in reversed(db.scalars(query).all())]

    result = build_agent(customer_id).invoke(
        {"messages": [*history, ("user", request.message)]},
        {"recursion_limit": 10},
    )
    reply = result["messages"][-1].content
    tools_used = [
        call["name"]
        for m in result["messages"][len(history):]
        for call in getattr(m, "tool_calls", [])
    ]

    db.add(Message(customer_id=customer_id, role="user", content=request.message))
    db.add(Message(customer_id=customer_id, role="assistant", content=reply))
    db.commit()
    return {"reply": reply, "tools_used": tools_used}
