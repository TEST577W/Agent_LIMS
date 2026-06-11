"""
记忆生命周期管理

管理长期记忆的完整生命周期：
1. 提升（Promote）：短期记忆 → 长期记忆
2. 整合（Consolidate）：合并相似记忆为高阶摘要
3. 遗忘（Forget）：清理过期低价值记忆

设计原则：
- 整合策略：定期对同类型记忆聚类，相似度>0.85合并为摘要
- 遗忘策略：综合分数 = importance × exp(-decay_rate × days_since_access)
- 溯源：保留原始记忆ID链路
"""

import math
import time
import json
from typing import List, Optional

from loguru import logger

from src.rag.memory.config import MemoryConfig, get_memory_config
from src.rag.memory.models import (
    MemoryEntry, MemoryType, MemoryScope, MemoryStatus, SessionContext,
)


class MemoryLifecycleManager:
    """记忆生命周期管理器"""

    def __init__(self, config: Optional[MemoryConfig] = None):
        self.config = config or get_memory_config()
        self._store = None   # 懒加载 LongTermMemoryStore
        self._encoder = None  # 懒加载 MemoryEncoder
        self._llm_client = None

    @property
    def store(self):
        if self._store is None:
            from src.rag.memory.long_term.memory_store import LongTermMemoryStore
            self._store = LongTermMemoryStore(self.config)
        return self._store

    @property
    def encoder(self):
        if self._encoder is None:
            from src.rag.memory.long_term.memory_encoder import MemoryEncoder
            self._encoder = MemoryEncoder(self.config)
        return self._encoder

    # ==================== 1. 提升（Promote） ====================

    async def promote_from_session(
        self,
        session: SessionContext,
        agent_id: str,
    ) -> List[str]:
        """
        将会话中的短期记忆提升为长期记忆

        流程：
        1. 调用 MemoryEncoder.encode_from_session() 提取记忆
        2. 过滤掉重要性低于阈值的记忆
        3. 保存到长期记忆存储
        4. 返回保存的 memory_id 列表
        """
        if not session.messages:
            logger.debug("会话无消息，跳过记忆提升")
            return []

        # 1. 从会话中提取记忆
        try:
            entries = await self.encoder.encode_from_session(session, agent_id)
        except Exception as e:
            logger.error(f"从会话提取记忆失败: {e}")
            return []

        if not entries:
            logger.debug(f"会话 {session.session_id} 未提取到值得提升的记忆")
            return []

        # 2. 过滤低于阈值的记忆（encode_from_session 内部已做过滤，此处做二次保障）
        threshold = self.config.long_term_importance_threshold
        filtered = [e for e in entries if e.importance_score >= threshold]
        if not filtered:
            logger.debug(
                f"会话 {session.session_id} 所有记忆重要性低于阈值 {threshold}，跳过提升"
            )
            return []

        # 3. 保存到长期记忆存储
        saved_ids: List[str] = []
        for entry in filtered:
            try:
                memory_id = await self.store.save_memory(entry)
                saved_ids.append(memory_id)
            except Exception as e:
                logger.error(f"保存记忆失败 (content={entry.content[:50]}...): {e}")

        logger.info(
            f"会话 {session.session_id} 提升记忆完成: "
            f"提取={len(entries)}, 保存={len(saved_ids)}"
        )
        return saved_ids

    # ==================== 2. 整合（Consolidate） ====================

    async def consolidate(
        self,
        agent_id: str,
        user_id: str = "",
        batch_size: int = 50,
    ) -> dict:
        """
        整合相似记忆

        流程：
        1. 获取待整合的活跃记忆
        2. 按 memory_type 分组
        3. 在每组中使用向量相似度聚类（相似度>0.85）
        4. 每个簇用LLM生成合并摘要
        5. 保存新的整合记忆，标记原记忆为 consolidated

        Returns:
            {
                "consolidated_count": int,  # 被整合的原记忆数
                "new_memory_count": int,    # 新生成的整合记忆数
                "skipped": int,             # 跳过的（不够聚类的）
            }
        """
        # 1. 获取待整合的活跃记忆
        try:
            memories = await self.store.get_memories_for_consolidation(
                agent_id=agent_id, user_id=user_id, limit=batch_size,
            )
        except Exception as e:
            logger.error(f"获取待整合记忆失败: {e}")
            return {"consolidated_count": 0, "new_memory_count": 0, "skipped": 0}

        if not memories:
            logger.debug(f"无待整合记忆 (agent={agent_id}, user={user_id})")
            return {"consolidated_count": 0, "new_memory_count": 0, "skipped": 0}

        # 2. 按 memory_type 分组
        type_groups: dict[MemoryType, List[MemoryEntry]] = {}
        for mem in memories:
            type_groups.setdefault(mem.memory_type, []).append(mem)

        total_consolidated = 0
        total_new = 0
        total_skipped = 0

        # 3. 对每种类型分别聚类与合并
        for mem_type, group in type_groups.items():
            # 过滤掉没有 embedding 的记忆（无法计算相似度）
            with_embedding = [m for m in group if m.embedding]
            without_embedding = [m for m in group if not m.embedding]

            if without_embedding:
                logger.debug(
                    f"跳过 {len(without_embedding)} 条无embedding的 {mem_type.value} 记忆"
                )

            if len(with_embedding) < 2:
                # 不足2条无法聚类
                total_skipped += len(with_embedding)
                continue

            # 聚类
            similarity_threshold = 0.85
            try:
                clusters = await self._cluster_similar_memories(
                    with_embedding, similarity_threshold,
                )
            except Exception as e:
                logger.error(f"聚类失败 (type={mem_type.value}): {e}")
                total_skipped += len(with_embedding)
                continue

            for cluster in clusters:
                if len(cluster) < 2:
                    # 单条记忆不足以整合
                    total_skipped += len(cluster)
                    continue

                # 合并簇内记忆
                try:
                    new_entry = await self._merge_memories(cluster, agent_id, user_id)
                    # 保存新记忆
                    await self.store.save_memory(new_entry)
                    # 标记原记忆为 consolidated
                    for original in cluster:
                        await self.store.update_memory(
                            original.memory_id,
                            status=MemoryStatus.CONSOLIDATED,
                        )
                    total_consolidated += len(cluster)
                    total_new += 1
                except Exception as e:
                    logger.error(
                        f"合并记忆失败 (cluster_size={len(cluster)}): {e}"
                    )
                    total_skipped += len(cluster)

        logger.info(
            f"整合完成: consolidated={total_consolidated}, "
            f"new={total_new}, skipped={total_skipped}"
        )
        return {
            "consolidated_count": total_consolidated,
            "new_memory_count": total_new,
            "skipped": total_skipped,
        }

    async def _cluster_similar_memories(
        self,
        memories: List[MemoryEntry],
        similarity_threshold: float = 0.85,
    ) -> List[List[MemoryEntry]]:
        """
        对记忆进行相似度聚类

        简单贪心聚类：
        1. 取第一条未分配的记忆作为种子
        2. 找出与种子相似度>阈值的所有记忆归入同一簇
        3. 重复直到所有记忆都分配
        """
        assigned: set[int] = set()
        clusters: List[List[MemoryEntry]] = []

        for i, seed in enumerate(memories):
            if i in assigned:
                continue

            cluster = [seed]
            assigned.add(i)

            if not seed.embedding:
                clusters.append(cluster)
                continue

            # 找出与种子相似度>阈值的所有未分配记忆
            for j, candidate in enumerate(memories):
                if j in assigned or j == i:
                    continue
                if not candidate.embedding:
                    continue

                sim = self._cosine_similarity(seed.embedding, candidate.embedding)
                if sim >= similarity_threshold:
                    cluster.append(candidate)
                    assigned.add(j)

            clusters.append(cluster)

        return clusters

    def _cosine_similarity(self, vec_a: List[float], vec_b: List[float]) -> float:
        """计算余弦相似度（纯Python实现，不依赖numpy）"""
        if not vec_a or not vec_b or len(vec_a) != len(vec_b):
            return 0.0

        dot_product = 0.0
        norm_a = 0.0
        norm_b = 0.0

        for a, b in zip(vec_a, vec_b):
            dot_product += a * b
            norm_a += a * a
            norm_b += b * b

        if norm_a == 0.0 or norm_b == 0.0:
            return 0.0

        return dot_product / (math.sqrt(norm_a) * math.sqrt(norm_b))

    async def _merge_memories(
        self,
        cluster: List[MemoryEntry],
        agent_id: str,
        user_id: str,
    ) -> MemoryEntry:
        """
        合并一个簇的记忆为一条新记忆

        - 使用LLM生成合并摘要
        - 新记忆的importance = 簇内平均importance
        - 新记忆的tags = 所有原记忆tags的并集
        - metadata中记录consolidated_from（原记忆ID列表）
        """
        # 收集所有原始记忆内容
        contents = []
        for mem in cluster:
            contents.append(
                f"[{mem.memory_type.value}] {mem.content} (重要性: {mem.importance_score:.2f})"
            )

        # 使用LLM生成合并摘要
        prompt = f"""请将以下多条相似记忆合并为一条高阶摘要记忆。

要求：
1. 保留所有关键信息，不要遗漏重要细节
2. 合并重复内容，消除冗余
3. 生成一条连贯、完整的摘要
4. 摘要应独立可理解，不依赖原始记忆

待合并的记忆:
{chr(10).join(f'- {c}' for c in contents)}

请以JSON格式返回:
```json
{{"content": "合并后的摘要内容", "tags": ["标签1", "标签2"]}}
```"""

        merged_content = ""
        merged_tags: List[str] = []

        try:
            response = await self._call_llm(prompt)
            # 解析LLM返回
            result = self._parse_llm_json(response)
            if result:
                merged_content = result.get("content", "")
                merged_tags = result.get("tags", [])
        except Exception as e:
            logger.error(f"LLM合并记忆失败，使用简单拼接: {e}")
            # 降级：简单拼接
            merged_content = "；".join(mem.content for mem in cluster)

        if not merged_content:
            merged_content = "；".join(mem.content for mem in cluster)

        # 计算平均重要性
        avg_importance = sum(m.importance_score for m in cluster) / len(cluster)

        # 合并tags（去重）
        all_tags: List[str] = []
        seen_tags: set[str] = set()
        for mem in cluster:
            for tag in mem.tags:
                if tag not in seen_tags:
                    all_tags.append(tag)
                    seen_tags.add(tag)
        for tag in merged_tags:
            if tag not in seen_tags:
                all_tags.append(tag)
                seen_tags.add(tag)

        # 确定scope：如果簇内全部是同一scope则沿用，否则取user_specific
        scopes = {m.scope for m in cluster}
        scope = scopes.pop() if len(scopes) == 1 else MemoryScope.USER_SPECIFIC

        # 记录溯源信息
        source_ids = [m.memory_id for m in cluster]

        # 生成新embedding
        embedding: List[float] = []
        try:
            embedding = await self.encoder.generate_embedding(merged_content)
        except Exception as e:
            logger.error(f"生成整合记忆embedding失败: {e}")

        # 创建新的整合记忆
        new_entry = MemoryEntry(
            memory_type=cluster[0].memory_type,
            scope=scope,
            content=merged_content,
            embedding=embedding,
            agent_id=agent_id,
            user_id=user_id if scope == MemoryScope.USER_SPECIFIC else "",
            importance_score=avg_importance,
            tags=all_tags,
            related_memory_ids=source_ids,
            metadata={
                "consolidated_from": source_ids,
                "consolidated_at": int(time.time()),
                "original_count": len(cluster),
            },
            status=MemoryStatus.ACTIVE,
        )

        logger.debug(
            f"合并 {len(cluster)} 条记忆为新记忆: {new_entry.memory_id}"
        )
        return new_entry

    # ==================== 3. 遗忘（Forget） ====================

    async def forget(
        self,
        agent_id: str,
        user_id: str = "",
        strategy: Optional[str] = None,
    ) -> dict:
        """
        智能遗忘

        策略 importance_time_decay：
        - 综合分数 = importance × exp(-decay_rate × days_since_access)
        - 综合分数 < min_importance 的记忆标记为 archived
        - 已archived超过30天的记忆永久删除

        Returns:
            {
                "archived_count": int,   # 新归档的记忆数
                "deleted_count": int,    # 永久删除的记忆数
            }
        """
        effective_strategy = strategy or self.config.forgetting_strategy
        min_importance = self.config.forgetting_min_importance

        archived_count = 0
        deleted_count = 0

        if effective_strategy == "importance_time_decay":
            # === 阶段1: 对活跃记忆进行衰减评估，低分归档 ===
            try:
                active_memories = await self.store.list_memories(
                    agent_id=agent_id,
                    user_id=user_id if user_id else "",
                    status=MemoryStatus.ACTIVE,
                    limit=500,
                )
            except Exception as e:
                logger.error(f"获取活跃记忆失败: {e}")
                active_memories = []

            for mem in active_memories:
                decay_score = self._calculate_decay_score(mem)
                if decay_score < min_importance:
                    try:
                        await self.store.update_memory(
                            mem.memory_id,
                            status=MemoryStatus.ARCHIVED,
                            metadata={
                                **mem.metadata,
                                "archived_reason": "importance_time_decay",
                                "archived_score": round(decay_score, 4),
                                "archived_at": int(time.time()),
                            },
                        )
                        archived_count += 1
                    except Exception as e:
                        logger.error(f"归档记忆失败 ({mem.memory_id}): {e}")

            # === 阶段2: 已archived超过30天的记忆永久删除 ===
            archive_expiry_days = 30
            archive_cutoff = int(time.time()) - archive_expiry_days * 86400

            try:
                archived_memories = await self.store.list_memories(
                    agent_id=agent_id,
                    user_id=user_id if user_id else "",
                    status=MemoryStatus.ARCHIVED,
                    limit=500,
                )
            except Exception as e:
                logger.error(f"获取归档记忆失败: {e}")
                archived_memories = []

            for mem in archived_memories:
                # 使用 updated_at 作为归档时间的近似
                archived_time = mem.metadata.get("archived_at", mem.updated_at)
                if archived_time < archive_cutoff:
                    try:
                        await self.store.delete_memory(mem.memory_id)
                        deleted_count += 1
                    except Exception as e:
                        logger.error(f"删除记忆失败 ({mem.memory_id}): {e}")
        else:
            logger.warning(f"未知遗忘策略: {effective_strategy}，跳过遗忘")

        logger.info(
            f"遗忘完成: archived={archived_count}, deleted={deleted_count} "
            f"(agent={agent_id}, user={user_id})"
        )
        return {
            "archived_count": archived_count,
            "deleted_count": deleted_count,
        }

    def _calculate_decay_score(self, memory: MemoryEntry) -> float:
        """
        计算衰减后的综合分数

        公式: importance × exp(-decay_rate × days_since_last_access)
        """
        days_since_access = (int(time.time()) - memory.last_accessed_at) / 86400
        decay = math.exp(-self.config.forgetting_decay_rate * days_since_access)
        return memory.importance_score * decay

    # ==================== 辅助 ====================

    async def get_lifecycle_stats(self, agent_id: str, user_id: str = "") -> dict:
        """
        获取记忆生命周期统计

        Returns:
            {
                "total_active": int,
                "total_consolidated": int,
                "total_archived": int,
                "by_type": {...},
                "avg_importance": float,
                "oldest_memory_days": float,
            }
        """
        # 按状态查询
        active_memories = await self.store.list_memories(
            agent_id=agent_id, user_id=user_id if user_id else "",
            status=MemoryStatus.ACTIVE, limit=500,
        )
        consolidated_memories = await self.store.list_memories(
            agent_id=agent_id, user_id=user_id if user_id else "",
            status=MemoryStatus.CONSOLIDATED, limit=500,
        )
        archived_memories = await self.store.list_memories(
            agent_id=agent_id, user_id=user_id if user_id else "",
            status=MemoryStatus.ARCHIVED, limit=500,
        )

        # 按类型统计（仅活跃记忆）
        by_type: dict[str, int] = {}
        for mem in active_memories:
            type_name = mem.memory_type.value
            by_type[type_name] = by_type.get(type_name, 0) + 1

        # 平均重要性
        all_for_importance = active_memories + consolidated_memories + archived_memories
        avg_importance = 0.0
        if all_for_importance:
            avg_importance = sum(m.importance_score for m in all_for_importance) / len(all_for_importance)

        # 最久远的记忆天数
        oldest_days = 0.0
        if all_for_importance:
            oldest_created = min(m.created_at for m in all_for_importance)
            oldest_days = (int(time.time()) - oldest_created) / 86400

        return {
            "total_active": len(active_memories),
            "total_consolidated": len(consolidated_memories),
            "total_archived": len(archived_memories),
            "by_type": by_type,
            "avg_importance": round(avg_importance, 4),
            "oldest_memory_days": round(oldest_days, 1),
        }

    # ==================== LLM 辅助 ====================

    @property
    def _llm(self):
        """懒加载LLM客户端"""
        if self._llm_client is None:
            from openai import AsyncOpenAI
            self._llm_client = AsyncOpenAI(
                api_key=self.config.llm_api_key,
                base_url=self.config.llm_api_base or None,
                timeout=self.config.llm_timeout,
            )
        return self._llm_client

    async def _call_llm(self, prompt: str) -> str:
        """调用LLM获取回复"""
        response = await self._llm.chat.completions.create(
            model=self.config.llm_model_name,
            messages=[
                {
                    "role": "system",
                    "content": "你是一个记忆整合助手，负责将多条相似记忆合并为精炼的高阶摘要。请严格按照要求的JSON格式返回结果。",
                },
                {"role": "user", "content": prompt},
            ],
            temperature=self.config.llm_temperature,
            timeout=self.config.llm_timeout,
        )
        return response.choices[0].message.content or ""

    @staticmethod
    def _parse_llm_json(response: str) -> dict:
        """解析LLM返回的JSON（单对象）"""
        if not response:
            return {}

        import re

        # 尝试提取JSON代码块
        json_match = re.search(r"```(?:json)?\s*([\s\S]*?)```", response)
        if json_match:
            json_str = json_match.group(1).strip()
        else:
            json_str = response.strip()

        try:
            result = json.loads(json_str)
            if isinstance(result, dict):
                return result
            if isinstance(result, list) and result:
                return result[0] if isinstance(result[0], dict) else {}
            return {}
        except json.JSONDecodeError:
            logger.warning(f"LLM返回的JSON解析失败: {json_str[:200]}")
            return {}
