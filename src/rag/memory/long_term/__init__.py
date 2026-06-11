"""
长期记忆模块 - 存储与编码

提供：
- LongTermMemoryStore: 长期记忆三存储（PostgreSQL + Milvus + Markdown文件降级）
- MarkdownFileMemoryStore: 本地 Markdown 文件降级存储
- MemoryEncoder: 从交互中自动提取记忆
- MemoryLifecycleManager: 记忆生命周期管理（提升、整合、遗忘）

快速使用:
    from src.rag.memory.long_term import LongTermMemoryStore, MemoryEncoder

    store = LongTermMemoryStore()
    await store.save_memory(entry)

    encoder = MemoryEncoder()
    memories = await encoder.encode_from_session(session, agent_id="my_agent")

    lifecycle = MemoryLifecycleManager()
    await lifecycle.promote_from_session(session, agent_id="my_agent")
    await lifecycle.consolidate(agent_id="my_agent")
    await lifecycle.forget(agent_id="my_agent")
"""

from src.rag.memory.long_term.memory_store import LongTermMemoryStore
from src.rag.memory.long_term.markdown_file_store import MarkdownFileMemoryStore
from src.rag.memory.long_term.memory_encoder import MemoryEncoder
from src.rag.memory.long_term.memory_lifecycle import MemoryLifecycleManager

__all__ = [
    "LongTermMemoryStore",
    "MarkdownFileMemoryStore",
    "MemoryEncoder",
    "MemoryLifecycleManager",
]
