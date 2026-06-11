"""
对话管理系统

负责管理对话生命周期、上下文窗口和多轮对话上下文保持。
"""

from datetime import datetime
from typing import Any, Dict, List, Optional

from loguru import logger
from pydantic import BaseModel, Field


class ConversationState:
    """对话状态"""
    IDLE = "idle"
    ACTIVE = "active"
    ENDED = "ended"
    PAUSED = "paused"


class SessionInfo(BaseModel):
    """会话信息"""
    session_id: str = Field(..., description="会话ID")
    user_id: str = Field("", description="用户ID")
    agent_id: str = Field("default_agent", description="Agent ID")
    state: str = Field(ConversationState.IDLE, description="会话状态")
    created_at: datetime = Field(default_factory=datetime.now, description="创建时间")
    last_active_at: datetime = Field(default_factory=datetime.now, description="最后活跃时间")
    metadata: Dict[str, Any] = Field(default_factory=dict, description="元数据")


class Message(BaseModel):
    """消息模型"""
    role: str = Field(..., description="角色: user, assistant, system")
    content: str = Field(..., description="消息内容")
    timestamp: datetime = Field(default_factory=datetime.now, description="时间戳")
    metadata: Dict[str, Any] = Field(default_factory=dict, description="元数据")


class ConversationManager:
    """
    对话管理系统
    
    功能：
    1. 管理对话生命周期（创建、激活、暂停、结束）
    2. 管理上下文窗口（智能裁剪历史消息）
    3. 支持多轮对话的上下文保持
    
    使用示例:
        manager = ConversationManager()
        session_id = await manager.create_session(user_id="user1")
        await manager.add_message(session_id, "user", "你好")
        history = await manager.get_history(session_id)
    """
    
    def __init__(self, max_tokens: int = 8192, token_ratio: float = 0.8):
        """
        初始化对话管理器
        
        :param max_tokens: 最大Token限制
        :param token_ratio: 上下文窗口占比（保留多少空间给新消息）
        """
        self._sessions: Dict[str, SessionInfo] = {}
        self._history: Dict[str, List[Message]] = {}
        self._max_tokens = max_tokens
        self._context_tokens = int(max_tokens * token_ratio)
        self._message_token_estimate = 4  # 平均每个中文字符的token估算
    
    async def create_session(self, user_id: str = "", agent_id: str = "default_agent") -> str:
        """
        创建新会话
        
        :param user_id: 用户ID
        :param agent_id: Agent ID
        :return: 会话ID
        """
        import uuid
        session_id = str(uuid.uuid4())
        
        session_info = SessionInfo(
            session_id=session_id,
            user_id=user_id,
            agent_id=agent_id,
            state=ConversationState.ACTIVE,
            created_at=datetime.now(),
            last_active_at=datetime.now(),
        )
        
        self._sessions[session_id] = session_info
        self._history[session_id] = []
        
        logger.info(f"Created session: {session_id} for user: {user_id}")
        return session_id
    
    async def get_session(self, session_id: str) -> Optional[SessionInfo]:
        """
        获取会话信息
        
        :param session_id: 会话ID
        :return: 会话信息
        """
        return self._sessions.get(session_id)
    
    async def update_session(self, session_id: str, **kwargs) -> bool:
        """
        更新会话信息
        
        :param session_id: 会话ID
        :param kwargs: 要更新的字段
        :return: 是否更新成功
        """
        if session_id not in self._sessions:
            logger.warning(f"Session not found: {session_id}")
            return False
        
        session = self._sessions[session_id]
        for key, value in kwargs.items():
            if hasattr(session, key):
                setattr(session, key, value)
        
        session.last_active_at = datetime.now()
        return True
    
    async def end_session(self, session_id: str) -> bool:
        """
        结束会话
        
        :param session_id: 会话ID
        :return: 是否成功结束
        """
        if session_id not in self._sessions:
            logger.warning(f"Session not found: {session_id}")
            return False
        
        session = self._sessions[session_id]
        session.state = ConversationState.ENDED
        session.last_active_at = datetime.now()
        
        logger.info(f"Ended session: {session_id}")
        return True
    
    async def list_sessions(self, user_id: Optional[str] = None) -> List[SessionInfo]:
        """
        列出会话
        
        :param user_id: 用户ID（可选，不传则返回所有）
        :return: 会话列表
        """
        sessions = []
        for session_id, session_info in self._sessions.items():
            if user_id is None or session_info.user_id == user_id:
                sessions.append(session_info)
        
        # 按最后活跃时间排序
        sessions.sort(key=lambda s: s.last_active_at, reverse=True)
        return sessions
    
    async def add_message(self, session_id: str, role: str, content: str, **kwargs) -> bool:
        """
        添加消息到对话历史
        
        :param session_id: 会话ID
        :param role: 角色
        :param content: 消息内容
        :param kwargs: 额外元数据
        :return: 是否添加成功
        """
        if session_id not in self._sessions:
            logger.warning(f"Session not found: {session_id}")
            return False
        
        message = Message(
            role=role,
            content=content,
            timestamp=datetime.now(),
            metadata=kwargs,
        )
        
        self._history[session_id].append(message)
        
        # 更新会话活跃时间
        self._sessions[session_id].last_active_at = datetime.now()
        
        # 智能裁剪历史
        await self._trim_history(session_id)
        
        logger.debug(f"Added message to session {session_id}: {role} - {content[:50]}...")
        return True
    
    async def get_history(self, session_id: str) -> List[Dict[str, Any]]:
        """
        获取对话历史
        
        :param session_id: 会话ID
        :return: 消息列表（格式化为字典）
        """
        if session_id not in self._history:
            return []
        
        return [
            {
                "role": msg.role,
                "content": msg.content,
                "timestamp": msg.timestamp.isoformat(),
                "metadata": msg.metadata,
            }
            for msg in self._history[session_id]
        ]
    
    async def clear_history(self, session_id: str) -> bool:
        """
        清空对话历史
        
        :param session_id: 会话ID
        :return: 是否清空成功
        """
        if session_id not in self._history:
            logger.warning(f"Session not found: {session_id}")
            return False
        
        self._history[session_id] = []
        self._sessions[session_id].last_active_at = datetime.now()
        
        logger.info(f"Cleared history for session: {session_id}")
        return True
    
    async def get_history_for_llm(self, session_id: str) -> List[Dict[str, str]]:
        """
        获取适合LLM输入的对话历史格式
        
        :param session_id: 会话ID
        :return: 消息列表（仅包含role和content）
        """
        history = await self.get_history(session_id)
        return [{"role": msg["role"], "content": msg["content"]} for msg in history]
    
    async def _trim_history(self, session_id: str) -> None:
        """
        智能裁剪对话历史，确保不超过Token限制
        
        :param session_id: 会话ID
        """
        if session_id not in self._history:
            return
        
        messages = self._history[session_id]
        if len(messages) == 0:
            return
        
        # 估算当前Token数
        total_tokens = sum(
            len(msg.content) * self._message_token_estimate for msg in messages
        )
        
        # 如果超过限制，从最早的消息开始删除（保留系统消息）
        while total_tokens > self._context_tokens and len(messages) > 1:
            # 优先删除非系统消息
            for i, msg in enumerate(messages):
                if msg.role != "system":
                    removed_msg = messages.pop(i)
                    total_tokens -= len(removed_msg.content) * self._message_token_estimate
                    logger.debug(f"Trimmed message from session {session_id}: {removed_msg.role}")
                    break
        
        # 更新历史
        self._history[session_id] = messages
    
    async def estimate_tokens(self, session_id: str) -> int:
        """
        估算会话历史的Token数
        
        :param session_id: 会话ID
        :return: Token数估算值
        """
        if session_id not in self._history:
            return 0
        
        return sum(
            len(msg.content) * self._message_token_estimate 
            for msg in self._history[session_id]
        )


# ==================== 全局单例 ====================

_global_conversation_manager: Optional[ConversationManager] = None


def get_conversation_manager() -> ConversationManager:
    """获取全局对话管理器实例"""
    global _global_conversation_manager
    if _global_conversation_manager is None:
        _global_conversation_manager = ConversationManager()
    return _global_conversation_manager
