import os

from langchain_core.messages import SystemMessage
from langchain_core.tools import tool
from langchain_groq import ChatGroq
from langgraph.graph import START, MessagesState, StateGraph
from langgraph.prebuilt import ToolNode, tools_condition

from .database import SessionLocal
from .models import Order
from .policy import search_policy
from .refunds import create_refund_request

SYSTEM_PROMPT = """You are a customer support agent for an online store.
- Use the tools to get order and policy facts. Never guess them.
- If you need an order number and don't have it, ask for it.
- To start a refund, check the order and the refund policy first, then call request_refund.
- You can only SUBMIT refund requests. A human approves them. Never say a refund is approved or paid.
- Ask the customer for the reason if they haven't given one.
- Keep replies short and polite.
- Only offer actions you have a tool for. You can: check orders, search policies, and submit refund requests for delivered orders.
- You cannot cancel orders. If a customer wants to cancel, tell them a support team member will need to help.
- If a customer's story doesn't match the order status (for example "arrived damaged" on an order that hasn't been delivered), point that out politely."""


def build_agent(customer_id: int):
    # customer_id is fixed here by our code, so the model cannot choose another customer.
    @tool
    def check_order(order_id: int) -> str:
        """Get the item, amount, status and date of one of the customer's orders."""
        with SessionLocal() as db:
            order = db.get(Order, order_id)
            if order is None or order.customer_id != customer_id:
                return "Order not found for this customer."
            return (
                f"Order {order.id}: {order.item}, amount {order.amount}, "
                f"status {order.status}, ordered on {order.ordered_at:%d %b %Y}"
            )

    @tool
    def search_policies(question: str) -> str:
        """Search the store's refund, shipping, cancellation and warranty policies."""
        with SessionLocal() as db:
            results = search_policy(db, question)
        return "\n".join(f"[{r['source']}] {r['content']}" for r in results)

    @tool
    def request_refund(order_id: int, reason: str) -> str:
        """Submit a refund request for one delivered order. A human reviews it; it is not instant."""
        with SessionLocal() as db:
            return create_refund_request(db, customer_id, order_id, reason)[1]

    tools = [check_order, search_policies, request_refund]
    model = ChatGroq(
        model=os.getenv("GROQ_MODEL", "openai/gpt-oss-120b"), temperature=0
    ).bind_tools(tools)

    def call_model(state: MessagesState):
        messages = [SystemMessage(SYSTEM_PROMPT), *state["messages"]]
        return {"messages": [model.invoke(messages)]}

    graph = StateGraph(MessagesState)
    graph.add_node("model", call_model)
    graph.add_node("tools", ToolNode(tools))
    graph.add_edge(START, "model")
    graph.add_conditional_edges("model", tools_condition)  # to "tools" or end
    graph.add_edge("tools", "model")
    return graph.compile()
