"""
知识库共享数据模型。

避免管理器与持久化层之间的循环导入。
"""

from dataclasses import dataclass, field
from enum import Enum


class KnowledgeBaseStatus(str, Enum):
    ACTIVE = "active"
    INACTIVE = "inactive"
    BUILDING = "building"
    ERROR = "error"


class DocumentStatus(str, Enum):
    PENDING = "pending"
    PROCESSING = "processing"
    COMPLETED = "completed"
    FAILED = "failed"


@dataclass
class KnowledgeBase:
    """知识库元数据"""

    kb_id: str
    name: str
    description: str = ""
    status: KnowledgeBaseStatus = KnowledgeBaseStatus.ACTIVE
    is_public: bool = False
    doc_count: int = 0
    chunk_count: int = 0
    created_at: int = 0
    updated_at: int = 0
    metadata: dict = field(default_factory=dict)


@dataclass
class Document:
    """文档元数据"""

    doc_id: str
    kb_id: str
    filename: str
    source_path: str
    markdown_path: str = ""
    status: DocumentStatus = DocumentStatus.PENDING
    page_count: int = 0
    chunk_count: int = 0
    file_hash: str = ""
    created_at: int = 0
    updated_at: int = 0
    metadata: dict = field(default_factory=dict)