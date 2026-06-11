"""
Agent 记忆管理 - 数据模型定义

支持三类记忆：情景记忆、语义记忆、程序记忆
支持双层隔离：Agent全局记忆 + 用户专属记忆
"""

import time
import uuid
from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Dict, List, Optional


class MemoryType(Enum):
    """记忆类型"""
    EPISODIC = "episodic"       # 情景记忆：具体交互事件
    SEMANTIC = "semantic"       # 语义记忆：知识和事实
    PROCEDURAL = "procedural"   # 程序记忆：技能和流程


class MemoryScope(Enum):
    """记忆作用域"""
    AGENT_GLOBAL = "agent_global"   # Agent全局记忆
    USER_SPECIFIC = "user_specific" # 用户专属记忆


class MemoryStatus(Enum):
    """记忆状态"""
    ACTIVE = "active"           # 活跃
    CONSOLIDATED = "consolidated"  # 已整合
    ARCHIVED = "archived"       # 已归档


class SessionStatus(Enum):
    """会话状态"""
    ACTIVE = "active"
    ARCHIVED = "archived"
    CLOSED = "closed"


@dataclass
class MemoryEntry:
    """长期记忆条目"""
    memory_id: str = field(default_factory=lambda: str(uuid.uuid4()))
    memory_type: MemoryType = MemoryType.EPISODIC
    scope: MemoryScope = MemoryScope.USER_SPECIFIC
    content: str = ""
    embedding: List[float] = field(default_factory=list)

    # 归属信息
    agent_id: str = ""
    user_id: str = ""
    session_id: str = ""

    # 重要性与访问统计
    importance_score: float = 0.5
    access_count: int = 0
    decay_factor: float = 0.99

    # 时间戳
    created_at: int = field(default_factory=lambda: int(time.time()))
    updated_at: int = field(default_factory=lambda: int(time.time()))
    last_accessed_at: int = field(default_factory=lambda: int(time.time()))

    # 关系与标签
    tags: List[str] = field(default_factory=list)
    related_memory_ids: List[str] = field(default_factory=list)

    # 元数据
    metadata: Dict[str, Any] = field(default_factory=dict)

    # 状态
    status: MemoryStatus = MemoryStatus.ACTIVE


@dataclass
class SessionContext:
    """会话上下文"""
    session_id: str = field(default_factory=lambda: str(uuid.uuid4()))
    agent_id: str = ""
    user_id: str = ""

    # 对话历史
    messages: List[Dict[str, Any]] = field(default_factory=list)

    # 工作状态
    current_task: Optional[str] = None
    temporary_state: Dict[str, Any] = field(default_factory=dict)

    # Token管理
    token_count: int = 0
    max_tokens: int = 8000

    # 时间戳
    created_at: int = field(default_factory=lambda: int(time.time()))
    last_activity_at: int = field(default_factory=lambda: int(time.time()))

    # 状态
    status: SessionStatus = SessionStatus.ACTIVE


@dataclass
class MemorySearchResult:
    """记忆检索结果"""
    memory: MemoryEntry
    relevance_score: float = 0.0
    time_decay_score: float = 1.0
    final_score: float = 0.0
    source: str = "memory"  # memory | knowledge_base
