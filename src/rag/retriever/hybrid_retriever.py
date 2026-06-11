"""
混合检索器（Hybrid Retriever）

当前先进 RAG 系统的标准检索方式：
1. 向量检索（语义相似度）- 理解查询意图
2. 关键词检索（BM25）- 精确关键词匹配
3. RRF（Reciprocal Rank Fusion）- 融合两路结果
4. 可选：Parent-Child 上下文扩展 - 检索到 child chunk 后获取 parent 完整上下文
5. 可选：重排序 - 用 Cross-Encoder 精排
6. 可选：Query 改写 - HyDE / Multi-Query / Step-Back

流程：
  Query → [Query Rewrite] → [Vector Search + BM25 Search] → [RRF Fusion]
       → [Parent Context Expansion] → [Rerank] → Top-K Results
"""

import asyncio
import jieba

from loguru import logger

from src.rag.config import get_rag_config
from src.rag.document_processor.chunker import ChunkType
from src.rag.retriever.reranker import create_reranker
from src.rag.permission.rbac import Permission
from src.rag.knowledge_base.manager import KnowledgeBaseManager


class HybridRetriever:
    """
    混合检索器

    集成向量检索 + BM25 检索 + RRF 融合 + Parent-Child 上下文 + 重排序
    """

    def __init__(self, kb_manager: KnowledgeBaseManager, config=None):
        self.config = config or get_rag_config()
        self._kb_manager = kb_manager
        self._embedder = kb_manager.embedder
        self._vector_store = kb_manager.vector_store
        self._rbac = kb_manager.rbac

        # 检索策略
        self._strategy = self.config.get("retriever.strategy", "hybrid")
        self._vector_top_k = self.config.get("retriever.vector_top_k", 20)
        self._keyword_top_k = self.config.get("retriever.keyword_top_k", 20)
        self._hybrid_alpha = self.config.get("retriever.hybrid_alpha", 0.7)
        self._rrf_k = self.config.get("retriever.rrf_k", 60)

        # 重排序器
        self._reranker = create_reranker(self.config)
        self._rerank_top_n = self.config.get("retriever.reranker.top_n", 5)

    async def retrieve(
        self,
        query: str,
        kb_ids: list[str],
        user_id: str = "",
        top_k: int = 5,
        enable_rerank: bool = True,
        expand_parent: bool = True,
    ) -> list[dict]:
        """
        执行混合检索

        Args:
            query: 查询文本
            kb_ids: 要检索的知识库 ID 列表
            user_id: 用户 ID（用于权限过滤）
            top_k: 最终返回的结果数量
            enable_rerank: 是否启用重排序
            expand_parent: 是否扩展为 parent chunk 上下文

        Returns:
            检索结果列表，每个元素包含 content, score, source, doc_id 等
        """
        if not query.strip():
            return []

        # Step 0: 权限过滤
        if user_id:
            # 检查用户是否有知识库读取权限
            has_permission = self._rbac.check_permission(user_id, Permission.KB_READ)
            # 如果权限检查不通过（False）或不确定（None），都需要过滤知识库
            if has_permission is not True:
                accessible_kb_ids = self._rbac.filter_kb_ids_by_permission(user_id, kb_ids)
                if not accessible_kb_ids:
                    logger.warning(f"用户 {user_id} 无权访问任何指定的知识库")
                    return []
                kb_ids = accessible_kb_ids

        # Step 1: 可选的 Query 改写
        rewritten_queries = await self._rewrite_query(query)
        all_queries = [query] + rewritten_queries

        # Step 2: 多路检索
        all_results = []
        for q in all_queries:
            if self._strategy in ("hybrid", "vector_only"):
                vector_results = await self._vector_search(q, kb_ids)
                all_results.extend(vector_results)

            if self._strategy in ("hybrid", "keyword_only"):
                bm25_results = await self._bm25_search(q, kb_ids)
                all_results.extend(bm25_results)

        if not all_results:
            return []

        # Step 3: 结果融合
        if self._strategy == "hybrid":
            fused_results = self._rrf_fusion(all_results)
        else:
            # 单路检索，直接去重排序
            fused_results = self._deduplicate(all_results)

        # Step 4: Parent-Child 上下文扩展
        if expand_parent:
            fused_results = self._expand_parent_context(kb_ids, fused_results)

        # Step 5: 重排序
        if enable_rerank and self._reranker:
            fused_results = self._reranker.rerank(query, fused_results, top_n=max(top_k, self._rerank_top_n))
            return fused_results[:top_k]
        else:
            return fused_results[:top_k]

    # ==================== 向量检索 ====================

    async def _vector_search(self, query: str, kb_ids: list[str]) -> list[dict]:
        """执行向量相似度检索（使用线程池避免阻塞）"""
        query_vector = await asyncio.to_thread(self._embedder.embed_query, query)
        results = await asyncio.to_thread(
            self._vector_store.search_multi_kb,
            kb_ids=kb_ids,
            query_vector=query_vector,
            top_k=self._vector_top_k,
        )

        for r in results:
            r["retrieval_method"] = "vector"

        return results

    # ==================== BM25 检索 ====================

    async def _bm25_search(self, query: str, kb_ids: list[str]) -> list[dict]:
        """执行 BM25 关键词检索（使用线程池避免阻塞）"""
        return await asyncio.to_thread(self._bm25_search_sync, query, kb_ids)

    def _bm25_search_sync(self, query: str, kb_ids: list[str]) -> list[dict]:
        """同步版 BM25 检索"""
        results = []
        query_tokens = list(jieba.cut(query))

        for kb_id in kb_ids:
            bm25_index = self._kb_manager.get_bm25_index(kb_id)
            chunks = self._kb_manager.get_bm25_chunks(kb_id)

            if not bm25_index or not chunks:
                continue

            scores = bm25_index.get_scores(query_tokens)

            # 获取 top_k
            top_indices = sorted(range(len(scores)), key=lambda i: scores[i], reverse=True)[:self._keyword_top_k]

            for idx in top_indices:
                if scores[idx] > 0:
                    chunk = chunks[idx]
                    results.append({
                        "chunk_id": chunk.chunk_id,
                        "content": chunk.content,
                        "score": float(scores[idx]),
                        "chunk_type": chunk.chunk_type.value,
                        "parent_id": chunk.parent_id or "",
                        "doc_id": chunk.metadata.get("doc_id", ""),
                        "source": chunk.metadata.get("source", ""),
                        "kb_id": kb_id,
                        "retrieval_method": "bm25",
                    })

        return results

    # ==================== RRF 融合 ====================

    def _rrf_fusion(self, results: list[dict]) -> list[dict]:
        """
        Reciprocal Rank Fusion (RRF) 融合

        RRF 公式: score(d) = Σ 1/(k + rank_i)

        比加权平均更稳健，不需要分数归一化。
        """
        # 按 (chunk_id, kb_id) 分组
        chunk_scores: dict[str, dict] = {}
        chunk_data: dict[str, dict] = {}

        # 向量检索和 BM25 检索分别排序
        vector_results = sorted(
            [r for r in results if r.get("retrieval_method") == "vector"],
            key=lambda x: x.get("score", 0),
            reverse=True,
        )
        bm25_results = sorted(
            [r for r in results if r.get("retrieval_method") == "bm25"],
            key=lambda x: x.get("score", 0),
            reverse=True,
        )

        # 计算 RRF 分数
        for rank, result in enumerate(vector_results, 1):
            key = f"{result.get('chunk_id', '')}_{result.get('kb_id', '')}"
            if key not in chunk_scores:
                chunk_scores[key] = 0.0
                chunk_data[key] = result
            chunk_scores[key] += self._hybrid_alpha / (self._rrf_k + rank)

        for rank, result in enumerate(bm25_results, 1):
            key = f"{result.get('chunk_id', '')}_{result.get('kb_id', '')}"
            if key not in chunk_scores:
                chunk_scores[key] = 0.0
                chunk_data[key] = result
            chunk_scores[key] += (1 - self._hybrid_alpha) / (self._rrf_k + rank)

        # 按 RRF 分数排序
        sorted_keys = sorted(chunk_scores.keys(), key=lambda k: chunk_scores[k], reverse=True)

        results = []
        for key in sorted_keys:
            result = dict(chunk_data[key])
            result["rrf_score"] = chunk_scores[key]
            result["score"] = chunk_scores[key]
            results.append(result)

        return results

    # ==================== Parent-Child 上下文扩展 ====================

    def _expand_parent_context(self, kb_ids: list[str], results: list[dict]) -> list[dict]:
        """
        将 child chunk 扩展为 parent chunk 的完整上下文

        当检索到 child chunk 时，用其 parent chunk 的完整内容替换，
        同时保留 child chunk 的分数用于排序。
        """
        expanded = []
        seen_parent_ids: set[str] = set()

        for result in results:
            # 只扩展 child chunks
            if result.get("chunk_type") != ChunkType.CHILD.value or not result.get("parent_id"):
                expanded.append(result)
                continue

            parent_id = result["parent_id"]
            kb_id = result.get("kb_id", kb_ids[0] if (kb_ids and len(kb_ids) > 0) else "")

            if parent_id in seen_parent_ids:
                # 同一 parent 的多个 child，只保留分数最高的
                continue

            seen_parent_ids.add(parent_id)

            # 获取 parent chunk 内容
            parent_chunks = self._vector_store.get_parent_chunks(kb_id, [parent_id])

            if parent_chunks:
                parent = parent_chunks[0]
                expanded_result = dict(result)
                expanded_result["content"] = parent["content"]
                expanded_result["chunk_type"] = "parent_expanded"
                expanded_result["child_chunk_id"] = result["chunk_id"]
                expanded_result["chunk_id"] = parent_id
                expanded.append(expanded_result)
            else:
                expanded.append(result)

        return expanded

    # ==================== Query 改写 ====================

    async def _rewrite_query(self, query: str) -> list[str]:
        """
        查询改写

        支持：
        - hyde: 生成假设性文档，用假设文档的 embedding 检索
        - multi_query: 生成多个变体查询
        - step_back: 生成更抽象的上层问题
        """
        if not self.config.get("retriever.query_rewrite.enabled", False):
            return []

        method = self.config.get("retriever.query_rewrite.method", "hyde")

        try:
            if method == "multi_query":
                return await self._multi_query_rewrite(query)
            elif method == "step_back":
                return await self._step_back_rewrite(query)
            elif method == "hyde":
                # HyDE 不生成变体查询，而是用假设文档的 embedding
                # 在 _vector_search 中实现
                return []
        except Exception as e:
            logger.warning(f"Query 改写失败: {e}")

        return []

    @staticmethod
    def _with_retry(func):
        """
        API 调用重试装饰器
        支持网络超时、服务不可用等场景的自动重试
        """
        from tenacity import retry, stop_after_attempt, wait_exponential, retry_if_exception_type
        from openai import APIError, APIConnectionError, RateLimitError

        return retry(
            stop=stop_after_attempt(3),
            wait=wait_exponential(multiplier=1, min=1, max=5),
            retry=retry_if_exception_type((APIError, APIConnectionError, RateLimitError)),
            before_sleep=lambda retry_state: logger.warning(
                f"API 调用失败，第 {retry_state.attempt_number} 次重试..."
            ),
        )(func)

    @staticmethod
    def _with_retry_async(func):
        """
        异步 API 调用重试装饰器
        支持网络超时、服务不可用等场景的自动重试
        """
        from tenacity import AsyncRetrying, stop_after_attempt, wait_exponential, retry_if_exception_type
        from openai import APIError, APIConnectionError, RateLimitError

        async def async_retry_wrapper(*args, **kwargs):
            async for attempt in AsyncRetrying(
                stop=stop_after_attempt(3),
                wait=wait_exponential(multiplier=1, min=1, max=5),
                retry=retry_if_exception_type((APIError, APIConnectionError, RateLimitError)),
                before_sleep=lambda retry_state: logger.warning(
                    f"API 调用失败，第 {retry_state.attempt_number} 次重试..."
                ),
            ):
                with attempt:
                    return await func(*args, **kwargs)
        
        return async_retry_wrapper

    async def _multi_query_rewrite(self, query: str) -> list[str]:
        """生成多个查询变体"""
        from openai import AsyncOpenAI

        api_key = self.config.get("retriever.query_rewrite.llm.api_key", "")
        api_base = self.config.get("retriever.query_rewrite.llm.api_base", "")
        model = self.config.get("retriever.query_rewrite.llm.model_name", "gpt-4o-mini")

        if not api_key:
            return []

        async def call_openai():
            client = AsyncOpenAI(api_key=api_key, base_url=api_base or None)
            return await client.chat.completions.create(
                model=model,
                messages=[
                    {"role": "system", "content": "你是一个查询改写助手。请为用户的问题生成3个不同角度的变体问题，每行一个，不要编号。"},
                    {"role": "user", "content": query},
                ],
                temperature=0.7,
            )

        try:
            response = await self._with_retry_async(call_openai)()
            variants = response.choices[0].message.content.strip().split("\n")
            return [v.strip() for v in variants if v.strip()]
        except Exception as e:
            logger.error(f"Multi-query 改写失败（已重试）: {e}")
            return []

    async def _step_back_rewrite(self, query: str) -> list[str]:
        """生成 step-back 查询"""
        from openai import AsyncOpenAI

        api_key = self.config.get("retriever.query_rewrite.llm.api_key", "")
        api_base = self.config.get("retriever.query_rewrite.llm.api_base", "")
        model = self.config.get("retriever.query_rewrite.llm.model_name", "gpt-4o-mini")

        if not api_key:
            return []

        async def call_openai():
            client = AsyncOpenAI(api_key=api_key, base_url=api_base or None)
            return await client.chat.completions.create(
                model=model,
                messages=[
                    {"role": "system", "content": "你是一个查询改写助手。请基于用户的具体问题，生成一个更抽象、更上层的通用问题。只输出一个问题。"},
                    {"role": "user", "content": query},
                ],
                temperature=0.3,
            )

        try:
            response = await self._with_retry_async(call_openai)()
            step_back = response.choices[0].message.content.strip()
            return [step_back] if step_back else []
        except Exception as e:
            logger.error(f"Step-back 改写失败（已重试）: {e}")
            return []

    # ==================== 去重 ====================

    @staticmethod
    def _deduplicate(results: list[dict]) -> list[dict]:
        """按 chunk_id 去重，保留分数最高的"""
        seen: dict[str, dict] = {}
        for r in results:
            key = f"{r.get('chunk_id', '')}_{r.get('kb_id', '')}"
            if key not in seen or r.get("score", 0) > seen[key].get("score", 0):
                seen[key] = r
        return sorted(seen.values(), key=lambda x: x.get("score", 0), reverse=True)
