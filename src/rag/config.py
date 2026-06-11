"""
RAG 模块配置加载器

支持从 YAML 文件加载配置，支持环境变量覆盖，支持运行时热更新。
"""

import os
import copy
from pathlib import Path
from typing import Any, Dict, Optional

import yaml
from dotenv import load_dotenv
from loguru import logger


load_dotenv(Path(__file__).resolve().parent.parent.parent.parent / ".env")


class RAGConfig:
    """RAG 全局配置管理（单例模式）"""

    _STRING_ENV_KEYS = {
        "user",
        "password",
        "api_key",
        "api_base",
        "model_name",
        "host",
        "database",
        "db_name",
        "local_path",
        "uri",
    }

    _instance: Optional["RAGConfig"] = None

    def __new__(cls, *args, **kwargs):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            cls._instance._config = {}  # 每个实例独立的配置字典
            cls._instance._init_failed = False
        return cls._instance

    def __init__(self, config_path: Optional[str] = None):
        # 如果配置为空或之前初始化失败，尝试重新初始化
        if not self._config or self._init_failed:
            if config_path is None:
                config_path = os.getenv(
                    "RAG_CONFIG_PATH",
                    str(Path(__file__).resolve().parent.parent.parent / "config" / "rag_config.yaml"),
                )
            try:
                self.load(config_path)
                self._init_failed = False
            except Exception as e:
                self._init_failed = True
                logger.error(f"配置初始化失败: {e}")
                raise

    # -------------------- 加载 --------------------
    def load(self, config_path: str) -> None:
        """从 YAML 文件加载配置"""
        path = Path(config_path)
        if not path.exists():
            raise FileNotFoundError(f"配置文件不存在: {config_path}")

        with open(path, "r", encoding="utf-8") as f:
            raw = yaml.safe_load(f)

        if not isinstance(raw, dict):
            raise ValueError("配置文件格式错误：根节点必须为字典")

        # 用环境变量覆盖（RAG_ 前缀，双下划线表示层级）
        self._config = self._override_from_env(raw)
        logger.info(f"RAG 配置已加载: {config_path}")

    def reload(self, config_path: Optional[str] = None) -> None:
        """重新加载配置（热更新）"""
        path = config_path or self._config.get("_source_path", "")
        if path:
            self.load(path)
            logger.info("RAG 配置已热更新")

    # -------------------- 访问 --------------------
    def get(self, key: str, default: Any = None) -> Any:
        """
        点分路径访问配置
        例: config.get("embedding.model_name")
        """
        keys = key.split(".")
        value = self._config
        for k in keys:
            if isinstance(value, dict) and k in value:
                value = value[k]
            else:
                return default
        return value

    def set(self, key: str, value: Any) -> None:
        """运行时修改单个配置项（不持久化）"""
        keys = key.split(".")
        cfg = self._config
        for k in keys[:-1]:
            cfg = cfg.setdefault(k, {})
        cfg[keys[-1]] = value

    @property
    def raw(self) -> Dict[str, Any]:
        """返回配置的深拷贝"""
        return copy.deepcopy(self._config)

    # -------------------- 便捷属性 --------------------
    @property
    def chunker_strategy(self) -> str:
        return self.get("document_processor.chunker.strategy", "parent_child")

    @property
    def child_chunk_size(self) -> int:
        return self.get("document_processor.chunker.child_chunk_size", 256)

    @property
    def parent_chunk_size(self) -> int:
        return self.get("document_processor.chunker.parent_chunk_size", 1024)

    @property
    def embedding_model_name(self) -> str:
        return self.get("embedding.model_name", "BAAI/bge-large-zh-v1.5")

    @property
    def embedding_dimension(self) -> int:
        return self.get("embedding.dimension", 1024)

    @property
    def vector_top_k(self) -> int:
        return self.get("retriever.vector_top_k", 20)

    @property
    def reranker_enabled(self) -> bool:
        return self.get("retriever.reranker.enabled", True)

    @property
    def reranker_top_n(self) -> int:
        return self.get("retriever.reranker.top_n", 5)

    @property
    def permission_enabled(self) -> bool:
        return self.get("permission.enabled", True)

    @property
    def embedding_mode(self) -> str:
        """Embedding 模式: 'local' 或 'openai_compatible'"""
        return self.get("embedding.mode", "local")

    @property
    def embedding_openai_api_key(self) -> str:
        return self.get("embedding.openai_compatible.api_key", "")

    @property
    def embedding_openai_api_base(self) -> str:
        return self.get("embedding.openai_compatible.api_base", "")

    @property
    def embedding_openai_model_name(self) -> str:
        return self.get("embedding.openai_compatible.model_name", "")

    @property
    def reranker_model(self) -> str:
        return self.get("retriever.reranker.model", "bge_reranker")

    @property
    def reranker_third_party_api_key(self) -> str:
        return self.get("retriever.reranker.third_party_api.api_key", "")

    @property
    def reranker_third_party_api_base(self) -> str:
        return self.get("retriever.reranker.third_party_api.api_base", "")

    @property
    def reranker_third_party_model_name(self) -> str:
        return self.get("retriever.reranker.third_party_api.model_name", "")

    # -------------------- 内部方法 --------------------
    def _override_from_env(self, config: Dict[str, Any]) -> Dict[str, Any]:
        """
        用环境变量覆盖配置
        规则: RAG_EMBEDDING__MODEL_NAME=xxx → embedding.model_name=xxx
        双下划线 __ 表示层级分隔，单下划线 _ 保持不变
        """
        prefix = "RAG_"
        for env_key, env_value in os.environ.items():
            if not env_key.startswith(prefix):
                continue
            # RAG_EMBEDDING__MODEL_NAME → embedding.model_name
            key_path = env_key[len(prefix):].lower()
            parts = key_path.split("__")

            # 设置到配置字典中
            cfg = config
            for part in parts[:-1]:
                cfg = cfg.setdefault(part, {})
            cfg[parts[-1]] = self._cast_env_value(env_value, parts)
            logger.debug(f"环境变量覆盖配置: {env_key} -> {'.'.join(parts)} = {env_value}")

        return config

    @staticmethod
    def _cast_env_value(value: str, key_path: Optional[list[str]] = None) -> Any:
        """将环境变量字符串转为合适的类型"""
        final_key = key_path[-1] if key_path else ""
        if final_key in RAGConfig._STRING_ENV_KEYS:
            return value

        if value.lower() in ("true", "yes", "1"):
            return True
        if value.lower() in ("false", "no", "0"):
            return False
        try:
            return int(value)
        except ValueError:
            pass
        try:
            return float(value)
        except ValueError:
            pass
        return value

    @classmethod
    def reset(cls) -> None:
        """重置单例（仅用于测试）"""
        if cls._instance is not None:
            cls._instance._config = {}
            cls._instance._init_failed = False
        cls._instance = None


def get_rag_config() -> RAGConfig:
    """获取全局 RAG 配置实例"""
    return RAGConfig()
