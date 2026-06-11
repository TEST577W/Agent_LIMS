"""
Embedding 模型管理

支持两种模式：
1. 本地模型: 使用 sentence-transformers 加载本地模型（默认 BAAI/bge-large-zh-v1.5）
2. OpenAI 兼容接口: 调用远程 API（支持 OpenAI、Azure、以及各类国产大模型接口）

统一接口设计，可随时切换模型而无需修改调用方代码。
"""

import asyncio
import hashlib

import numpy as np
from loguru import logger

from src.rag.config import get_rag_config


class Embedder:
    """Embedding 模型封装"""

    def __init__(self, config=None):
        self.config = config or get_rag_config()
        self.model_name = self.config.get("embedding.model_name", "BAAI/bge-large-zh-v1.5")
        self.dimension = self.config.get("embedding.dimension", 1024)
        self.device = self.config.get("embedding.device", "cuda")
        self.batch_size = self.config.get("embedding.batch_size", 32)
        self.normalize = self.config.get("embedding.normalize", True)

        # OpenAI 兼容接口配置
        self._openai_api_key = self.config.get("embedding.openai_compatible.api_key", "")
        self._openai_api_base = self.config.get("embedding.openai_compatible.api_base", "")
        self._openai_model = self.config.get("embedding.openai_compatible.model_name", "")
        self._openai_timeout = self.config.get("embedding.openai_compatible.timeout", 30)

        # 懒加载模型
        self._model = None
        self._mode = self._determine_mode()

    def _determine_mode(self) -> str:
        """判断使用本地模型还是远程 API

        优先使用配置中的 mode 字段，若未配置则自动判断：
        - 若 openai_compatible.api_key 和 model_name 都有值，使用 openai 模式
        - 否则使用 local 模式
        """
        explicit_mode = self.config.get("embedding.mode", "")
        if explicit_mode == "openai_compatible":
            return "openai"
        elif explicit_mode == "local":
            return "local"
        # 未显式指定 mode 时，自动判断
        if self._openai_api_key and self._openai_model:
            return "openai"
        return "local"

    def _load_local_model(self):
        """懒加载本地模型"""
        if self._model is not None:
            return

        logger.info(f"正在加载本地 Embedding 模型: {self.model_name} (device={self.device})")
        from sentence_transformers import SentenceTransformer

        self._model = SentenceTransformer(
            self.model_name,
            device=self.device,
        )
        # 更新实际维度
        actual_dim = self._model.get_sentence_embedding_dimension()
        if actual_dim != self.dimension:
            logger.warning(f"配置维度 {self.dimension} 与模型实际维度 {actual_dim} 不一致，以模型实际维度为准")
            self.dimension = actual_dim

        logger.info(f"Embedding 模型加载完成: dimension={self.dimension}")

    def preload(self) -> bool:
        """
        预加载本地模型（同步）
        
        Returns:
            bool: 是否成功预加载
        """
        if self._mode != "local":
            logger.debug("非本地模式，跳过 Embedding 模型预加载")
            return True
            
        try:
            self._load_local_model()
            return self._model is not None
        except Exception as e:
            logger.error(f"Embedding 模型预加载失败: {e}")
            return False

    async def async_preload(self) -> bool:
        """
        预加载本地模型（异步）
        
        Returns:
            bool: 是否成功预加载
        """
        return await asyncio.to_thread(self.preload)

    def embed_query(self, text: str) -> list[float]:
        """
        对单条查询文本进行 embedding

        Args:
            text: 查询文本

        Returns:
            embedding 向量
        """
        return self.embed_texts([text])[0]

    def embed_texts(self, texts: list[str]) -> list[list[float]]:
        """
        对多条文本进行 embedding

        Args:
            texts: 文本列表

        Returns:
            embedding 向量列表
        """
        if not texts:
            return []

        if self._mode == "openai":
            return self._embed_openai(texts)
        else:
            return self._embed_local(texts)

    def _embed_local(self, texts: list[str]) -> list[list[float]]:
        """使用本地模型进行 embedding"""
        self._load_local_model()

        all_embeddings = []
        # 分批处理
        for i in range(0, len(texts), self.batch_size):
            batch = texts[i : i + self.batch_size]
            embeddings = self._model.encode(
                batch,
                normalize_embeddings=self.normalize,
                show_progress_bar=False,
            )
            all_embeddings.extend(embeddings.tolist())

        return all_embeddings

    def _embed_openai(self, texts: list[str]) -> list[list[float]]:
        """使用 OpenAI 兼容接口进行 embedding"""
        from openai import OpenAI

        client = OpenAI(
            api_key=self._openai_api_key,
            base_url=self._openai_api_base or None,
            timeout=self._openai_timeout,
        )

        all_embeddings = []
        api_batch_size = min(self.batch_size, 10)
        for i in range(0, len(texts), api_batch_size):
            batch = texts[i : i + api_batch_size]
            response = client.embeddings.create(
                model=self._openai_model,
                input=batch,
                timeout=self._openai_timeout,
            )
            batch_embeddings = [item.embedding for item in response.data]
            all_embeddings.extend(batch_embeddings)

        return all_embeddings

    async def aembed_query(self, text: str) -> list[float]:
        """异步版本的 embed_query，使用线程池避免阻塞事件循环"""
        return await asyncio.to_thread(self.embed_query, text)

    async def aembed_texts(self, texts: list[str]) -> list[list[float]]:
        """异步版本的 embed_texts，使用线程池避免阻塞事件循环"""
        return await asyncio.to_thread(self.embed_texts, texts)

    @staticmethod
    def compute_similarity(embedding1: list[float], embedding2: list[float]) -> float:
        """计算两个向量的余弦相似度"""
        a = np.array(embedding1)
        b = np.array(embedding2)
        norm_a = np.linalg.norm(a)
        norm_b = np.linalg.norm(b)
        if norm_a == 0 or norm_b == 0:
            return 0.0
        return float(np.dot(a, b) / (norm_a * norm_b))

    @staticmethod
    def compute_hash(text: str) -> str:
        """计算文本的哈希值（用于缓存键）"""
        return hashlib.md5(text.encode("utf-8")).hexdigest()

    @property
    def mode(self) -> str:
        return self._mode

    def __repr__(self) -> str:
        return f"Embedder(model={self.model_name}, mode={self._mode}, dim={self.dimension})"
