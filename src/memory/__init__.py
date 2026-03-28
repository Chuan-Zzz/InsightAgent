# -*- coding: utf-8 -*-
"""
记忆模块 - 统一长期记忆和短期记忆管理
"""
from .long_term_memory import (
    LongTermMemory,
    get_long_term_memory,
    init_long_term_memory
)
from .short_term_memory import (
    SummarizingMemory,
    get_memory_manager,
    compress_history_if_needed,
    truncate_messages
)

__all__ = [
    # 长期记忆
    "LongTermMemory",
    "get_long_term_memory",
    "init_long_term_memory",
    # 短期记忆
    "SummarizingMemory",
    "get_memory_manager",
    "compress_history_if_needed",
    "truncate_messages",
]
