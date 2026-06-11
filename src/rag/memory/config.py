"""
记忆模块配置管理

从全局 RAGConfig 中读取 memory 节配置，提供便捷属性访问。
"""

from typing import Any, Optional
from src.rag.config import get_rag_config, RAGConfig


class MemoryConfig:
    """记忆模块配置"""

    def __init__(self, config: Optional[RAGConfig] = None):
        self._config = config or get_rag_config()

    # ==================== 全局 ====================
    @property
    def enabled(self) -> bool:
        return self._config.get("memory.enabled", True)

    # ==================== LLM 配置 ====================
    @property
    def llm_api_key(self) -> str:
        return self._config.get("memory.llm.api_key", "")

    @property
    def llm_api_base(self) -> str:
        return self._config.get("memory.llm.api_base", "")

    @property
    def llm_model_name(self) -> str:
        return self._config.get("memory.llm.model_name", "qwen-plus")

    @property
    def llm_temperature(self) -> float:
        return self._config.get("memory.llm.temperature", 0.3)

    @property
    def llm_timeout(self) -> int:
        return self._config.get("memory.llm.timeout", 30)

    # ==================== 短期记忆 ====================
    @property
    def short_term_max_messages(self) -> int:
        return self._config.get("memory.short_term.max_messages", 50)

    @property
    def short_term_max_tokens(self) -> int:
        return self._config.get("memory.short_term.max_tokens", 8000)

    @property
    def short_term_compression_threshold(self) -> float:
        return self._config.get("memory.short_term.compression_threshold", 0.8)

    @property
    def short_term_session_ttl(self) -> int:
        return self._config.get("memory.short_term.session_ttl", 3600)

    @property
    def short_term_compression_strategy(self) -> str:
        return self._config.get("memory.short_term.compression_strategy", "hybrid")

    # ==================== 长期记忆 ====================
    @property
    def long_term_collection_prefix(self) -> str:
        return self._config.get("memory.long_term.collection_prefix", "memory_")

    @property
    def long_term_importance_threshold(self) -> float:
        return self._config.get("memory.long_term.importance_threshold", 0.3)

    @property
    def long_term_consolidation_interval(self) -> int:
        return self._config.get("memory.long_term.consolidation_interval", 86400)

    @property
    def long_term_file_fallback_enabled(self) -> bool:
        return self._config.get("memory.long_term.file_fallback.enabled", True)

    @property
    def long_term_file_fallback_storage_dir(self) -> str:
        return self._config.get("memory.long_term.file_fallback.storage_dir", "data/memory_files")

    @property
    def forgetting_strategy(self) -> str:
        return self._config.get("memory.long_term.forgetting.strategy", "importance_time_decay")

    @property
    def forgetting_max_age_days(self) -> int:
        return self._config.get("memory.long_term.forgetting.max_age_days", 90)

    @property
    def forgetting_min_importance(self) -> float:
        return self._config.get("memory.long_term.forgetting.min_importance", 0.1)

    @property
    def forgetting_decay_rate(self) -> float:
        return self._config.get("memory.long_term.forgetting.decay_rate", 0.01)

    # ==================== 检索融合 ====================
    @property
    def retrieval_memory_weight(self) -> float:
        return self._config.get("memory.retrieval.memory_weight", 0.3)

    @property
    def retrieval_kb_weight(self) -> float:
        return self._config.get("memory.retrieval.kb_weight", 0.7)

    @property
    def retrieval_fusion_strategy(self) -> str:
        return self._config.get("memory.retrieval.fusion_strategy", "rrf")

    @property
    def retrieval_time_decay_enabled(self) -> bool:
        return self._config.get("memory.retrieval.time_decay_enabled", True)

    # ==================== 通用 ====================
    def get(self, key: str, default: Any = None) -> Any:
        return self._config.get(f"memory.{key}", default)


def get_memory_config() -> MemoryConfig:
    """获取记忆模块配置实例"""
    return MemoryConfig()
