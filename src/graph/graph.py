# -*- coding: utf-8 -*-
"""
LangGraph Agent 主图定义
"""
from typing import TypedDict, List, Any, Annotated, AsyncGenerator
from langchain_core.messages import BaseMessage, AIMessage, HumanMessage, ToolMessage
from langgraph.graph import StateGraph, END
from langgraph.graph.message import add_messages
from langgraph.checkpoint.memory import MemorySaver

from .nodes import crawler_node, analyzer_node, memory_node, router_node, chat_node


class AgentState(TypedDict):
    """Agent 状态"""
    messages: Annotated[List[BaseMessage], add_messages]
    raw_documents: List[Any]
    analysis_result: str
    keyword: str
    should_stop: bool
    next_node: str


_memory_saver = MemorySaver()
_agent_app = None
_thread_id = "default_thread"


def create_agent_graph() -> StateGraph:
    workflow = StateGraph(AgentState)

    workflow.add_node("router", router_node)
    workflow.add_node("crawler", crawler_node)
    workflow.add_node("analyzer", analyzer_node)
    workflow.add_node("memory", memory_node)
    workflow.add_node("chat", chat_node)

    workflow.set_entry_point("router")

    def route_decision(state: dict) -> str:
        return state.get("next_node", "chat")

    workflow.add_conditional_edges(
        "router",
        route_decision,
        {
            "crawler": "crawler",
            "analyzer": "analyzer",
            "chat": "chat"
        }
    )

    workflow.add_conditional_edges(
        "crawler",
        lambda state: state.get("next_node", "end"),
        {
            "analyzer": "analyzer",
            "end": END
        }
    )

    workflow.add_edge("analyzer", "memory")
    workflow.add_edge("memory", END)
    workflow.add_edge("chat", END)

    app = workflow.compile(checkpointer=_memory_saver)

    return app


def get_agent_app() -> StateGraph:
    global _agent_app
    if _agent_app is None:
        _agent_app = create_agent_graph()
    return _agent_app


async def run_agent(user_message: str) -> dict:
    app = get_agent_app()
    
    config = {"configurable": {"thread_id": _thread_id}}
    
    result = await app.ainvoke(
        {"messages": [HumanMessage(content=user_message)]},
        config=config
    )

    return result


async def run_agent_stream(user_message: str) -> AsyncGenerator[dict, None]:
    """
    流式运行 Agent

    参数:
        user_message: 用户消息

    返回:
        异步生成器，每次 yield 一个状态更新
    """
    app = get_agent_app()
    
    config = {"configurable": {"thread_id": _thread_id}}

    async for event in app.astream_events(
        {"messages": [HumanMessage(content=user_message)]},
        config=config,
        version="v2"
    ):
        yield event


def get_last_ai_message(state: dict) -> str:
    messages = state.get("messages", [])
    for msg in reversed(messages):
        if isinstance(msg, AIMessage):
            return msg.content if hasattr(msg, 'content') else str(msg)
    return ""


def clear_memory():
    """清除记忆"""
    global _agent_app, _memory_saver
    _memory_saver = MemorySaver()
    _agent_app = None
