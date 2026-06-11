"""
长期记忆存储

三存储架构（自动降级）：
- PostgreSQL：存储记忆元数据（全字段）
- Milvus：存储记忆向量（用于语义检索）
- Markdown文件：降级存储（数据库未配置时自动启用）

支持 Agent+用户 双层隔离：
- Agent全局记忆：collection = memory_{agent_id}_global
- 用户专属记忆：collection = memory_{agent_id}_{user_id}

降级策略：
- 当 PostgreSQL / Milvus 不可用时，自动切换到本地 Markdown 文件存储
- 数据结构完全兼容，方便后续迁移到数据库
"""

import asyncio
import json
import time
from typing import List, Optional

import asyncpg
from loguru import logger

from src.rag.config import get_rag_config
from src.rag.memory.config import MemoryConfig, get_memory_config
from src.rag.memory.models import MemoryEntry, MemoryScope, MemoryStatus, MemoryType


class LongTermMemoryStore:
    """长期记忆存储（PostgreSQL + Milvus 双存储，支持 Markdown 文件降级）"""

    def __init__(self, config: Optional[MemoryConfig] = None):
        self.config = config or get_memory_config()
        self._rag_config = get_rag_config()
        self._milvus_client = None  # 懒加载
        self._pg_pool: Optional[asyncpg.Pool] = None  # 懒加载
        self._pg_lock = asyncio.Lock()
        self._dimension = self._rag_config.get("embedding.dimension", 1024)
        self._collection_prefix = self.config.long_term_collection_prefix
        # 降级存储
        self._db_available: Optional[bool] = None  # None=未检测, True=可用, False=不可用
        self._fallback_store = None  # 懒加载 MarkdownFileMemoryStore

    # ==================== 连接管理 ====================

    # ==================== 降级存储管理 ====================

    def _get_fallback_store(self):
        """获取 Markdown 文件降级存储实例（懒加载）"""
        if self._fallback_store is None:
            from src.rag.memory.long_term.markdown_file_store import MarkdownFileMemoryStore
            self._fallback_store = MarkdownFileMemoryStore(self.config)
            logger.warning("长期记忆已切换到本地 Markdown 文件降级存储")
        return self._fallback_store

    def _is_db_available(self) -> bool:
        """检查数据库是否可用（缓存结果，避免重复检测）"""
        if self._db_available is not None:
            return self._db_available
        return True  # 未检测时默认可用，由 _ensure_pg_pool 设置实际状态

    async def _ensure_pg_pool(self):
        """确保PostgreSQL连接池就绪（复用全局共享池，失败时自动降级）"""
        if self._pg_pool is not None:
            return

        async with self._pg_lock:
            if self._pg_pool is not None:
                return

            # 优先复用全局共享连接池
            try:
                from src.rag.metadata_store.postgres_store import get_postgres_store
                store = get_postgres_store()
                self._pg_pool = await store.get_pool()
                await self._ensure_pg_tables()
                self._db_available = True
                logger.info("长期记忆 PostgreSQL 连接池已获取（复用全局共享池）")
            except Exception as e:
                logger.warning(f"获取共享 PostgreSQL 连接池失败，尝试独立创建: {e}")
                # 回退：独立创建连接池
                db_config = self._rag_config.get("metadata_store.postgresql", {})
                conn_params = {
                    "host": db_config.get("host", "localhost"),
                    "port": db_config.get("port", 5432),
                    "user": db_config.get("user", ""),
                    "password": db_config.get("password", ""),
                    "database": db_config.get("database", "rag_metadata"),
                    "min_size": db_config.get("pool_min_size", 5),
                    "max_size": db_config.get("pool_max_size", 20),
                    "connect_timeout": db_config.get("connect_timeout", 10),
                }

                try:
                    self._pg_pool = await asyncpg.create_pool(**conn_params)
                    await self._ensure_pg_tables()
                    self._db_available = True
                    logger.info("长期记忆 PostgreSQL 连接池已独立创建")
                except Exception as e2:
                    logger.error(f"长期记忆 PostgreSQL 连接失败: {e2}")
                    self._db_available = False
                    if self.config.long_term_file_fallback_enabled:
                        logger.warning("PostgreSQL 不可用，自动启用 Markdown 文件降级存储")
                    else:
                        raise

    async def _ensure_pg_tables(self):
        """
        确保必要的表存在:
        - long_term_memories 主表
        - memory_sessions 会话表（供短期记忆持久化）
        - memory_access_logs 访问日志表
        """
        async with self._pg_pool.acquire() as conn:
            # 长期记忆主表
            await conn.execute("""
                CREATE TABLE IF NOT EXISTS long_term_memories (
                    memory_id VARCHAR(64) PRIMARY KEY,
                    memory_type VARCHAR(32) NOT NULL,
                    scope VARCHAR(32) NOT NULL,
                    content TEXT NOT NULL,
                    agent_id VARCHAR(64) NOT NULL,
                    user_id VARCHAR(64) DEFAULT '',
                    session_id VARCHAR(64) DEFAULT '',
                    importance_score FLOAT DEFAULT 0.5,
                    access_count INT DEFAULT 0,
                    decay_factor FLOAT DEFAULT 0.99,
                    created_at BIGINT NOT NULL,
                    updated_at BIGINT NOT NULL,
                    last_accessed_at BIGINT NOT NULL,
                    tags JSONB DEFAULT '[]',
                    related_memory_ids JSONB DEFAULT '[]',
                    metadata JSONB DEFAULT '{}',
                    status VARCHAR(32) DEFAULT 'active'
                )
            """)

            # 索引
            await conn.execute(
                "CREATE INDEX IF NOT EXISTS idx_ltm_agent_id ON long_term_memories(agent_id)"
            )
            await conn.execute(
                "CREATE INDEX IF NOT EXISTS idx_ltm_user_id ON long_term_memories(user_id)"
            )
            await conn.execute(
                "CREATE INDEX IF NOT EXISTS idx_ltm_type ON long_term_memories(memory_type)"
            )
            await conn.execute(
                "CREATE INDEX IF NOT EXISTS idx_ltm_status ON long_term_memories(status)"
            )
            await conn.execute(
                "CREATE INDEX IF NOT EXISTS idx_ltm_importance ON long_term_memories(importance_score DESC)"
            )
            await conn.execute(
                "CREATE INDEX IF NOT EXISTS idx_ltm_created ON long_term_memories(created_at DESC)"
            )
            await conn.execute(
                "CREATE INDEX IF NOT EXISTS idx_ltm_accessed ON long_term_memories(last_accessed_at DESC)"
            )

            # 会话表
            await conn.execute("""
                CREATE TABLE IF NOT EXISTS memory_sessions (
                    session_id VARCHAR(64) PRIMARY KEY,
                    agent_id VARCHAR(64) NOT NULL,
                    user_id VARCHAR(64) NOT NULL,
                    messages JSONB NOT NULL DEFAULT '[]',
                    current_task VARCHAR(256) DEFAULT '',
                    temporary_state JSONB DEFAULT '{}',
                    token_count INT DEFAULT 0,
                    max_tokens INT DEFAULT 8000,
                    created_at BIGINT NOT NULL,
                    last_activity_at BIGINT NOT NULL,
                    status VARCHAR(32) DEFAULT 'active'
                )
            """)

            await conn.execute(
                "CREATE INDEX IF NOT EXISTS idx_ms_agent_id ON memory_sessions(agent_id)"
            )
            await conn.execute(
                "CREATE INDEX IF NOT EXISTS idx_ms_user_id ON memory_sessions(user_id)"
            )
            await conn.execute(
                "CREATE INDEX IF NOT EXISTS idx_ms_status ON memory_sessions(status)"
            )

            # 记忆访问日志表
            await conn.execute("""
                CREATE TABLE IF NOT EXISTS memory_access_logs (
                    id BIGSERIAL PRIMARY KEY,
                    memory_id VARCHAR(64) NOT NULL,
                    user_id VARCHAR(64) NOT NULL,
                    access_time BIGINT NOT NULL,
                    query TEXT DEFAULT '',
                    context VARCHAR(64) DEFAULT 'retrieval'
                )
            """)

            await conn.execute(
                "CREATE INDEX IF NOT EXISTS idx_mal_memory_id ON memory_access_logs(memory_id)"
            )
            await conn.execute(
                "CREATE INDEX IF NOT EXISTS idx_mal_access_time ON memory_access_logs(access_time DESC)"
            )

            logger.debug("长期记忆数据库表检查完成")

    def _get_milvus_client(self):
        """获取Milvus客户端（懒连接，参考现有milvus_store.py）"""
        if self._milvus_client is not None:
            return self._milvus_client

        from src.rag.vector_store.milvus_client_factory import create_milvus_client

        self._milvus_client, target = create_milvus_client(self._rag_config)
        logger.info(f"长期记忆 Milvus 连接成功: {target}")
        return self._milvus_client

    async def _async_get_milvus_client(self):
        """异步获取Milvus客户端"""
        return await asyncio.to_thread(self._get_milvus_client)

    def _collection_name(self, agent_id: str, user_id: str = "") -> str:
        """
        生成Collection名称
        - Agent全局: memory_{agent_id}_global
        - 用户专属: memory_{agent_id}_{user_id}
        """
        if user_id:
            return f"{self._collection_prefix}{agent_id}_{user_id}"
        return f"{self._collection_prefix}{agent_id}_global"

    def _ensure_collection(self, agent_id: str, user_id: str = "") -> None:
        """确保Milvus Collection存在，不存在则创建（HNSW索引，COSINE距离）"""
        client = self._get_milvus_client()
        collection_name = self._collection_name(agent_id, user_id)

        if client.has_collection(collection_name):
            return

        from pymilvus import CollectionSchema, FieldSchema, DataType, Collection

        # 定义 schema
        fields = [
            FieldSchema(name="id", dtype=DataType.VARCHAR, max_length=64, is_primary=True),
            FieldSchema(name="vector", dtype=DataType.FLOAT_VECTOR, dim=self._dimension),
            FieldSchema(name="content", dtype=DataType.VARCHAR, max_length=8192),
            FieldSchema(name="memory_type", dtype=DataType.VARCHAR, max_length=32),
            FieldSchema(name="importance_score", dtype=DataType.FLOAT),
            FieldSchema(name="access_count", dtype=DataType.INT64),
            FieldSchema(name="created_at", dtype=DataType.INT64),
            FieldSchema(name="last_accessed_at", dtype=DataType.INT64),
            FieldSchema(name="tags", dtype=DataType.VARCHAR, max_length=512),
        ]

        schema = CollectionSchema(
            fields=fields,
            description=f"长期记忆 {agent_id}/{user_id or 'global'}",
        )
        collection = Collection(name=collection_name, schema=schema)

        # 创建 HNSW 索引
        index_params = {
            "index_type": "HNSW",
            "metric_type": "COSINE",
            "params": {
                "M": self._rag_config.get("vector_store.hnsw.M", 16),
                "efConstruction": self._rag_config.get("vector_store.hnsw.efConstruction", 256),
            },
        }
        collection.create_index(field_name="vector", index_params=index_params)
        collection.load()

        logger.info(f"长期记忆 Collection 创建成功: {collection_name}")

    # ==================== CRUD ====================

    async def save_memory(self, entry: MemoryEntry) -> str:
        """
        保存记忆到 PG + Milvus（或降级到文件存储）
        - PG存全量元数据
        - Milvus存向量和关键字段
        - 数据库不可用时保存到本地 Markdown 文件
        返回 memory_id
        """
        await self._ensure_pg_pool()

        # 降级到文件存储
        if not self._db_available and self.config.long_term_file_fallback_enabled:
            return await self._get_fallback_store().save_memory(entry)

        now = int(time.time())

        # 写入 PostgreSQL
        async with self._pg_pool.acquire() as conn:
            await conn.execute(
                """
                INSERT INTO long_term_memories (
                    memory_id, memory_type, scope, content,
                    agent_id, user_id, session_id,
                    importance_score, access_count, decay_factor,
                    created_at, updated_at, last_accessed_at,
                    tags, related_memory_ids, metadata, status
                ) VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11, $12, $13, $14, $15, $16, $17)
                ON CONFLICT (memory_id) DO UPDATE SET
                    content = EXCLUDED.content,
                    importance_score = EXCLUDED.importance_score,
                    decay_factor = EXCLUDED.decay_factor,
                    updated_at = EXCLUDED.updated_at,
                    tags = EXCLUDED.tags,
                    related_memory_ids = EXCLUDED.related_memory_ids,
                    metadata = EXCLUDED.metadata,
                    status = EXCLUDED.status
                """,
                entry.memory_id,
                entry.memory_type.value,
                entry.scope.value,
                entry.content,
                entry.agent_id,
                entry.user_id,
                entry.session_id,
                entry.importance_score,
                entry.access_count,
                entry.decay_factor,
                entry.created_at or now,
                entry.updated_at or now,
                entry.last_accessed_at or now,
                json.dumps(entry.tags, ensure_ascii=False),
                json.dumps(entry.related_memory_ids, ensure_ascii=False),
                json.dumps(entry.metadata, ensure_ascii=False),
                entry.status.value,
            )

        # 写入 Milvus（需要 embedding）
        if entry.embedding:
            user_id = entry.user_id if entry.scope == MemoryScope.USER_SPECIFIC else ""
            # 使用异步方式执行同步操作，避免阻塞事件循环
            await asyncio.to_thread(self._ensure_collection, entry.agent_id, user_id)

            client = await self._async_get_milvus_client()
            collection_name = self._collection_name(entry.agent_id, user_id)

            data = {
                "id": entry.memory_id,
                "vector": entry.embedding,
                "content": entry.content,
                "memory_type": entry.memory_type.value,
                "importance_score": entry.importance_score,
                "access_count": entry.access_count,
                "created_at": entry.created_at or now,
                "last_accessed_at": entry.last_accessed_at or now,
                "tags": ",".join(entry.tags),
            }
            await asyncio.to_thread(client.insert, collection_name=collection_name, data=[data])

        logger.debug(f"长期记忆已保存: {entry.memory_id} (type={entry.memory_type.value})")
        return entry.memory_id

    async def get_memory(self, memory_id: str) -> Optional[MemoryEntry]:
        """从PG获取单条记忆（降级时从文件读取）"""
        await self._ensure_pg_pool()

        if not self._db_available and self.config.long_term_file_fallback_enabled:
            return await self._get_fallback_store().get_memory(memory_id)

        async with self._pg_pool.acquire() as conn:
            record = await conn.fetchrow(
                """
                SELECT memory_id, memory_type, scope, content,
                    agent_id, user_id, session_id,
                    importance_score, access_count, decay_factor,
                    created_at, updated_at, last_accessed_at,
                    tags, related_memory_ids, metadata, status
                FROM long_term_memories WHERE memory_id = $1
                """,
                memory_id,
            )

            if not record:
                return None

            return self._record_to_entry(record)

    async def search_memories(
        self,
        query_embedding: List[float],
        agent_id: str,
        user_id: str = "",
        memory_types: Optional[List[MemoryType]] = None,
        top_k: int = 10,
        include_global: bool = True,
    ) -> List[dict]:
        """
        向量检索记忆（降级时使用文本匹配）
        - 在用户专属collection中检索
        - 如果 include_global=True，也在Agent全局collection中检索
        - 合并结果按分数排序
        """
        await self._ensure_pg_pool()

        if not self._db_available and self.config.long_term_file_fallback_enabled:
            return await self._get_fallback_store().search_memories(
                query_embedding=query_embedding,
                agent_id=agent_id,
                user_id=user_id,
                memory_types=memory_types,
                top_k=top_k,
                include_global=include_global,
            )
        client = await self._async_get_milvus_client()
        search_params = {
            "metric_type": "COSINE",
            "params": {
                "ef": self._rag_config.get("vector_store.search_params.ef", 128),
            },
        }

        all_results = []

        # 构建过滤表达式
        filter_expr = ""
        if memory_types:
            type_values = [mt.value for mt in memory_types]
            if len(type_values) == 1:
                filter_expr = f'memory_type == "{type_values[0]}"'
            else:
                type_str = ", ".join(f'"{t}"' for t in type_values)
                filter_expr = f"memory_type in [{type_str}]"

        # 在用户专属collection中检索
        if user_id:
            user_collection = self._collection_name(agent_id, user_id)
            has_collection = await asyncio.to_thread(client.has_collection, user_collection)
            if has_collection:
                await asyncio.to_thread(self._ensure_collection, agent_id, user_id)
                results = await asyncio.to_thread(
                    client.search,
                    collection_name=user_collection,
                    data=[query_embedding],
                    limit=top_k,
                    output_fields=[
                        "id", "content", "memory_type",
                        "importance_score", "access_count",
                        "created_at", "last_accessed_at", "tags",
                    ],
                    search_params=search_params,
                    filter=filter_expr if filter_expr else None,
                )
                if results and results[0]:
                    for hit in results[0]:
                        result = self._format_search_hit(hit)
                        result["scope"] = "user_specific"
                        all_results.append(result)

        # 在Agent全局collection中检索
        if include_global:
            global_collection = self._collection_name(agent_id, "")
            has_collection = await asyncio.to_thread(client.has_collection, global_collection)
            if has_collection:
                results = await asyncio.to_thread(
                    client.search,
                    collection_name=global_collection,
                    data=[query_embedding],
                    limit=top_k,
                    output_fields=[
                        "id", "content", "memory_type",
                        "importance_score", "access_count",
                        "created_at", "last_accessed_at", "tags",
                    ],
                    search_params=search_params,
                    filter=filter_expr if filter_expr else None,
                )
                if results and results[0]:
                    for hit in results[0]:
                        result = self._format_search_hit(hit)
                        result["scope"] = "agent_global"
                        all_results.append(result)

        # 合并结果按分数排序
        all_results.sort(key=lambda x: x["score"], reverse=True)
        return all_results[:top_k]

    async def update_access(self, memory_id: str) -> None:
        """更新访问统计：access_count+1, last_accessed_at=now

        仅更新PG（PG为元数据主存储），Milvus中的access_count为辅助字段，
        可在定期整合时同步，无需每次访问都更新向量库。
        降级时更新本地文件。
        """
        await self._ensure_pg_pool()

        if not self._db_available and self.config.long_term_file_fallback_enabled:
            return await self._get_fallback_store().update_access(memory_id)
        now = int(time.time())

        async with self._pg_pool.acquire() as conn:
            await conn.execute(
                """
                UPDATE long_term_memories
                SET access_count = access_count + 1,
                    last_accessed_at = $1,
                    updated_at = $1
                WHERE memory_id = $2
                """,
                now,
                memory_id,
            )

        logger.debug(f"记忆访问统计已更新: {memory_id}")

    async def update_memory(self, memory_id: str, **kwargs) -> None:
        """更新记忆字段（importance_score, tags, status等）"""
        await self._ensure_pg_pool()

        if not self._db_available and self.config.long_term_file_fallback_enabled:
            return await self._get_fallback_store().update_memory(memory_id, **kwargs)

        now = int(time.time())

        # 构建动态 UPDATE 语句（仅允许白名单字段）
        allowed_fields = {
            "importance_score", "decay_factor", "tags",
            "related_memory_ids", "metadata", "status", "content",
        }
        updates = {}
        for key, value in kwargs.items():
            if key in allowed_fields:
                updates[key] = value

        if not updates:
            logger.warning(f"无可更新字段: {memory_id}")
            return

        # 构建 SET 子句（字段名来自白名单，无注入风险）
        set_clauses = ["updated_at = $1"]
        params: list = [now]
        param_idx = 2

        for key, value in updates.items():
            if key in ("tags", "related_memory_ids", "metadata"):
                set_clauses.append(f"{key} = ${param_idx}")
                params.append(json.dumps(value, ensure_ascii=False))
            elif key == "status" and isinstance(value, MemoryStatus):
                set_clauses.append(f"{key} = ${param_idx}")
                params.append(value.value)
            else:
                set_clauses.append(f"{key} = ${param_idx}")
                params.append(value)
            param_idx += 1

        params.append(memory_id)
        sql = f"""
            UPDATE long_term_memories
            SET {', '.join(set_clauses)}
            WHERE memory_id = ${param_idx}
        """

        async with self._pg_pool.acquire() as conn:
            await conn.execute(sql, *params)

        logger.debug(f"记忆已更新: {memory_id} fields={list(updates.keys())}")

    async def delete_memory(self, memory_id: str) -> None:
        """删除记忆（PG + Milvus，或文件存储）"""
        await self._ensure_pg_pool()

        if not self._db_available and self.config.long_term_file_fallback_enabled:
            return await self._get_fallback_store().delete_memory(memory_id)

        # 先获取归属信息，用于删除 Milvus 中的数据
        async with self._pg_pool.acquire() as conn:
            record = await conn.fetchrow(
                "SELECT agent_id, user_id, scope FROM long_term_memories WHERE memory_id = $1",
                memory_id,
            )

        # 删除 PG 记录
        async with self._pg_pool.acquire() as conn:
            await conn.execute(
                "DELETE FROM long_term_memories WHERE memory_id = $1",
                memory_id,
            )

        # 删除 Milvus 记录
        if record:
            user_id = record["user_id"] if record["scope"] == "user_specific" else ""
            collection_name = self._collection_name(record["agent_id"], user_id)
            client = await self._async_get_milvus_client()
            has_collection = await asyncio.to_thread(client.has_collection, collection_name)
            if has_collection:
                await asyncio.to_thread(
                    client.delete,
                    collection_name=collection_name,
                    filter=f'id == "{memory_id}"',
                )

        logger.debug(f"长期记忆已删除: {memory_id}")

    async def list_memories(
        self,
        agent_id: str,
        user_id: str = "",
        memory_type: Optional[MemoryType] = None,
        status: Optional[MemoryStatus] = None,
        limit: int = 50,
        offset: int = 0,
    ) -> List[MemoryEntry]:
        """列出记忆（从PG查询，支持过滤；降级时从文件索引读取）"""
        await self._ensure_pg_pool()

        if not self._db_available and self.config.long_term_file_fallback_enabled:
            return await self._get_fallback_store().list_memories(
                agent_id=agent_id,
                user_id=user_id,
                memory_type=memory_type,
                status=status,
                limit=limit,
                offset=offset,
            )

        conditions = ["agent_id = $1"]
        params: list = [agent_id]
        param_idx = 2

        if user_id:
            conditions.append(f"user_id = ${param_idx}")
            params.append(user_id)
            param_idx += 1

        if memory_type:
            conditions.append(f"memory_type = ${param_idx}")
            params.append(memory_type.value)
            param_idx += 1

        if status:
            conditions.append(f"status = ${param_idx}")
            params.append(status.value)
            param_idx += 1

        where_clause = " AND ".join(conditions)
        params.extend([limit, offset])

        sql = f"""
            SELECT memory_id, memory_type, scope, content,
                agent_id, user_id, session_id,
                importance_score, access_count, decay_factor,
                created_at, updated_at, last_accessed_at,
                tags, related_memory_ids, metadata, status
            FROM long_term_memories
            WHERE {where_clause}
            ORDER BY created_at DESC
            LIMIT ${param_idx} OFFSET ${param_idx + 1}
        """

        async with self._pg_pool.acquire() as conn:
            records = await conn.fetch(sql, *params)

        return [self._record_to_entry(r) for r in records]

    async def get_memories_for_consolidation(
        self,
        agent_id: str,
        user_id: str = "",
        limit: int = 50,
    ) -> List[MemoryEntry]:
        """获取待整合的记忆（status=active，按created_at排序）"""
        await self._ensure_pg_pool()

        if not self._db_available and self.config.long_term_file_fallback_enabled:
            return await self._get_fallback_store().get_memories_for_consolidation(
                agent_id=agent_id, user_id=user_id, limit=limit,
            )

        if user_id:
            sql = """
                SELECT memory_id, memory_type, scope, content,
                    agent_id, user_id, session_id,
                    importance_score, access_count, decay_factor,
                    created_at, updated_at, last_accessed_at,
                    tags, related_memory_ids, metadata, status
                FROM long_term_memories
                WHERE agent_id = $1 AND user_id = $2 AND status = 'active'
                ORDER BY created_at ASC
                LIMIT $3
            """
            async with self._pg_pool.acquire() as conn:
                records = await conn.fetch(sql, agent_id, user_id, limit)
        else:
            sql = """
                SELECT memory_id, memory_type, scope, content,
                    agent_id, user_id, session_id,
                    importance_score, access_count, decay_factor,
                    created_at, updated_at, last_accessed_at,
                    tags, related_memory_ids, metadata, status
                FROM long_term_memories
                WHERE agent_id = $1 AND status = 'active'
                ORDER BY created_at ASC
                LIMIT $2
            """
            async with self._pg_pool.acquire() as conn:
                records = await conn.fetch(sql, agent_id, limit)

        return [self._record_to_entry(r) for r in records]

    async def get_expired_memories(
        self,
        agent_id: str,
        user_id: str = "",
        max_age_days: int = 90,
        min_importance: float = 0.1,
    ) -> List[MemoryEntry]:
        """获取过期记忆（超龄且低重要性）"""
        await self._ensure_pg_pool()

        if not self._db_available and self.config.long_term_file_fallback_enabled:
            return await self._get_fallback_store().get_expired_memories(
                agent_id=agent_id,
                user_id=user_id,
                max_age_days=max_age_days,
                min_importance=min_importance,
            )

        cutoff_time = int(time.time()) - (max_age_days * 86400)

        if user_id:
            sql = """
                SELECT memory_id, memory_type, scope, content,
                    agent_id, user_id, session_id,
                    importance_score, access_count, decay_factor,
                    created_at, updated_at, last_accessed_at,
                    tags, related_memory_ids, metadata, status
                FROM long_term_memories
                WHERE agent_id = $1 AND user_id = $2
                    AND created_at < $3
                    AND importance_score < $4
                    AND status = 'active'
                ORDER BY importance_score ASC, created_at ASC
            """
            async with self._pg_pool.acquire() as conn:
                records = await conn.fetch(sql, agent_id, user_id, cutoff_time, min_importance)
        else:
            sql = """
                SELECT memory_id, memory_type, scope, content,
                    agent_id, user_id, session_id,
                    importance_score, access_count, decay_factor,
                    created_at, updated_at, last_accessed_at,
                    tags, related_memory_ids, metadata, status
                FROM long_term_memories
                WHERE agent_id = $1
                    AND created_at < $2
                    AND importance_score < $3
                    AND status = 'active'
                ORDER BY importance_score ASC, created_at ASC
            """
            async with self._pg_pool.acquire() as conn:
                records = await conn.fetch(sql, agent_id, cutoff_time, min_importance)

        return [self._record_to_entry(r) for r in records]

    # ==================== 辅助方法 ====================

    @staticmethod
    def _record_to_entry(record) -> MemoryEntry:
        """将PG记录转为MemoryEntry"""
        tags = record["tags"] if isinstance(record["tags"], list) else json.loads(record["tags"] or "[]")
        related = record["related_memory_ids"] if isinstance(record["related_memory_ids"], list) else json.loads(record["related_memory_ids"] or "[]")
        metadata = record["metadata"] if isinstance(record["metadata"], dict) else json.loads(record["metadata"] or "{}")

        return MemoryEntry(
            memory_id=record["memory_id"],
            memory_type=MemoryType(record["memory_type"]),
            scope=MemoryScope(record["scope"]),
            content=record["content"],
            agent_id=record["agent_id"],
            user_id=record["user_id"] or "",
            session_id=record["session_id"] or "",
            importance_score=record["importance_score"],
            access_count=record["access_count"],
            decay_factor=record["decay_factor"],
            created_at=record["created_at"],
            updated_at=record["updated_at"],
            last_accessed_at=record["last_accessed_at"],
            tags=tags,
            related_memory_ids=related,
            metadata=metadata,
            status=MemoryStatus(record["status"]),
        )

    @staticmethod
    def _format_search_hit(hit: dict) -> dict:
        """格式化Milvus检索结果"""
        entity = hit.get("entity", {})
        return {
            "memory_id": entity.get("id", ""),
            "score": hit.get("distance", 0.0),
            "content": entity.get("content", ""),
            "memory_type": entity.get("memory_type", ""),
            "importance_score": entity.get("importance_score", 0.0),
            "access_count": entity.get("access_count", 0),
            "created_at": entity.get("created_at", 0),
            "last_accessed_at": entity.get("last_accessed_at", 0),
            "tags": entity.get("tags", ""),
        }

    async def close(self):
        """关闭连接（含降级存储）"""
        if self._pg_pool:
            await self._pg_pool.close()
            self._pg_pool = None
            logger.info("长期记忆 PostgreSQL 连接池已关闭")

        if self._milvus_client:
            await asyncio.to_thread(self._milvus_client.close)
            self._milvus_client = None
            logger.info("长期记忆 Milvus 连接已关闭")

        if self._fallback_store:
            await self._fallback_store.close()
            self._fallback_store = None

