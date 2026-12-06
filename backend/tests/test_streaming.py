from langchain_core.messages import AIMessage, AIMessageChunk, ToolMessage

from app.chat_routes import format_sse, stream_chat_events


class FakeAgent:
    def __init__(self, events=None, error=None):
        self.events, self.error = events or [], error

    def stream(self, inputs, config=None, stream_mode=None):
        if self.error:
            raise self.error
        yield from self.events


def run(agent):
    return list(stream_chat_events(agent, [], "hi"))


def chunk(text, node="model"):
    return "messages", (AIMessageChunk(content=text), {"langgraph_node": node})


def test_format_sse():
    assert format_sse("token", {"text": "hi"}) == 'event: token\ndata: {"text": "hi"}\n\n'


def test_full_run_with_a_tool_call():
    call = {"name": "check_order", "args": {"order_id": 1}, "id": "c1"}
    agent = FakeAgent([
        ("updates", {"model": {"messages": [AIMessage(content="", tool_calls=[call])]}}),
        ("updates", {"tools": {"messages": [ToolMessage(content="Order 1: Mouse", name="check_order", tool_call_id="c1")]}}),
        chunk("Your "),
        chunk("order"),
        ("updates", {"model": {"messages": [AIMessage(content="Your order")]}}),
    ])
    events = run(agent)
    assert [e for e, _ in events] == ["step", "step", "token", "token", "done"]
    assert events[0][1] == {"type": "tool_call", "tool": "check_order", "args": {"order_id": 1}}
    assert events[1][1]["result"] == "Order 1: Mouse"
    assert events[-1][1] == {"reply": "Your order", "tools_used": ["check_order"]}


def test_text_from_other_nodes_is_not_streamed():
    agent = FakeAgent([chunk("secret tool output", node="tools"),
                       ("updates", {"model": {"messages": [AIMessage(content="ok")]}})])
    assert [e for e, _ in run(agent)] == ["done"]


def test_agent_failure_becomes_one_error_event_without_details():
    events = run(FakeAgent(error=RuntimeError("db password is hunter2")))
    assert [e for e, _ in events] == ["error"]
    assert "hunter2" not in events[0][1]["message"]


def test_run_without_a_reply_is_an_error():
    assert [e for e, _ in run(FakeAgent([]))] == ["error"]
