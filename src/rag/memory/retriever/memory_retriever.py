"""
记忆感知检索器

将记忆检索与RAG知识库检索融合，提供统一的检索接口。

检索流程：
Query → [短期记忆上下文] + [长期记忆检索] + [RAG知识库检索] → RRF/加权融合 → 返回

设计原则：
1. 记忆和知识库检索并行执行
2. 支持RRF和加权求和两种融合策略
3. 时间衰减影响记忆的最终排序
4. 检索后自动更新记忆访问统计
"""

import asyncio
import math
import time
from typing import Dict, List, Optional

from loguru import logger

from src.rag.memory.config import MemoryConfig, get_memory_config


class MemoryAwareRetriever:
    """记忆感知的混合检索器"""

    def __init__(self, config: Optional[MemoryConfig] = None):
        self.config = config or get_memory_config()
        self._memory_store = None     # 懒加载
        self._session_manager = None  # 懒加载
        self._hybrid_retriever = None # 懒加载
        self._embedder = None         # 懒加载

    @property
    def memory_store(self):
        if self._memory_store is None:
            from src.rag.memory.long_term.memory_store import LongTermMemoryStore
            self._memory_store = LongTermMemoryStore(self.config)
        return self._memory_store

    @property
    def session_manager(self):
        if self._session_manager is None:
            from src.rag.memory.short_term.session_manager import SessionManager
            self._session_manager = SessionManager(self.config)
        return self._session_manager

    @property
    def hybrid_retriever(self):
        """复用全局RAGService中的HybridRetriever，避免重复创建实例"""
        if self._hybrid_retriever is None:
            from src.rag.api.rag_service import get_rag_service
            rag_service = get_rag_service()
            self._hybrid_retriever = rag_service._retriever
        return self._hybrid_retriever

    @property
    def embedder(self):
        if self._embedder is None:
            from src.rag.embedding.embedder import Embedder
            self._embedder = Embedder()
        return self._embedder

    # ==================== 核心检索接口 ====================
    async def retrieve(
        self,
        query: str,
        agent_id: str,
        user_id: str = "",
        session_id: str = "",
        kb_ids: Optional[List[str]] = None,
        top_k: int = 5,
        memory_top_k: int = 5,
        include_short_term: bool = True,
        include_long_term: bool = True,
        include_kb: bool = True,
        memory_types: Optional[List[str]] = None,
    ) -> dict:
        """
        记忆感知的混合检索

        Args:
            query: 查询文本
            agent_id: Agent ID
            user_id: 用户 ID
            session_id: 当前会话ID（用于获取短期记忆上下文）
            kb_ids: 知识库ID列表（为空则跳过知识库检索）
            top_k: 最终返回结果数
            memory_top_k: 记忆检索数量
            include_short_term: 是否包含短期记忆
            include_long_term: 是否包含长期记忆
            include_kb: 是否包含知识库检索
            memory_types: 记忆类型过滤列表（episodic/semantic/procedural）

        Returns:
            {
                "results": [...],  # 融合排序后的最终结果列表
                "short_term_context": {...},  # 短期记忆上下文
                "metadata": {
                    "memory_results_count": int,
                    "kb_results_count": int,
                    "fusion_strategy": str,
                }
            }

        每个result项：
            {
                "content": str,
                "score": float,
                "source": "memory" | "knowledge_base",
                "memory_type": str | None,  # episodic/semantic/procedural
                "memory_id": str | None,
                "doc_id": str | None,
                "kb_id": str | None,
            }
        """
        if not query.strip():
            return {
                "results": [],
                "short_term_context": {},
                "metadata": {
                    "memory_results_count": 0,
                    "kb_results_count": 0,
                    "fusion_strategy": self.config.retrieval_fusion_strategy,
                },
            }

        # 1. 获取短期记忆上下文
        short_term_context = {}
        if include_short_term and session_id:
            short_term_context = await self._get_short_term_context(session_id)

        # 2. 查询向量化（长期记忆检索需要）
        query_embedding = []
        if include_long_term:
            try:
                query_embedding = self.embedder.embed_query(query)
            except Exception as e:
                logger.warning(f"查询向量化失败: {e}")

        # 3. 并行执行长期记忆检索和知识库检索
        do_memory = include_long_term and bool(query_embedding)
        do_kb = include_kb and bool(kb_ids)

        # 将字符串类型列表转换为 MemoryType 枚举列表
        memory_type_enums = None
        if memory_types:
            from src.rag.memory.models import MemoryType
            memory_type_enums = []
            for t in memory_types:
                try:
                    memory_type_enums.append(MemoryType(t.lower()))
                except ValueError:
                    logger.warning(f"无效的记忆类型: {t}")

        if do_memory and do_kb:
            memory_results, kb_results = await asyncio.gather(
                self._search_long_term_memories(
                    query, query_embedding, agent_id, user_id, memory_top_k, memory_type_enums
                ),
                self._search_knowledge_base(query, kb_ids, user_id, top_k),
            )
        elif do_memory:
            memory_results = await self._search_long_term_memories(
                query, query_embedding, agent_id, user_id, memory_top_k, memory_type_enums
            )
            kb_results = []
        elif do_kb:
            memory_results = []
            kb_results = await self._search_knowledge_base(
                query, kb_ids, user_id, top_k
            )
        else:
            memory_results = []
            kb_results = []

        # 4. 融合结果
        if memory_results and kb_results:
            fused_results = await self._fuse_results(memory_results, kb_results, top_k)
        elif memory_results:
            fused_results = memory_results[:top_k]
        elif kb_results:
            fused_results = kb_results[:top_k]
        else:
            fused_results = []

        # 5. 异步更新记忆访问统计（不阻塞返回）
        if memory_results:
            asyncio.create_task(self._update_memory_access_stats(memory_results))

        logger.info(
            f"记忆感知检索完成: query='{query[:50]}...', "
            f"记忆结果={len(memory_results)}, 知识库结果={len(kb_results)}, "
            f"融合后={len(fused_results)}"
        )

        return {
            "results": fused_results,
            "short_term_context": short_term_context,
            "metadata": {
                "memory_results_count": len(memory_results),
                "kb_results_count": len(kb_results),
                "fusion_strategy": self.config.retrieval_fusion_strategy,
            },
        }

    # ==================== 短期记忆 ====================
    async def _get_short_term_context(self, session_id: str) -> dict:
        """
        获取短期记忆上下文

        Returns:
            {
                "recent_messages": [...],  # 最近几条消息
                "current_task": str | None,
                "state": dict,
            }
        """
        try:
            session = await self.session_manager.get_session(session_id)
            if session is None:
                logger.debug(f"短期记忆上下文: 会话不存在 session_id={session_id}")
                return {"recent_messages": [], "current_task": None, "state": {}}

            # 获取最近几条消息（最多5条）
            recent_messages = session.messages[-5:] if session.messages else []

            return {
                "recent_messages": [
                    {
                        "role": msg.get("role", ""),
                        "content": msg.get("content", ""),
                        "timestamp": msg.get("timestamp", 0),
                    }
                    for msg in recent_messages
                ],
                "current_task": session.current_task,
                "state": session.temporary_state,
            }
        except Exception as e:
            logger.warning(f"获取短期记忆上下文失败: {e}")
            return {"recent_messages": [], "current_task": None, "state": {}}

    # ==================== 长期记忆检索 ====================
    async def _search_long_term_memories(
        self,
        query: str,
        query_embedding: List[float],
        agent_id: str,
        user_id: str,
        top_k: int,
        memory_types: Optional[List] = None,
    ) -> List[dict]:
        """
        检索长期记忆

        - 调用 memory_store.search_memories()
        - 应用时间衰减
        - 更新访问统计
        - 转换为统一结果格式
        """
        try:
            raw_results = await self.memory_store.search_memories(
                query_embedding=query_embedding,
                agent_id=agent_id,
                user_id=user_id,
                top_k=top_k,
                memory_types=memory_types,
            )
        except Exception as e:
            logger.error(f"长期记忆检索失败: {e}")
            return []

        if not raw_results:
            return []

        # 应用时间衰减并转换为统一格式
        results = []
        for item in raw_results:
            score = item.get("score", 0.0)
            last_accessed_at = item.get("last_accessed_at", 0)

            # 时间衰减
            decayed_score = self._apply_time_decay(score, last_accessed_at)

            results.append({
                "content": item.get("content", ""),
                "score": decayed_score,
                "source": "memory",
                "memory_type": item.get("memory_type", ""),
                "memory_id": item.get("memory_id", ""),
                "doc_id": None,
                "kb_id": None,
                # 保留原始分数用于加权融合
                "_original_score": score,
                "_importance_score": item.get("importance_score", 0.0),
                "_access_count": item.get("access_count", 0),
                "_tags": item.get("tags", ""),
                "_scope": item.get("scope", ""),
            })

        logger.debug(f"长期记忆检索完成: {len(results)}条结果")
        return results

    # ==================== 知识库检索 ====================
    async def _search_knowledge_base(
        self,
        query: str,
        kb_ids: List[str],
        user_id: str,
        top_k: int,
    ) -> List[dict]:
        """
        调用现有RAG的HybridRetriever进行知识库检索
        转换为统一结果格式
        """
        if not kb_ids:
            return []

        try:
            raw_results = await self.hybrid_retriever.retrieve(
                query=query,
                kb_ids=kb_ids,
                user_id=user_id,
                top_k=top_k,
            )
        except Exception as e:
            logger.error(f"知识库检索失败: {e}")
            return []

        if not raw_results:
            return []

        # 转换为统一格式
        results = []
        for item in raw_results:
            results.append({
                "content": item.get("content", ""),
                "score": item.get("score", 0.0),
                "source": "knowledge_base",
                "memory_type": None,
                "memory_id": None,
                "doc_id": item.get("doc_id", ""),
                "kb_id": item.get("kb_id", ""),
                # 保留原始字段用于调试
                "_chunk_id": item.get("chunk_id", ""),
                "_retrieval_method": item.get("retrieval_method", ""),
            })

        logger.debug(f"知识库检索完成: {len(results)}条结果")
        return results

    # ==================== 融合策略 ====================
    async def _fuse_results(
        self,
        memory_results: List[dict],
        kb_results: List[dict],
        top_k: int,
    ) -> List[dict]:
        """
        融合记忆和知识库检索结果

        根据配置选择策略：
        - rrf: Reciprocal Rank Fusion
        - weighted_sum: 加权求和
        """
        strategy = self.config.retrieval_fusion_strategy
        if strategy == "rrf":
            return self._rrf_fusion(memory_results, kb_results, top_k)
        else:
            return self._weighted_sum_fusion(memory_results, kb_results, top_k)

    def _rrf_fusion(
        self,
        memory_results: List[dict],
        kb_results: List[dict],
        top_k: int,
        rrf_k: int = 0,
    ) -> List[dict]:
        """
        RRF融合

        对每个源的结果按排名计算: score = 1/(rrf_k + rank)
        记忆源权重: memory_weight
        知识库源权重: kb_weight
        最终分数 = weight * rrf_score
        """
        # 从全局配置读取 rrf_k，若未配置则默认60
        if rrf_k <= 0:
            from src.rag.config import get_rag_config
            rrf_k = get_rag_config().get("retriever.rrf_k", 60)

        memory_weight = self.config.retrieval_memory_weight
        kb_weight = self.config.retrieval_kb_weight

        # 按 score 降序排列（已含时间衰减）
        sorted_memory = sorted(memory_results, key=lambda x: x.get("score", 0), reverse=True)
        sorted_kb = sorted(kb_results, key=lambda x: x.get("score", 0), reverse=True)

        # 用 (source + id) 作为唯一键来聚合分数
        # 对于记忆：key = memory_{memory_id}
        # 对于知识库：key = kb_{chunk_id}_{kb_id}
        score_map: Dict[str, float] = {}
        data_map: Dict[str, dict] = {}

        # 处理记忆结果
        for rank, item in enumerate(sorted_memory, 1):
            memory_id = item.get("memory_id", "")
            key = f"memory_{memory_id}" if memory_id else f"memory_idx_{rank}"
            rrf_score = memory_weight / (rrf_k + rank)
            if key not in score_map:
                score_map[key] = 0.0
                data_map[key] = item
            score_map[key] += rrf_score

        # 处理知识库结果
        for rank, item in enumerate(sorted_kb, 1):
            chunk_id = item.get("_chunk_id", "")
            kb_id = item.get("kb_id", "")
            key = f"kb_{chunk_id}_{kb_id}" if chunk_id else f"kb_idx_{rank}"
            rrf_score = kb_weight / (rrf_k + rank)
            if key not in score_map:
                score_map[key] = 0.0
                data_map[key] = item
            score_map[key] += rrf_score

        # 按 RRF 分数排序
        sorted_keys = sorted(score_map.keys(), key=lambda k: score_map[k], reverse=True)

        results = []
        for key in sorted_keys[:top_k]:
            result = dict(data_map[key])
            result["score"] = score_map[key]
            # 清理内部字段
            result.pop("_original_score", None)
            result.pop("_importance_score", None)
            result.pop("_access_count", None)
            result.pop("_tags", None)
            result.pop("_scope", None)
            result.pop("_chunk_id", None)
            result.pop("_retrieval_method", None)
            results.append(result)

        return results

    def _weighted_sum_fusion(
        self,
        memory_results: List[dict],
        kb_results: List[dict],
        top_k: int,
    ) -> List[dict]:
        """
        加权求和融合

        - 归一化各源分数到[0,1]
        - 记忆: normalized_score * memory_weight
        - 知识库: normalized_score * kb_weight
        - 合并排序
        """
        memory_weight = self.config.retrieval_memory_weight
        kb_weight = self.config.retrieval_kb_weight

        def _normalize(items: List[dict]) -> List[dict]:
            """将分数归一化到[0,1]"""
            if not items:
                return []
            scores = [item.get("score", 0.0) for item in items]
            min_score = min(scores)
            max_score = max(scores)
            score_range = max_score - min_score

            normalized = []
            for item, score in zip(items, scores):
                new_item = dict(item)
                if score_range > 0:
                    new_item["score"] = (score - min_score) / score_range
                else:
                    new_item["score"] = 1.0 if score > 0 else 0.0
                normalized.append(new_item)
            return normalized

        # 归一化
        norm_memory = _normalize(memory_results)
        norm_kb = _normalize(kb_results)

        # 加权
        weighted_results = []
        for item in norm_memory:
            item["score"] = item["score"] * memory_weight
            weighted_results.append(item)

        for item in norm_kb:
            item["score"] = item["score"] * kb_weight
            weighted_results.append(item)

        # 合并排序
        weighted_results.sort(key=lambda x: x.get("score", 0), reverse=True)

        # 清理内部字段并截断
        results = []
        for item in weighted_results[:top_k]:
            item.pop("_original_score", None)
            item.pop("_importance_score", None)
            item.pop("_access_count", None)
            item.pop("_tags", None)
            item.pop("_scope", None)
            item.pop("_chunk_id", None)
            item.pop("_retrieval_method", None)
            results.append(item)

        return results

    # ==================== 时间衰减 ====================
    def _apply_time_decay(self, score: float, last_accessed_at: int) -> float:
        """
        应用时间衰减

        公式: score * exp(-decay_rate * days_since_access)
        """
        if not self.config.retrieval_time_decay_enabled:
            return score
        if last_accessed_at <= 0:
            return score
        days = (int(time.time()) - last_accessed_at) / 86400
        # 对未来的时间戳不做衰减
        if days < 0:
            return score
        decay = math.exp(-self.config.forgetting_decay_rate * days)
        return score * decay

    # ==================== 访问统计更新 ====================
    async def _update_memory_access_stats(self, memory_results: List[dict]) -> None:
        """
        异步更新记忆访问统计（不阻塞主流程）

        遍历检索结果中的记忆条目，调用 update_access 更新访问计数。
        单条失败不影响其他条目的更新。
        """
        for item in memory_results:
            memory_id = item.get("memory_id", "")
            if not memory_id:
                continue
            try:
                await self.memory_store.update_access(memory_id)
            except Exception as e:
                logger.warning(f"更新记忆访问统计失败: memory_id={memory_id}, error={e}")
