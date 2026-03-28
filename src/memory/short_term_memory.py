# -*- coding: utf-8 -*-
"""
短期记忆模块 - 带摘要压缩的对话历史管理
"""
from typing import List, Tuple, Optional
from langchain_core.messages import BaseMessage, HumanMessage, AIMessage, SystemMessage
import os

from dotenv import load_dotenv
from langchain_core.language_models.chat_models import BaseChatModel

# 延迟导入 LLM，避免循环依赖
def _get_llm() -> BaseChatModel:
    from src.graph.llm import llm
    return llm

load_dotenv()


class SummarizingMemory:
    """
    带摘要压缩的短期记忆管理类

    工作原理：
    1. 维护一个消息缓冲区（最近的 N 条消息）
    2. 当消息数超过阈值时，将最旧的 M 条消息用 LLM 压缩成摘要
    3. 摘要作为 SystemMessage 放在最前面，保留核心上下文信息

    示例:
        >>> manager = SummarizingMemory(max_messages=20, compress_count=5)
        >>> if manager.should_compress(messages):
        ...     new_messages, summary = await manager.compress_messages(messages)
    """

    def __init__(
        self,
        max_messages: int = 20,
        compress_count: int = 5,
        summary_prefix: str = "对话摘要："
    ):
        """
        初始化摘要记忆管理器

        Args:
            max_messages: 消息数量阈值，超过此值触发压缩
            compress_count: 每次压缩多少条历史消息
            summary_prefix: 摘要消息的前缀标识
        """
        self.max_messages = max_messages
        self.compress_count = compress_count
        self.summary_prefix = summary_prefix

    def should_compress(self, messages: List[BaseMessage]) -> bool:
        """判断是否需要压缩"""
        non_system_msgs = [m for m in messages if not isinstance(m, SystemMessage)]
        return len(non_system_msgs) >= self.max_messages

    def _get_messages_to_compress(self, messages: List[BaseMessage]) -> List[BaseMessage]:
        """获取需要压缩的消息（最旧的 N 条非系统消息）"""
        non_system_msgs = [m for m in messages if not isinstance(m, SystemMessage)]
        return non_system_msgs[:self.compress_count]

    def _get_remaining_messages(self, messages: List[BaseMessage]) -> List[BaseMessage]:
        """获取压缩后保留的消息"""
        non_system_msgs = [m for m in messages if not isinstance(m, SystemMessage)]
        return non_system_msgs[self.compress_count:]

    async def compress_messages(self, messages: List[BaseMessage]) -> Tuple[List[BaseMessage], str]:
        """
        压缩历史消息

        Args:
            messages: 原始消息列表

        Returns:
            (压缩后的消息列表，生成的摘要)
        """
        messages_to_compress = self._get_messages_to_compress(messages)
        remaining_messages = self._get_remaining_messages(messages)
        summary = await self._generate_summary(messages_to_compress)
        summary_msg = SystemMessage(content=f"{self.summary_prefix}{summary}")
        return [summary_msg] + remaining_messages, summary

    async def _generate_summary(self, messages: List[BaseMessage]) -> str:
        """使用 LLM 生成消息摘要"""
        message_texts = []
        for msg in messages:
            role = "用户" if isinstance(msg, HumanMessage) else "助手" if isinstance(msg, AIMessage) else "其他"
            content = msg.content if hasattr(msg, 'content') else str(msg)
            message_texts.append(f"{role}: {content}")

        system_prompt = """你是一个对话摘要助手。
你的任务是将一段对话压缩成简洁的摘要，保留关键信息。

要求：
1. 提取对话中的核心话题和结论
2. 记录用户的关键请求和偏好
3. 保留重要的事实信息（如搜索的关键词、分析的对象等）
4. 简洁明了，不超过 200 字
5. 使用中文
"""
        llm = _get_llm()
        response = await llm.ainvoke([
            SystemMessage(content=system_prompt),
            HumanMessage(content=f"请摘要以下对话：\n\n{' '.join(message_texts)}")
        ])
        return response.content.strip()

    def get_effective_messages(self, messages: List[BaseMessage]) -> List[BaseMessage]:
        """
        获取有效的消息列表（用于传入 Agent）

        如果已有摘要消息，返回摘要 + 最近的 N 条消息
        如果没有摘要，返回最近的 N 条消息
        """
        summary_msg = None
        non_system_msgs = []

        for msg in messages:
            if isinstance(msg, SystemMessage) and self.summary_prefix in msg.content:
                summary_msg = msg
            else:
                non_system_msgs.append(msg)

        recent_messages = non_system_msgs[-self.max_messages:]
        return [summary_msg] + recent_messages if summary_msg else recent_messages


# 全局记忆管理器实例
_memory_manager: Optional[SummarizingMemory] = None


def get_memory_manager() -> SummarizingMemory:
    """获取记忆管理器实例（单例）"""
    global _memory_manager
    if _memory_manager is None:
        max_messages = int(os.getenv("MEMORY_MAX_MESSAGES", "20"))
        compress_count = int(os.getenv("MEMORY_COMPRESS_COUNT", "5"))
        _memory_manager = SummarizingMemory(
            max_messages=max_messages,
            compress_count=compress_count
        )
    return _memory_manager


async def compress_history_if_needed(
    messages: List[BaseMessage],
    force: bool = False
) -> Tuple[List[BaseMessage], Optional[str]]:
    """
    检查并压缩历史消息

    Args:
        messages: 当前消息列表
        force: 是否强制压缩

    Returns:
        (压缩后的消息列表，生成的摘要（如果有）)
    """
    manager = get_memory_manager()
    if force or manager.should_compress(messages):
        return await manager.compress_messages(messages)
    return messages, None


def truncate_messages(
    messages: List[BaseMessage],
    max_count: int = 20
) -> List[BaseMessage]:
    """
    截断消息列表，保留最近的 N 条和摘要

    Args:
        messages: 原始消息列表
        max_count: 最大消息数

    Returns:
        截断后的消息列表
    """
    manager = SummarizingMemory(max_messages=max_count)
    return manager.get_effective_messages(messages)
