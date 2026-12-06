import json
import logging
from collections.abc import Iterator

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from .agent import build_agent
from .auth import get_current_user
from .database import SessionLocal, get_db
from .models import Message, User

router = APIRouter()
log = logging.getLogger(__name__)


class ChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=1000)


def _customer_id(user: User) -> int:
    # The customer comes from the login token, never from the request body.
    if user.customer_id is None:
        raise HTTPException(status_code=403, detail="Only customers can use the chat")
    return user.customer_id


def _load_history(db: Session, customer_id: int, limit: int = 10) -> list[tuple[str, str]]:
    query = select(Message).where(Message.customer_id == customer_id).order_by(Message.id.desc()).limit(limit)
    return [(m.role, m.content) for m in reversed(db.scalars(query).all())]


def _save_exchange(customer_id: int, user_text: str, reply: str) -> None:
    # Own session: a streaming response outlives the request's dependency session.
    with SessionLocal() as db:
        db.add(Message(customer_id=customer_id, role="user", content=user_text))
        db.add(Message(customer_id=customer_id, role="assistant", content=reply))
        db.commit()


def format_sse(event: str, data: dict) -> str:
    return f"event: {event}\ndata: {json.dumps(data)}\n\n"


def stream_chat_events(agent, history: list, message: str) -> Iterator[tuple[str, dict]]:
    """Turn the agent's run into events: step, token, done, error. No database access here."""
    tools_used: list[str] = []
    final_reply = None
    try:
        stream = agent.stream(
            {"messages": [*history, ("user", message)]},
            {"recursion_limit": 10},
            stream_mode=["updates", "messages"],
        )
        for mode, data in stream:
            if mode == "messages":
                chunk, meta = data
                is_text = isinstance(chunk.content, str) and chunk.content
                if meta.get("langgraph_node") == "model" and is_text and not chunk.tool_call_chunks:
                    yield "token", {"text": chunk.content}
            elif mode == "updates":
                for node, update in data.items():
                    for msg in (update or {}).get("messages", []):
                        if node == "model" and getattr(msg, "tool_calls", None):
                            for call in msg.tool_calls:
                                tools_used.append(call["name"])
                                yield "step", {"type": "tool_call", "tool": call["name"], "args": call["args"]}
                        elif node == "model":
                            final_reply = msg.content
                        elif node == "tools":
                            yield "step", {"type": "tool_result", "tool": msg.name, "result": str(msg.content)[:300]}
        if final_reply is None:
            raise RuntimeError("Agent finished without a reply")
        yield "done", {"reply": final_reply, "tools_used": tools_used}
    except Exception as e:
        log.exception("Chat stream failed")
        busy = getattr(e, "status_code", None) == 429
        text = "The AI service is busy. Please try again in a minute." if busy else "Something went wrong. Please try again."
        yield "error", {"message": text}


@router.post("/chat")
def chat(request: ChatRequest, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    customer_id = _customer_id(user)
    history = _load_history(db, customer_id)

    result = build_agent(customer_id).invoke(
        {"messages": [*history, ("user", request.message)]},
        {"recursion_limit": 10},
    )
    reply = result["messages"][-1].content
    tools_used = [
        call["name"] for m in result["messages"][len(history):] for call in getattr(m, "tool_calls", [])
    ]
    _save_exchange(customer_id, request.message, reply)
    return {"reply": reply, "tools_used": tools_used}


@router.post("/chat/stream")
def chat_stream(request: ChatRequest, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    customer_id = _customer_id(user)
    history = _load_history(db, customer_id)
    agent = build_agent(customer_id)

    def event_stream():
        for event, data in stream_chat_events(agent, history, request.message):
            if event == "done":  # save before the last yield, in case the browser disconnects
                _save_exchange(customer_id, request.message, data["reply"])
            yield format_sse(event, data)

    return StreamingResponse(
        event_stream(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


@router.get("/chat/history")
def chat_history(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    return [{"role": role, "content": content} for role, content in _load_history(db, _customer_id(user), 50)]
