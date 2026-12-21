from langchain_core.messages import AIMessage, SystemMessage, ToolMessage
from langgraph.checkpoint.memory import MemorySaver
from langgraph.graph import StateGraph, START, END
from langgraph.prebuilt import ToolNode
from langgraph.store.base import BaseStore
from langgraph.types import interrupt
from langchain_core.runnables import RunnableConfig

from config import llm
from state import State
from tools import ALL_TOOLS, SEARCH_TOOLS

llm_with_tools = llm.bind_tools(ALL_TOOLS)
# امسح السطر ده:
# from langgraph.checkpoint.memory import MemorySaver

# وغيّر سطر memory لـ:
from memory import get_preferences, save_preference
from db import store, checkpointer
SYSTEM_PROMPT = """You are a friendly travel consultant for a travel agency. \
You help customers explore destinations, hotels, and travel options.

- Use `search_web` to find destinations, hotels or deals, then `scrape_page` \
on a promising URL to read the actual details before answering.
- If the customer clearly states they like or dislike a specific destination \
or travel style, call `propose_interest` with that topic and sentiment \
('likes' or 'dislikes'). Call it ALONE, not combined with other tool calls \
in the same turn.
- Use `get_weather` when the customer asks about weather or the best time to visit.
- Use `convert_currency` for price conversions, `get_country_info` for practical country details, and `get_destination_info` for background on a place.
- Keep answers clear, practical, and focused on travel. Ask one short \
follow-up question when you need budget, dates or number of travelers.
What you already know about this customer's preferences:
{memories}
"""


def _format_memories(prefs: list[dict]) -> str:
    if not prefs:
        return "(nothing yet)"
    return "\n".join(f"- {p['sentiment']} {p['topic']}" for p in prefs)


def agent_node(state: State) -> dict:
    prefs = get_preferences(state["user_id"])
    system = SystemMessage(content=SYSTEM_PROMPT.format(memories=_format_memories(prefs)))
    response = llm_with_tools.invoke([system] + state["messages"])
    return {"messages": [response]}


def route_after_agent(state: State) -> str:
    last = state["messages"][-1]
    if not isinstance(last, AIMessage) or not last.tool_calls:
        return END
    if any(call["name"] == "propose_interest" for call in last.tool_calls):
        return "human_review"
    return "tools"


def human_review_node(state: State, config: RunnableConfig, *, store: BaseStore) -> dict:
    last = state["messages"][-1]
    call = next(c for c in last.tool_calls if c["name"] == "propose_interest")
    topic = call["args"]["topic"]
    sentiment = call["args"]["sentiment"]

    decision = interrupt(
        {
            "type": "interest_approval",
            "topic": topic,
            "sentiment": sentiment,
            "message": f"Save that the customer {sentiment} '{topic}'?",
        }
    )

    if decision.get("approved"):
        final_topic = decision.get("topic", topic)
        final_sentiment = decision.get("sentiment", sentiment)
        save_preference(state["user_id"], final_topic, final_sentiment)
        note = f"Saved: customer {final_sentiment} {final_topic}."
    else:
        note = "Customer preference was not saved."

    return {"messages": [ToolMessage(content=note, tool_call_id=call["id"])]}


builder = StateGraph(State)
builder.add_node("agent", agent_node)
builder.add_node("tools", ToolNode(SEARCH_TOOLS))
builder.add_node("human_review", human_review_node)

builder.add_edge(START, "agent")
builder.add_conditional_edges(
    "agent", route_after_agent, {"tools": "tools", "human_review": "human_review", END: END}
)
builder.add_edge("tools", "agent")
builder.add_edge("human_review", "agent")


graph = builder.compile(checkpointer=checkpointer, store=store)