"""
重排序模块

支持多种重排序模型：
- bge_reranker: 本地 Cross-Encoder 模型（默认 BAAI/bge-reranker-large）
- cohere: Cohere Rerank API
- jina: Jina Reranker API
- third_party_api: 第三方兼容 API

重排序是先进 RAG 系统的关键组件，在检索阶段获取较多候选结果后，
通过更精确的模型重新排序，提升最终结果的相关性。

支持自动降级机制：当首选模型加载失败时，自动尝试候选方案。
"""

import time
import threading
from abc import ABC, abstractmethod
from typing import Optional, List, Dict

from loguru import logger

from src.rag.config import get_rag_config


class BaseReranker(ABC):
    """重排序基类"""

    @abstractmethod
    def rerank(
        self,
        query: str,
        documents: list[dict],
        top_n: int = 5,
    ) -> list[dict]:
        """
        对检索结果进行重排序

        Args:
            query: 查询文本
            documents: 检索结果列表，每个元素需包含 "content" 和 "score" 字段
            top_n: 返回前 N 个结果

        Returns:
            重排序后的结果列表
        """
        ...


class BGEReranker(BaseReranker):
    """BGE Cross-Encoder 重排序器"""

    def __init__(self, model_name: str = "BAAI/bge-reranker-large", device: str = "cuda"):
        self.model_name = model_name
        self.device = device
        self._model = None

    def _load_model(self):
        if self._model is not None:
            return
        from sentence_transformers import CrossEncoder
        logger.info(f"加载 BGE Reranker 模型: {self.model_name}")
        self._model = CrossEncoder(self.model_name, device=self.device)

    def preload(self) -> bool:
        """
        预加载模型（同步）
        
        Returns:
            bool: 是否成功预加载
        """
        try:
            self._load_model()
            return self._model is not None
        except Exception as e:
            logger.error(f"BGE Reranker 预加载失败: {e}")
            return False

    def rerank(self, query: str, documents: list[dict], top_n: int = 5) -> list[dict]:
        self._load_model()

        if not documents:
            return []

        # 构造 Cross-Encoder 输入
        pairs = [[query, doc["content"]] for doc in documents]
        scores = self._model.predict(pairs)

        # 按分数排序
        scored_docs = list(zip(documents, scores.tolist()))
        scored_docs.sort(key=lambda x: x[1], reverse=True)

        # 返回 top_n
        results = []
        for doc, score in scored_docs[:top_n]:
            result = dict(doc)
            result["rerank_score"] = score
            result["original_score"] = doc.get("score", 0)
            result["score"] = score  # 更新为重排序分数
            results.append(result)

        return results


class CohereReranker(BaseReranker):
    """Cohere Rerank API 重排序器"""

    def __init__(self, api_key: str, model_name: str = "rerank-multilingual-v3.0"):
        self.api_key = api_key
        self.model_name = model_name

    def rerank(self, query: str, documents: list[dict], top_n: int = 5) -> list[dict]:
        import cohere

        client = cohere.Client(self.api_key)
        docs_text = [doc["content"] for doc in documents]

        response = client.rerank(
            model=self.model_name,
            query=query,
            documents=docs_text,
            top_n=min(top_n, len(documents)),
        )

        results = []
        for r in response.results:
            doc = dict(documents[r.index])
            doc["rerank_score"] = r.relevance_score
            doc["original_score"] = doc.get("score", 0)
            doc["score"] = r.relevance_score
            results.append(doc)

        return results


class JinaReranker(BaseReranker):
    """Jina Reranker API 重排序器"""

    def __init__(self, api_key: str, model_name: str = "jina-reranker-v2-base-multilingual"):
        self.api_key = api_key
        self.model_name = model_name

    def rerank(self, query: str, documents: list[dict], top_n: int = 5) -> list[dict]:
        import httpx

        url = "https://api.jina.ai/v1/rerank"
        headers = {
            "Content-Type": "application/json",
            "Authorization": f"Bearer {self.api_key}",
        }
        data = {
            "model": self.model_name,
            "query": query,
            "documents": [doc["content"] for doc in documents],
            "top_n": min(top_n, len(documents)),
        }

        response = httpx.post(url, json=data, headers=headers, timeout=30)
        result = response.json()

        results = []
        for r in result.get("results", []):
            doc = dict(documents[r["index"]])
            doc["rerank_score"] = r["relevance_score"]
            doc["original_score"] = doc.get("score", 0)
            doc["score"] = r["relevance_score"]
            results.append(doc)

        return results


class ThirdPartyAPIReranker(BaseReranker):
    """第三方 API 兼容重排序器

    支持任何兼容 Jina/Cohere rerank API 格式的第三方重排序服务。
    只需配置 api_key、api_base（服务地址）和 model_name 即可接入。

    请求格式（兼容 Jina/Cohere rerank API）:
        POST {api_base}
        Headers: Authorization: Bearer {api_key}
        Body: {"model": model_name, "query": ..., "documents": [...], "top_n": N}
        Response: {"results": [{"index": 0, "relevance_score": 0.95}, ...]}
    """

    def __init__(
        self,
        api_key: str,
        api_base: str,
        model_name: str = "",
        timeout: int = 30,
    ):
        self.api_key = api_key
        self.api_base = api_base
        self.model_name = model_name
        self.timeout = timeout

    def rerank(self, query: str, documents: list[dict], top_n: int = 5) -> list[dict]:
        import httpx

        if not documents:
            return []

        if not self.api_base:
            logger.error("第三方重排序 API 未配置 api_base，无法调用")
            return documents[:top_n]

        headers = {
            "Content-Type": "application/json",
            "Authorization": f"Bearer {self.api_key}",
        }

        payload = {
            "query": query,
            "documents": [doc["content"] for doc in documents],
            "top_n": min(top_n, len(documents)),
        }
        # 如果配置了 model_name，添加到请求体中
        if self.model_name:
            payload["model"] = self.model_name

        try:
            response = httpx.post(
                self.api_base,
                json=payload,
                headers=headers,
                timeout=self.timeout,
            )
            response.raise_for_status()
            result = response.json()
        except httpx.HTTPStatusError as e:
            logger.error(
                f"第三方重排序 API 请求失败 (status={e.response.status_code}): {e.response.text}"
            )
            return documents[:top_n]
        except httpx.RequestError as e:
            logger.error(f"第三方重排序 API 请求异常: {e}")
            return documents[:top_n]

        # 解析响应：兼容两种常见格式
        # 格式1: {"results": [{"index": 0, "relevance_score": 0.95}, ...]}
        # 格式2: {"results": [{"index": 0, "score": 0.95}, ...]}
        raw_results = result.get("results", [])
        if not raw_results:
            logger.warning("第三方重排序 API 返回空结果")
            return documents[:top_n]

        results = []
        for r in raw_results:
            idx = r.get("index", 0)
            # 兼容 relevance_score 和 score 两种字段名
            score = r.get("relevance_score", r.get("score", 0.0))
            if idx < len(documents):
                doc = dict(documents[idx])
                doc["rerank_score"] = score
                doc["original_score"] = doc.get("score", 0)
                doc["score"] = score
                results.append(doc)

        return results


def _create_reranker_by_type(model_type: str, config: Dict) -> Optional[BaseReranker]:
    """
    根据模型类型创建重排序器实例

    Args:
        model_type: 模型类型（bge_reranker, cohere, jina, third_party_api）
        config: RAG 配置

    Returns:
        重排序器实例，如果创建失败返回 None
    """
    try:
        if model_type == "bge_reranker":
            return BGEReranker(
                model_name=config.get("retriever.reranker.model_name", "BAAI/bge-reranker-large"),
                device=config.get("retriever.reranker.device", "cuda"),
            )
        elif model_type == "cohere":
            api_key = config.get("retriever.reranker.cohere.api_key", "")
            if not api_key:
                logger.warning("Cohere API key 未配置")
                return None
            return CohereReranker(
                api_key=api_key,
                model_name=config.get("retriever.reranker.cohere.model_name", "rerank-multilingual-v3.0"),
            )
        elif model_type == "jina":
            api_key = config.get("retriever.reranker.jina.api_key", "")
            if not api_key:
                logger.warning("Jina API key 未配置")
                return None
            return JinaReranker(
                api_key=api_key,
                model_name=config.get("retriever.reranker.jina.model_name", "jina-reranker-v2-base-multilingual"),
            )
        elif model_type == "third_party_api":
            api_key = config.get("retriever.reranker.third_party_api.api_key", "")
            api_base = config.get("retriever.reranker.third_party_api.api_base", "")
            model_name = config.get("retriever.reranker.third_party_api.model_name", "")
            timeout = config.get("retriever.reranker.third_party_api.timeout", 30)

            if not api_key or not api_base:
                logger.warning("第三方 API 重排序器配置不完整")
                return None

            return ThirdPartyAPIReranker(
                api_key=api_key,
                api_base=api_base,
                model_name=model_name,
                timeout=timeout,
            )
        else:
            logger.warning(f"未知的重排序模型类型: {model_type}")
            return None
    except Exception as e:
        logger.error(f"创建 {model_type} 重排序器失败: {e}")
        return None


def _test_reranker(
    reranker: BaseReranker,
    model_type: str,
    timeout: int = 60
) -> bool:
    """
    测试重排序器是否能正常工作（主要用于本地模型加载测试）

    Args:
        reranker: 重排序器实例
        model_type: 模型类型
        timeout: 超时时间（秒）

    Returns:
        bool: 是否测试通过
    """
    # 对于本地模型，测试预加载
    if model_type == "bge_reranker" and hasattr(reranker, "preload"):
        logger.info(f"开始测试 {model_type} 模型加载（超时 {timeout} 秒）")
        
        result = [False]
        exception = [None]
        
        def preload_with_timeout():
            try:
                result[0] = reranker.preload()
            except Exception as e:
                exception[0] = e
                result[0] = False
        
        # 使用线程进行超时控制
        thread = threading.Thread(target=preload_with_timeout)
        thread.start()
        thread.join(timeout=timeout)
        
        if thread.is_alive():
            logger.error(f"{model_type} 模型加载超时（超过 {timeout} 秒）")
            return False
        
        if exception[0]:
            logger.error(f"{model_type} 模型加载异常: {exception[0]}")
            return False
        
        if not result[0]:
            logger.error(f"{model_type} 模型加载失败")
            return False
        
        logger.info(f"{model_type} 模型加载成功")
        return True
    
    # 对于 API 类型的重排序器，暂时认为配置正确就可以使用
    # 实际测试可以在运行时进行
    logger.info(f"{model_type} 为远程 API 类型，跳过预加载测试")
    return True


def create_reranker(config=None) -> Optional[BaseReranker]:
    """
    根据配置创建重排序器，支持自动降级机制

    当首选模型加载失败（超时或其他错误）时，自动尝试候选方案。

    Args:
        config: RAG 配置

    Returns:
        重排序器实例，如果未启用或所有方案都失败则返回 None
    """
    config = config or get_rag_config()

    if not config.get("retriever.reranker.enabled", True):
        logger.info("重排序器已禁用")
        return None

    # 获取首选模型和降级候选列表
    primary_model = config.get("retriever.reranker.model", "bge_reranker")
    fallback_candidates = config.get(
        "retriever.reranker.fallback_candidates", 
        ["jina", "third_party_api"]
    )
    
    # 构建完整的尝试顺序：首选模型 + 候选列表（去重）
    candidates = []
    for candidate in fallback_candidates:
        if candidate != primary_model and candidate not in candidates:
            candidates.append(candidate)
    candidates.append(primary_model)
    # 获取超时配置
    load_timeout = config.get("retriever.reranker.load_timeout", 60)
    
    logger.info(f"重排序器初始化开始，尝试顺序: {candidates}")
    
    # 依次尝试每个候选
    for idx, model_type in enumerate(candidates):
        logger.info(f"[{idx+1}/{len(candidates)}] 尝试加载 {model_type}...")
        
        # 创建重排序器实例
        reranker = _create_reranker_by_type(model_type, config)
        if reranker is None:
            logger.warning(f"[{idx+1}/{len(candidates)}] {model_type} 创建失败，尝试下一个候选")
            continue
        
        # 测试重排序器（主要针对本地模型的预加载）
        if _test_reranker(reranker, model_type, load_timeout):
            logger.info(f"[{idx+1}/{len(candidates)}] {model_type} 加载成功，使用此重排序器")
            return reranker
        
        logger.warning(f"[{idx+1}/{len(candidates)}] {model_type} 加载失败")
        
        # 如果不是最后一个候选，记录降级日志
        if idx < len(candidates) - 1:
            next_candidate = candidates[idx + 1]
            logger.warning(f"自动降级: {model_type} 失败，尝试切换到 {next_candidate}")
    
    # 所有候选都失败
    logger.error(f"所有重排序器候选都失败！候选列表: {candidates}")
    return None
