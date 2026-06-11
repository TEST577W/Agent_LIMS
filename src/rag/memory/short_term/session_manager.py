"""
短期记忆 - 会话管理器

管理Agent与用户的交互会话，包括：
- 会话创建/获取/关闭
- 消息添加与Token追踪
- 上下文压缩触发
- 会话过期清理

存储层级：内存缓存 → Redis → PostgreSQL
"""

import asyncio
import json
import time
from typing import Dict, List, Optional

from loguru import logger

from src.rag.memory.config import MemoryConfig, get_memory_config
from src.rag.memory.models import SessionContext, SessionStatus
from src.rag.memory.short_term.context_compressor import ContextCompressor


class SessionManager:
    """会话生命周期管理器"""

    _MAX_CACHE_SIZE = 10000  # 内存缓存最大会话数

    def __init__(self, config: Optional[MemoryConfig] = None):
        self.config = config or get_memory_config()

        # 内存缓存 {session_id: SessionContext}
        self._cache: Dict[str, SessionContext] = {}

        # Redis 连接（懒加载）
        self._redis = None
        self._redis_lock = asyncio.Lock()

        # PostgreSQL 连接池（复用全局共享池）
        self._pg_pool = None
        self._pg_lock = asyncio.Lock()

        # 上下文压缩器
        self._compressor = ContextCompressor(self.config)

        # Token 估算器
        self._tiktoken_encoder = None

        logger.debug("会话管理器初始化完成")

    # ==================== 会话生命周期 ====================

    async def create_session(self, agent_id: str, user_id: str) -> SessionContext:
        """
        创建新会话，存入内存缓存

        Args:
            agent_id: Agent 标识
            user_id: 用户标识

        Returns:
            新创建的 SessionContext
        """
        session = SessionContext(
            agent_id=agent_id,
            user_id=user_id,
            max_tokens=self.config.short_term_max_tokens,
            status=SessionStatus.ACTIVE,
        )

        self._cache[session.session_id] = session
        logger.info(f"会话已创建: session_id={session.session_id}, agent={agent_id}, user={user_id}")

        # 检查缓存上限
        if len(self._cache) > self._MAX_CACHE_SIZE:
            logger.warning(f"会话缓存达到上限 {self._MAX_CACHE_SIZE}，触发过期清理")
            asyncio.create_task(self.cleanup_expired_sessions())

        # 异步缓存到 Redis
        try:
            await self._persist_to_redis(session)
        except Exception as e:
            logger.warning(f"会话缓存到Redis失败（不影响主流程）: {e}")

        return session

    async def get_session(self, session_id: str) -> Optional[SessionContext]:
        """
        获取会话（内存→Redis→PG三级查找）

        Args:
            session_id: 会话ID

        Returns:
            SessionContext 或 None
        """
        # 第一级：内存缓存
        session = self._cache.get(session_id)
        if session is not None:
            return session

        # 第二级：Redis
        try:
            session = await self._load_from_redis(session_id)
            if session is not None:
                # 回填内存缓存
                self._cache[session_id] = session
                return session
        except Exception as e:
            logger.warning(f"从Redis加载会话失败: {e}")

        # 第三级：PostgreSQL
        try:
            session = await self._load_from_db(session_id)
            if session is not None:
                # 回填内存缓存和Redis
                self._cache[session_id] = session
                try:
                    await self._persist_to_redis(session)
                except Exception:
                    pass
                return session
        except Exception as e:
            logger.warning(f"从PostgreSQL加载会话失败: {e}")

        logger.debug(f"会话未找到: session_id={session_id}")
        return None

    async def add_message(
        self,
        session_id: str,
        role: str,
        content: str,
        metadata: Optional[dict] = None,
    ) -> SessionContext:
        """
        添加消息到会话
        - 估算Token数
        - 检查是否达到压缩阈值
        - 达到阈值时自动调用 ContextCompressor
        - 更新 last_activity_at

        Args:
            session_id: 会话ID
            role: 消息角色 (user/assistant/system)
            content: 消息内容
            metadata: 可选元数据

        Returns:
            更新后的 SessionContext

        Raises:
            ValueError: 会话不存在或已关闭
        """
        session = await self.get_session(session_id)
        if session is None:
            raise ValueError(f"会话不存在: {session_id}")
        if session.status == SessionStatus.CLOSED:
            raise ValueError(f"会话已关闭: {session_id}")

        # 构建消息
        message = {
            "role": role,
            "content": content,
            "timestamp": int(time.time()),
        }
        if metadata:
            message["metadata"] = metadata

        # 添加消息并估算Token
        session.messages.append(message)
        msg_tokens = self._estimate_tokens(content)
        session.token_count += msg_tokens

        # 更新活跃时间
        session.last_activity_at = int(time.time())

        # 检查是否达到压缩阈值
        threshold = self.config.short_term_compression_threshold
        max_tokens = session.max_tokens

        if session.token_count >= int(max_tokens * threshold):
            logger.info(
                f"会话Token达到压缩阈值: session_id={session_id}, "
                f"tokens={session.token_count}, threshold={threshold}, max={max_tokens}"
            )
            # 执行压缩
            compressed_msgs, new_token_count = await self._compressor.compress(
                messages=session.messages,
                max_tokens=max_tokens,
                current_token_count=session.token_count,
            )
            session.messages = compressed_msgs
            session.token_count = new_token_count

        # 检查消息数上限
        max_messages = self.config.short_term_max_messages
        if len(session.messages) > max_messages:
            # 保留摘要消息和最近的消息
            summary_msgs = [m for m in session.messages if m.get("is_summary")]
            non_summary_msgs = [m for m in session.messages if not m.get("is_summary")]
            keep_count = max_messages - len(summary_msgs)
            if keep_count > 0:
                session.messages = summary_msgs + non_summary_msgs[-keep_count:]
            else:
                session.messages = non_summary_msgs[-max_messages:]
            session.token_count = sum(
                self._estimate_tokens(m.get("content", "")) for m in session.messages
            )

        # 更新缓存
        self._cache[session_id] = session

        # 异步同步到 Redis
        try:
            await self._persist_to_redis(session)
        except Exception as e:
            logger.warning(f"会话同步到Redis失败（不影响主流程）: {e}")

        return session

    async def close_session(self, session_id: str) -> SessionContext:
        """
        关闭会话
        - 标记状态为 CLOSED
        - 持久化到 PostgreSQL（用于后续长期记忆提取）
        - 从内存缓存移除

        Args:
            session_id: 会话ID

        Returns:
            关闭后的 SessionContext

        Raises:
            ValueError: 会话不存在
        """
        session = await self.get_session(session_id)
        if session is None:
            raise ValueError(f"会话不存在: {session_id}")

        # 标记关闭
        session.status = SessionStatus.CLOSED
        session.last_activity_at = int(time.time())

        # 持久化到 PostgreSQL
        try:
            await self._persist_to_db(session)
            logger.info(f"会话已持久化到PostgreSQL: session_id={session_id}")
        except Exception as e:
            logger.error(f"会话持久化到PostgreSQL失败: {e}")

        # 从Redis移除
        try:
            await self._remove_from_redis(session_id)
        except Exception as e:
            logger.warning(f"从Redis移除会话失败: {e}")

        # 从内存缓存移除
        self._cache.pop(session_id, None)

        logger.info(f"会话已关闭: session_id={session_id}, 消息数={len(session.messages)}")
        return session

    # ==================== 上下文获取 ====================

    async def get_context_for_prompt(
        self,
        session_id: str,
        max_tokens: Optional[int] = None,
    ) -> List[dict]:
        """
        获取适配Token窗口的上下文消息列表
        - 从最新消息开始向前，累计Token直到超限
        - 返回能放入窗口的消息子集

        Args:
            session_id: 会话ID
            max_tokens: 可选Token上限，默认使用会话的 max_tokens

        Returns:
            消息列表（dict格式，兼容 OpenAI Chat API）
        """
        session = await self.get_session(session_id)
        if session is None:
            return []

        token_limit = max_tokens or session.max_tokens

        # 从最新消息向前累计
        result = []
        token_count = 0

        for msg in reversed(session.messages):
            msg_tokens = self._estimate_tokens(msg.get("content", ""))
            if token_count + msg_tokens > token_limit:
                break
            result.insert(0, msg)
            token_count += msg_tokens

        # 如果截断了部分消息，在开头添加截断标记
        if len(result) < len(session.messages):
            has_summary_at_start = result and result[0].get("is_summary")
            if not has_summary_at_start:
                truncated_marker = {
                    "role": "system",
                    "content": "[Earlier conversation truncated]",
                    "is_summary": True,
                    "timestamp": int(time.time()),
                }
                result.insert(0, truncated_marker)

        return result

    # ==================== 会话过期清理 ====================

    async def cleanup_expired_sessions(self) -> int:
        """
        清理过期的活跃会话

        Returns:
            清理的会话数量
        """
        ttl = self.config.short_term_session_ttl
        now = int(time.time())
        expired_ids = []

        for session_id, session in list(self._cache.items()):
            if session.status == SessionStatus.ACTIVE:
                if now - session.last_activity_at > ttl:
                    expired_ids.append(session_id)

        cleaned = 0
        for session_id in expired_ids:
            try:
                await self.close_session(session_id)
                cleaned += 1
            except Exception as e:
                logger.warning(f"清理过期会话失败: session_id={session_id}, error={e}")

        if cleaned > 0:
            logger.info(f"已清理过期会话: {cleaned}个")

        return cleaned

    # ==================== Token 估算 ====================

    def _estimate_tokens(self, text: str) -> int:
        """
        估算Token数（使用tiktoken或简单字符数估算）

        优先使用 tiktoken cl100k_base 编码器，
        失败时 fallback 到字符数/4 估算。
        """
        if not text:
            return 0

        # 尝试 tiktoken
        if self._tiktoken_encoder is not None:
            try:
                return len(self._tiktoken_encoder.encode(text))
            except Exception:
                self._tiktoken_encoder = None

        # 懒加载 tiktoken
        try:
            import tiktoken
            self._tiktoken_encoder = tiktoken.get_encoding("cl100k_base")
            return len(self._tiktoken_encoder.encode(text))
        except Exception:
            logger.debug("tiktoken不可用，使用字符数/4估算Token")
            # fallback: 字符数/4 估算
            return len(text) // 4

    # ==================== Redis 持久化 ====================

    async def _persist_to_redis(self, session: SessionContext) -> None:
        """将会话缓存到Redis"""
        redis = await self._get_redis()
        if redis is None:
            return

        key = f"session:{session.session_id}"
        ttl = self.config.short_term_session_ttl

        # 序列化 SessionContext
        data = self._serialize_session(session)
        await redis.set(key, json.dumps(data, ensure_ascii=False), ex=ttl)
        logger.debug(f"会话已缓存到Redis: session_id={session.session_id}, TTL={ttl}s")

    async def _load_from_redis(self, session_id: str) -> Optional[SessionContext]:
        """从Redis加载会话"""
        redis = await self._get_redis()
        if redis is None:
            return None

        key = f"session:{session_id}"
        raw = await redis.get(key)
        if raw is None:
            return None

        data = json.loads(raw)
        return self._deserialize_session(data)

    async def _remove_from_redis(self, session_id: str) -> None:
        """从Redis移除会话"""
        redis = await self._get_redis()
        if redis is None:
            return

        key = f"session:{session_id}"
        await redis.delete(key)
        logger.debug(f"会话已从Redis移除: session_id={session_id}")

    async def _get_redis(self):
        """获取Redis连接（懒加载）"""
        if self._redis is not None:
            return self._redis

        async with self._redis_lock:
            if self._redis is not None:
                return self._redis

            try:
                import redis.asyncio as aioredis

                redis_config = self.config._config.get("cache.redis", {})
                redis_url = self._build_redis_url(redis_config)

                self._redis = aioredis.from_url(
                    redis_url,
                    decode_responses=True,
                    socket_connect_timeout=5,
                    socket_timeout=5,
                )
                # 验证连接
                await self._redis.ping()
                logger.info("Redis连接已建立（会话管理器）")
            except Exception as e:
                logger.warning(f"Redis连接失败，将仅使用内存缓存: {e}")
                self._redis = None

        return self._redis

    def _build_redis_url(self, redis_config: dict) -> str:
        """构建Redis连接URL"""
        host = redis_config.get("host", "localhost")
        port = redis_config.get("port", 6379)
        password = redis_config.get("password", "")
        db = redis_config.get("db", 0)

        if password:
            return f"redis://:{password}@{host}:{port}/{db}"
        return f"redis://{host}:{port}/{db}"

    # ==================== PostgreSQL 持久化 ====================

    async def _persist_to_db(self, session: SessionContext) -> None:
        """将会话持久化到PostgreSQL（使用asyncpg）"""
        pool = await self._get_pg_pool()
        if pool is None:
            return

        async with pool.acquire() as conn:
            await self._ensure_session_table(conn)
            await conn.execute(
                """
                INSERT INTO sessions (
                    session_id, agent_id, user_id, messages, current_task,
                    temporary_state, token_count, max_tokens,
                    created_at, last_activity_at, status
                ) VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11)
                ON CONFLICT (session_id) DO UPDATE SET
                    messages = EXCLUDED.messages,
                    current_task = EXCLUDED.current_task,
                    temporary_state = EXCLUDED.temporary_state,
                    token_count = EXCLUDED.token_count,
                    last_activity_at = EXCLUDED.last_activity_at,
                    status = EXCLUDED.status
                """,
                session.session_id,
                session.agent_id,
                session.user_id,
                json.dumps(session.messages, ensure_ascii=False),
                session.current_task,
                json.dumps(session.temporary_state, ensure_ascii=False),
                session.token_count,
                session.max_tokens,
                session.created_at,
                session.last_activity_at,
                session.status.value,
            )
        logger.debug(f"会话已持久化到PostgreSQL: session_id={session.session_id}")

    async def _load_from_db(self, session_id: str) -> Optional[SessionContext]:
        """从PostgreSQL加载会话"""
        pool = await self._get_pg_pool()
        if pool is None:
            return None

        async with pool.acquire() as conn:
            await self._ensure_session_table(conn)
            record = await conn.fetchrow(
                """
                SELECT session_id, agent_id, user_id, messages, current_task,
                    temporary_state, token_count, max_tokens,
                    created_at, last_activity_at, status
                FROM sessions WHERE session_id = $1
                """,
                session_id,
            )

            if record is None:
                return None

            return SessionContext(
                session_id=record["session_id"],
                agent_id=record["agent_id"],
                user_id=record["user_id"],
                messages=json.loads(record["messages"]) if record["messages"] else [],
                current_task=record["current_task"],
                temporary_state=json.loads(record["temporary_state"]) if record["temporary_state"] else {},
                token_count=record["token_count"],
                max_tokens=record["max_tokens"],
                created_at=record["created_at"],
                last_activity_at=record["last_activity_at"],
                status=SessionStatus(record["status"]),
            )

    async def _get_pg_pool(self):
        """获取PostgreSQL连接池（复用全局共享池）"""
        if self._pg_pool is not None:
            return self._pg_pool

        async with self._pg_lock:
            if self._pg_pool is not None:
                return self._pg_pool

            try:
                from src.rag.metadata_store.postgres_store import get_postgres_store
                store = get_postgres_store()
                self._pg_pool = await store.get_pool()
                logger.info("PostgreSQL连接池已获取（复用全局共享池）")
            except Exception as e:
                logger.warning(f"获取共享PostgreSQL连接池失败，尝试独立创建: {e}")
                try:
                    import asyncpg
                    db_config = self.config._config.get("metadata_store.postgresql", {})
                    conn_params = {
                        "host": db_config.get("host", "localhost"),
                        "port": db_config.get("port", 5432),
                        "user": db_config.get("user", ""),
                        "password": db_config.get("password", ""),
                        "database": db_config.get("database", "rag_metadata"),
                        "min_size": 2,
                        "max_size": 5,
                        "connect_timeout": db_config.get("connect_timeout", 10),
                    }
                    self._pg_pool = await asyncpg.create_pool(**conn_params)
                    logger.info("PostgreSQL连接池已独立创建（会话管理器）")
                except Exception as e2:
                    logger.warning(f"PostgreSQL连接失败，将仅使用内存缓存和Redis: {e2}")
                    self._pg_pool = None

        return self._pg_pool

    async def _ensure_session_table(self, conn) -> None:
        """确保 sessions 表存在"""
        await conn.execute(
            """
            CREATE TABLE IF NOT EXISTS sessions (
                session_id TEXT PRIMARY KEY,
                agent_id TEXT NOT NULL,
                user_id TEXT NOT NULL,
                messages JSONB DEFAULT '[]',
                current_task TEXT DEFAULT NULL,
                temporary_state JSONB DEFAULT '{}',
                token_count INTEGER DEFAULT 0,
                max_tokens INTEGER DEFAULT 8000,
                created_at BIGINT NOT NULL,
                last_activity_at BIGINT NOT NULL,
                status TEXT DEFAULT 'active'
            )
            """
        )

    # ==================== 序列化工具 ====================

    def _serialize_session(self, session: SessionContext) -> dict:
        """将 SessionContext 序列化为可JSON化的dict"""
        return {
            "session_id": session.session_id,
            "agent_id": session.agent_id,
            "user_id": session.user_id,
            "messages": session.messages,
            "current_task": session.current_task,
            "temporary_state": session.temporary_state,
            "token_count": session.token_count,
            "max_tokens": session.max_tokens,
            "created_at": session.created_at,
            "last_activity_at": session.last_activity_at,
            "status": session.status.value,
        }

    def _deserialize_session(self, data: dict) -> SessionContext:
        """从dict反序列化为 SessionContext"""
        return SessionContext(
            session_id=data["session_id"],
            agent_id=data["agent_id"],
            user_id=data["user_id"],
            messages=data.get("messages", []),
            current_task=data.get("current_task"),
            temporary_state=data.get("temporary_state", {}),
            token_count=data.get("token_count", 0),
            max_tokens=data.get("max_tokens", 8000),
            created_at=data.get("created_at", int(time.time())),
            last_activity_at=data.get("last_activity_at", int(time.time())),
            status=SessionStatus(data.get("status", "active")),
        )

    # ==================== 资源清理 ====================

    async def shutdown(self) -> None:
        """关闭所有连接，释放资源"""
        # 关闭 Redis
        if self._redis is not None:
            try:
                await self._redis.close()
                logger.info("Redis连接已关闭（会话管理器）")
            except Exception as e:
                logger.warning(f"关闭Redis连接失败: {e}")
            self._redis = None

        # 关闭 PostgreSQL 连接池
        if self._pg_pool is not None:
            try:
                await self._pg_pool.close()
                logger.info("PostgreSQL连接池已关闭（会话管理器）")
            except Exception as e:
                logger.warning(f"关闭PostgreSQL连接池失败: {e}")
            self._pg_pool = None

        # 清空内存缓存
        self._cache.clear()
        logger.info("会话管理器资源已释放")
