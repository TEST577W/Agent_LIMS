"""
高级文本切分器

支持三种切分策略：
1. Parent-Child: 小 chunk 检索 + 大 chunk 提供上下文（推荐）
2. Semantic: 基于语义边界切分
3. Recursive: 递归字符切分

Parent-Child 是目前先进 RAG 系统的标准做法：
- 将文档切分为较大的 parent chunk
- 每个 parent chunk 内再切分为较小的 child chunk
- 检索时用 child chunk 精准匹配，返回对应的 parent chunk 提供完整上下文
"""

import uuid
from dataclasses import dataclass, field
from enum import Enum
from typing import Optional

from loguru import logger

from src.rag.config import get_rag_config


class ChunkType(str, Enum):
    PARENT = "parent"
    CHILD = "child"


@dataclass
class Chunk:
    """文本块"""
    chunk_id: str
    content: str
    chunk_type: ChunkType
    parent_id: Optional[str] = None  # child chunk 关联的 parent chunk ID
    metadata: dict = field(default_factory=dict)
    token_count: int = 0

    def to_dict(self) -> dict:
        return {
            "chunk_id": self.chunk_id,
            "content": self.content,
            "chunk_type": self.chunk_type.value,
            "parent_id": self.parent_id,
            "metadata": self.metadata,
            "token_count": self.token_count,
        }


class Chunker:
    """高级文本切分器"""

    def __init__(self, config=None):
        self.config = config or get_rag_config()
        self.strategy = self.config.get("document_processor.chunker.strategy", "parent_child")
        self.child_chunk_size = self.config.get("document_processor.chunker.child_chunk_size", 256)
        self.child_chunk_overlap = self.config.get("document_processor.chunker.child_chunk_overlap", 50)
        self.parent_chunk_size = self.config.get("document_processor.chunker.parent_chunk_size", 1024)
        self.parent_chunk_overlap = self.config.get("document_processor.chunker.parent_chunk_overlap", 100)

    def chunk(self, text: str, metadata: Optional[dict] = None) -> list[Chunk]:
        """
        对文本进行切分

        Args:
            text: 输入文本
            metadata: 附加元数据

        Returns:
            切分后的 Chunk 列表
        """
        if not text or not text.strip():
            return []

        metadata = metadata or {}

        if self.strategy == "parent_child":
            return self._parent_child_chunk(text, metadata)
        elif self.strategy == "semantic":
            return self._semantic_chunk(text, metadata)
        elif self.strategy == "recursive":
            return self._recursive_chunk(text, metadata)
        else:
            raise ValueError(f"不支持的切分策略: {self.strategy}")

    def _parent_child_chunk(self, text: str, metadata: dict) -> list[Chunk]:
        """
        Parent-Child 切分

        流程：
        1. 先按 parent_chunk_size 切分为大块
        2. 每个大块内部再切为小块
        3. 小块关联父块 ID，检索小块时可以获取父块完整上下文
        """
        chunks = []

        # Step 1: 切分 parent chunks
        parent_texts = self._split_text_recursive(
            text,
            chunk_size=self.parent_chunk_size,
            chunk_overlap=self.parent_chunk_overlap,
            separators=["\n\n", "\n", "。", ".", " ", ""],
        )

        for parent_text in parent_texts:
            if not parent_text.strip():
                continue

            parent_id = str(uuid.uuid4())
            parent_chunk = Chunk(
                chunk_id=parent_id,
                content=parent_text.strip(),
                chunk_type=ChunkType.PARENT,
                parent_id=None,
                metadata={**metadata, "chunk_type": "parent"},
                token_count=self._estimate_tokens(parent_text),
            )
            chunks.append(parent_chunk)

            # Step 2: 每个 parent 内部切分 child chunks
            child_texts = self._split_text_recursive(
                parent_text,
                chunk_size=self.child_chunk_size,
                chunk_overlap=self.child_chunk_overlap,
                separators=["\n", "。", ".", " ", ""],
            )

            for child_text in child_texts:
                if not child_text.strip():
                    continue

                child_chunk = Chunk(
                    chunk_id=str(uuid.uuid4()),
                    content=child_text.strip(),
                    chunk_type=ChunkType.CHILD,
                    parent_id=parent_id,
                    metadata={**metadata, "chunk_type": "child", "parent_id": parent_id},
                    token_count=self._estimate_tokens(child_text),
                )
                chunks.append(child_chunk)

        logger.debug(
            f"Parent-Child 切分完成: {len([c for c in chunks if c.chunk_type == ChunkType.PARENT])} 个 parent, "
            f"{len([c for c in chunks if c.chunk_type == ChunkType.CHILD])} 个 child"
        )
        return chunks

    def _semantic_chunk(self, text: str, metadata: dict) -> list[Chunk]:
        """
        语义切分

        基于语义相似度在文本中寻找自然断点，保持语义完整性。
        使用 embedding 模型计算相邻句子的相似度，在相似度骤降处切分。
        """
        try:
            from langchain_text_splitters import SemanticChunker
            from src.rag.embedding.embedder import Embedder

            embedder = Embedder(self.config)
            breakpoint_type = self.config.get(
                "document_processor.chunker.semantic.breakpoint_threshold_type", "percentile"
            )
            breakpoint_amount = self.config.get(
                "document_processor.chunker.semantic.breakpoint_threshold_amount", 75
            )

            chunker = SemanticChunker(
                embeddings=embedder,
                breakpoint_threshold_type=breakpoint_type,
                breakpoint_threshold_amount=breakpoint_amount,
            )

            documents = chunker.create_documents([text])
            chunks = []
            for doc in documents:
                chunk = Chunk(
                    chunk_id=str(uuid.uuid4()),
                    content=doc.page_content.strip(),
                    chunk_type=ChunkType.PARENT,
                    metadata={**metadata, "chunk_type": "parent", "strategy": "semantic"},
                    token_count=self._estimate_tokens(doc.page_content),
                )
                chunks.append(chunk)

            return chunks

        except ImportError:
            logger.warning("语义切分依赖未安装，回退到递归切分")
            return self._recursive_chunk(text, metadata)

    def _recursive_chunk(self, text: str, metadata: dict) -> list[Chunk]:
        """递归字符切分"""
        separators = self.config.get(
            "document_processor.chunker.recursive_separators",
            ["\n\n", "\n", "。", ".", " ", ""],
        )

        texts = self._split_text_recursive(
            text,
            chunk_size=self.child_chunk_size,
            chunk_overlap=self.child_chunk_overlap,
            separators=separators,
        )

        chunks = []
        for t in texts:
            if not t.strip():
                continue
            chunk = Chunk(
                chunk_id=str(uuid.uuid4()),
                content=t.strip(),
                chunk_type=ChunkType.PARENT,
                metadata={**metadata, "chunk_type": "parent", "strategy": "recursive"},
                token_count=self._estimate_tokens(t),
            )
            chunks.append(chunk)

        return chunks

    # -------------------- 核心切分逻辑 --------------------
    @staticmethod
    def _split_text_recursive(
        text: str,
        chunk_size: int,
        chunk_overlap: int,
        separators: list[str],
    ) -> list[str]:
        """
        递归文本切分

        按分隔符优先级尝试切分，确保每个 chunk 不超过 chunk_size。
        """
        if not text:
            return []

        # 如果文本已经小于 chunk_size，直接返回
        if len(text) <= chunk_size:
            return [text]

        final_chunks = []
        # 找到合适的分隔符
        separator = separators[-1]  # 默认空字符串
        for sep in separators:
            if sep == "":
                separator = sep
                break
            if sep in text:
                separator = sep
                break

        # 按分隔符切分
        if separator:
            splits = text.split(separator)
        else:
            splits = list(text)

        # 合并切分结果到 chunk
        current_chunk: list[str] = []
        current_len = 0

        for split in splits:
            split_len = len(split)
            if not split and separator:
                continue

            # 单个 split 就超过 chunk_size，需要进一步切分
            if split_len > chunk_size:
                # 先保存当前 chunk
                if current_chunk:
                    final_chunks.append(separator.join(current_chunk) if separator else "".join(current_chunk))
                    current_chunk = []
                    current_len = 0

                # 递归切分过长的 split
                remaining_separators = separators[separators.index(separator) + 1:] if separator in separators else [""]
                sub_chunks = Chunker._split_text_recursive(split, chunk_size, chunk_overlap, remaining_separators)
                final_chunks.extend(sub_chunks)
                continue

            # 加入当前 split 后超出 chunk_size
            if current_len + split_len + (len(separator) if current_chunk else 0) > chunk_size:
                if current_chunk:
                    final_chunks.append(separator.join(current_chunk) if separator else "".join(current_chunk))

                # 处理 overlap：保留末尾部分
                overlap_chunks = []
                overlap_len = 0
                for c in reversed(current_chunk):
                    if overlap_len + len(c) + (len(separator) if overlap_chunks else 0) <= chunk_overlap:
                        overlap_chunks.insert(0, c)
                        overlap_len += len(c) + (len(separator) if len(overlap_chunks) > 1 else 0)
                    else:
                        break

                current_chunk = overlap_chunks
                current_len = overlap_len

            current_chunk.append(split)
            current_len += split_len + (len(separator) if len(current_chunk) > 1 else 0)

        # 保存最后一个 chunk
        if current_chunk:
            final_chunks.append(separator.join(current_chunk) if separator else "".join(current_chunk))

        return final_chunks

    @staticmethod
    def _estimate_tokens(text: str) -> int:
        """估算 token 数（中文约 1.5 字符/token，英文约 4 字符/token）"""
        chinese_chars = sum(1 for c in text if "\u4e00" <= c <= "\u9fff")
        other_chars = len(text) - chinese_chars
        return int(chinese_chars / 1.5 + other_chars / 4)
