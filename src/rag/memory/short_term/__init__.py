"""
短期记忆模块 - 会话管理与上下文压缩

提供 Agent 与用户交互的会话生命周期管理及上下文压缩能力：
- SessionManager: 会话创建/获取/关闭，消息管理，Token 追踪
- ContextCompressor: 混合压缩策略（规则截断 + LLM 摘要）

快速使用:
    from src.rag.memory.short_term import SessionManager, ContextCompressor

    manager = SessionManager()
    session = await manager.create_session(agent_id="agent-1", user_id="user-1")
    session = await manager.add_message(session.session_id, "user", "你好")
"""

from src.rag.memory.short_term.session_manager import SessionManager
from src.rag.memory.short_term.context_compressor import ContextCompressor

__all__ = [
    "SessionManager",
    "ContextCompressor",
]
