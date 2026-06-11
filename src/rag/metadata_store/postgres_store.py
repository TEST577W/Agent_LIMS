"""
PostgreSQL 元数据存储实现

提供知识库和文档元数据的持久化存储
"""

import asyncio
import time
from typing import Any, Dict, List, Optional

import asyncpg
from loguru import logger

from src.rag.config import get_rag_config
from src.rag.knowledge_base.models import Document, DocumentStatus, KnowledgeBase, KnowledgeBaseStatus


class PostgresMetadataStore:
    """PostgreSQL 元数据存储"""

    def __init__(self, config=None):
        self.config = config or get_rag_config()
        self._pool: Optional[asyncpg.Pool] = None
        self._lock = asyncio.Lock()

    async def connect(self):
        """建立数据库连接池"""
        if self._pool is not None:
            return

        async with self._lock:
            if self._pool is not None:
                return

            db_config = self.config.get("metadata_store.postgresql", {})
            conn_params = {
                "host": db_config.get("host", "localhost"),
                "port": db_config.get("port", 5432),
                "user": db_config.get("user", ""),
                "password": db_config.get("password", ""),
                "database": db_config.get("database", "rag_metadata"),
                "min_size": db_config.get("pool_min_size", 5),
                "max_size": db_config.get("pool_max_size", 20),
                "timeout": db_config.get("connect_timeout", 10),
                "server_settings": {
                    "statement_timeout": str(int(db_config.get("statement_timeout", 30)) * 1000),
                },
            }

            try:
                await self._ensure_database_exists(conn_params)
                self._pool = await asyncpg.create_pool(**conn_params)
                await self._ensure_tables()
                logger.info("PostgreSQL 连接池已创建")
            except Exception as e:
                self._pool = None
                logger.error(f"PostgreSQL 连接失败: {e}")
                raise

    async def _ensure_database_exists(self, conn_params: Dict[str, Any]) -> None:
        """确保目标 PostgreSQL 数据库存在。"""
        target_database = conn_params.get("database", "rag_metadata")
        maintenance_database = self.config.get("metadata_store.postgresql.maintenance_database", "postgres")

        admin_params = {
            "host": conn_params.get("host", "localhost"),
            "port": conn_params.get("port", 5432),
            "user": conn_params.get("user", ""),
            "password": conn_params.get("password", ""),
            "database": maintenance_database,
            "timeout": conn_params.get("timeout", 10),
        }

        conn = None
        try:
            conn = await asyncpg.connect(**admin_params)
            exists = await conn.fetchval(
                "SELECT 1 FROM pg_database WHERE datname = $1",
                target_database,
            )
            if exists:
                return

            quoted_database = self._quote_identifier(target_database)
            await conn.execute(f"CREATE DATABASE {quoted_database}")
            logger.info(f"PostgreSQL 数据库已创建: {target_database}")
        except asyncpg.InvalidCatalogNameError:
            if maintenance_database != "template1":
                fallback_params = dict(admin_params)
                fallback_params["database"] = "template1"
                conn = await asyncpg.connect(**fallback_params)
                exists = await conn.fetchval(
                    "SELECT 1 FROM pg_database WHERE datname = $1",
                    target_database,
                )
                if not exists:
                    quoted_database = self._quote_identifier(target_database)
                    await conn.execute(f"CREATE DATABASE {quoted_database}")
                    logger.info(f"PostgreSQL 数据库已创建: {target_database}")
            else:
                raise
        except asyncpg.DuplicateDatabaseError:
            logger.warning(f"PostgreSQL 数据库已被并发创建: {target_database}")
        finally:
            if conn is not None:
                await conn.close()

    @staticmethod
    def _quote_identifier(identifier: str) -> str:
        """对 PostgreSQL 标识符做最小转义。"""
        return '"' + identifier.replace('"', '""') + '"'

    async def disconnect(self):
        """关闭连接池"""
        if self._pool:
            await self._pool.close()
            logger.info("PostgreSQL 连接池已关闭")

    async def _ensure_tables(self):
        """确保必要的表存在"""
        async with self._pool.acquire() as conn:
            # 创建知识库表
            await conn.execute("""
                CREATE TABLE IF NOT EXISTS knowledge_bases (
                    kb_id TEXT PRIMARY KEY,
                    name TEXT NOT NULL,
                    description TEXT DEFAULT '',
                    status TEXT DEFAULT 'active',
                    is_public BOOLEAN DEFAULT FALSE,
                    doc_count INTEGER DEFAULT 0,
                    chunk_count INTEGER DEFAULT 0,
                    created_at BIGINT NOT NULL,
                    updated_at BIGINT NOT NULL,
                    metadata JSONB DEFAULT '{}'
                )
            """)

            # 创建文档表
            await conn.execute("""
                CREATE TABLE IF NOT EXISTS documents (
                    doc_id TEXT PRIMARY KEY,
                    kb_id TEXT NOT NULL REFERENCES knowledge_bases(kb_id) ON DELETE CASCADE,
                    filename TEXT NOT NULL,
                    source_path TEXT NOT NULL,
                    markdown_path TEXT DEFAULT '',
                    status TEXT DEFAULT 'pending',
                    page_count INTEGER DEFAULT 0,
                    chunk_count INTEGER DEFAULT 0,
                    file_hash TEXT DEFAULT '',
                    created_at BIGINT NOT NULL,
                    updated_at BIGINT NOT NULL,
                    metadata JSONB DEFAULT '{}'
                )
            """)

            # 创建用户-知识库权限表
            await conn.execute("""
                CREATE TABLE IF NOT EXISTS kb_permissions (
                    kb_id TEXT NOT NULL REFERENCES knowledge_bases(kb_id),
                    user_id TEXT NOT NULL,
                    role TEXT NOT NULL,
                    granted_at BIGINT NOT NULL,
                    PRIMARY KEY (kb_id, user_id)
                )
            """)

            logger.debug("数据库表检查完成")

    # ==================== 知识库操作 ====================

    async def save_knowledge_base(self, kb: KnowledgeBase) -> None:
        """保存知识库"""
        await self.connect()
        import json
        async with self._pool.acquire() as conn:
            await conn.execute("""
                INSERT INTO knowledge_bases (kb_id, name, description, status, is_public, 
                    doc_count, chunk_count, created_at, updated_at, metadata)
                VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10)
                ON CONFLICT (kb_id) DO UPDATE SET
                    name = EXCLUDED.name,
                    description = EXCLUDED.description,
                    status = EXCLUDED.status,
                    is_public = EXCLUDED.is_public,
                    doc_count = EXCLUDED.doc_count,
                    chunk_count = EXCLUDED.chunk_count,
                    updated_at = EXCLUDED.updated_at,
                    metadata = EXCLUDED.metadata
            """, kb.kb_id, kb.name, kb.description, kb.status.value, kb.is_public,
                kb.doc_count, kb.chunk_count, kb.created_at, kb.updated_at, json.dumps(kb.metadata or {}))

    async def get_knowledge_base(self, kb_id: str) -> Optional[KnowledgeBase]:
        """获取知识库"""
        await self.connect()
        async with self._pool.acquire() as conn:
            record = await conn.fetchrow("""
                SELECT kb_id, name, description, status, is_public, 
                    doc_count, chunk_count, created_at, updated_at, metadata
                FROM knowledge_bases WHERE kb_id = $1
            """, kb_id)

            if record:
                return KnowledgeBase(
                    kb_id=record["kb_id"],
                    name=record["name"],
                    description=record["description"],
                    status=KnowledgeBaseStatus(record["status"]),
                    is_public=record["is_public"],
                    doc_count=record["doc_count"],
                    chunk_count=record["chunk_count"],
                    created_at=record["created_at"],
                    updated_at=record["updated_at"],
                    metadata=record["metadata"] or {},
                )
            return None

    async def delete_knowledge_base(self, kb_id: str) -> None:
        """删除知识库"""
        await self.connect()
        async with self._pool.acquire() as conn:
            await conn.execute("DELETE FROM knowledge_bases WHERE kb_id = $1", kb_id)

    async def list_knowledge_bases(self) -> List[KnowledgeBase]:
        """列出所有知识库"""
        await self.connect()
        async with self._pool.acquire() as conn:
            records = await conn.fetch("""
                SELECT kb_id, name, description, status, is_public, 
                    doc_count, chunk_count, created_at, updated_at, metadata
                FROM knowledge_bases ORDER BY created_at DESC
            """)

            return [
                KnowledgeBase(
                    kb_id=r["kb_id"],
                    name=r["name"],
                    description=r["description"],
                    status=KnowledgeBaseStatus(r["status"]),
                    is_public=r["is_public"],
                    doc_count=r["doc_count"],
                    chunk_count=r["chunk_count"],
                    created_at=r["created_at"],
                    updated_at=r["updated_at"],
                    metadata=r["metadata"] or {},
                )
                for r in records
            ]

    # ==================== 文档操作 ====================

    async def save_document(self, doc: Document) -> None:
        """保存文档"""
        await self.connect()
        import json
        async with self._pool.acquire() as conn:
            await conn.execute("""
                INSERT INTO documents (doc_id, kb_id, filename, source_path, markdown_path,
                    status, page_count, chunk_count, file_hash, created_at, updated_at, metadata)
                VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11, $12)
                ON CONFLICT (doc_id) DO UPDATE SET
                    kb_id = EXCLUDED.kb_id,
                    filename = EXCLUDED.filename,
                    source_path = EXCLUDED.source_path,
                    markdown_path = EXCLUDED.markdown_path,
                    status = EXCLUDED.status,
                    page_count = EXCLUDED.page_count,
                    chunk_count = EXCLUDED.chunk_count,
                    file_hash = EXCLUDED.file_hash,
                    updated_at = EXCLUDED.updated_at,
                    metadata = EXCLUDED.metadata
            """, doc.doc_id, doc.kb_id, doc.filename, doc.source_path, doc.markdown_path,
                doc.status.value, doc.page_count, doc.chunk_count, doc.file_hash,
                doc.created_at, doc.updated_at, json.dumps(doc.metadata or {}))

    async def get_document(self, doc_id: str) -> Optional[Document]:
        """获取文档"""
        await self.connect()
        async with self._pool.acquire() as conn:
            record = await conn.fetchrow("""
                SELECT doc_id, kb_id, filename, source_path, markdown_path,
                    status, page_count, chunk_count, file_hash, created_at, updated_at, metadata
                FROM documents WHERE doc_id = $1
            """, doc_id)

            if record:
                return Document(
                    doc_id=record["doc_id"],
                    kb_id=record["kb_id"],
                    filename=record["filename"],
                    source_path=record["source_path"],
                    markdown_path=record["markdown_path"],
                    status=DocumentStatus(record["status"]),
                    page_count=record["page_count"],
                    chunk_count=record["chunk_count"],
                    file_hash=record["file_hash"],
                    created_at=record["created_at"],
                    updated_at=record["updated_at"],
                    metadata=record["metadata"] or {},
                )
            return None

    async def delete_document(self, doc_id: str) -> None:
        """删除文档"""
        await self.connect()
        async with self._pool.acquire() as conn:
            await conn.execute("DELETE FROM documents WHERE doc_id = $1", doc_id)

    async def list_documents(self, kb_id: str) -> List[Document]:
        """列出知识库中的文档"""
        await self.connect()
        async with self._pool.acquire() as conn:
            records = await conn.fetch("""
                SELECT doc_id, kb_id, filename, source_path, markdown_path,
                    status, page_count, chunk_count, file_hash, created_at, updated_at, metadata
                FROM documents WHERE kb_id = $1 ORDER BY created_at DESC
            """, kb_id)

            return [
                Document(
                    doc_id=r["doc_id"],
                    kb_id=r["kb_id"],
                    filename=r["filename"],
                    source_path=r["source_path"],
                    markdown_path=r["markdown_path"],
                    status=DocumentStatus(r["status"]),
                    page_count=r["page_count"],
                    chunk_count=r["chunk_count"],
                    file_hash=r["file_hash"],
                    created_at=r["created_at"],
                    updated_at=r["updated_at"],
                    metadata=r["metadata"] or {},
                )
                for r in records
            ]

    async def get_document_count(self, kb_id: str) -> int:
        """获取知识库的文档数量"""
        await self.connect()
        async with self._pool.acquire() as conn:
            record = await conn.fetchrow("""
                SELECT COUNT(*) FROM documents WHERE kb_id = $1
            """, kb_id)
            return record["count"] if record else 0

    # ==================== 权限操作 ====================

    async def save_kb_permission(self, kb_id: str, user_id: str, role: str) -> None:
        """保存知识库权限"""
        await self.connect()
        async with self._pool.acquire() as conn:
            await conn.execute("""
                INSERT INTO kb_permissions (kb_id, user_id, role, granted_at)
                VALUES ($1, $2, $3, $4)
                ON CONFLICT (kb_id, user_id) DO UPDATE SET
                    role = EXCLUDED.role,
                    granted_at = EXCLUDED.granted_at
            """, kb_id, user_id, role, int(time.time()))

    async def delete_kb_permission(self, kb_id: str, user_id: str) -> None:
        """删除知识库权限"""
        await self.connect()
        async with self._pool.acquire() as conn:
            await conn.execute("""
                DELETE FROM kb_permissions WHERE kb_id = $1 AND user_id = $2
            """, kb_id, user_id)

    async def get_kb_permissions(self, kb_id: str) -> List[Dict[str, Any]]:
        """获取知识库的所有权限"""
        await self.connect()
        async with self._pool.acquire() as conn:
            records = await conn.fetch("""
                SELECT user_id, role, granted_at FROM kb_permissions WHERE kb_id = $1
            """, kb_id)
            return [dict(r) for r in records]

    async def get_user_kb_ids(self, user_id: str) -> List[str]:
        """获取用户有权限访问的知识库ID"""
        await self.connect()
        async with self._pool.acquire() as conn:
            records = await conn.fetch("""
                SELECT kb_id FROM kb_permissions WHERE user_id = $1
            """, user_id)
            return [r["kb_id"] for r in records]

    # ==================== 共享连接池 ====================

    @property
    def pool(self) -> Optional[asyncpg.Pool]:
        """获取共享的 PostgreSQL 连接池（供其他模块复用）"""
        return self._pool

    async def get_pool(self) -> asyncpg.Pool:
        """获取或创建共享连接池"""
        await self.connect()
        return self._pool

    # ==================== RBAC 持久化 ====================

    async def _ensure_rbac_tables(self) -> None:
        """确保 RBAC 相关表存在"""
        await self.connect()
        async with self._pool.acquire() as conn:
            await conn.execute("""
                CREATE TABLE IF NOT EXISTS rbac_users (
                    user_id TEXT PRIMARY KEY,
                    username TEXT NOT NULL,
                    roles JSONB DEFAULT '[]',
                    metadata JSONB DEFAULT '{}'
                )
            """)
            await conn.execute("""
                CREATE TABLE IF NOT EXISTS rbac_kb_acls (
                    kb_id TEXT PRIMARY KEY,
                    is_public BOOLEAN DEFAULT FALSE,
                    allowed_roles JSONB DEFAULT '[]',
                    denied_roles JSONB DEFAULT '[]',
                    allowed_users JSONB DEFAULT '[]',
                    denied_users JSONB DEFAULT '[]'
                )
            """)

    async def save_rbac_user(self, user_id: str, username: str, roles: list, metadata: dict = None) -> None:
        """保存 RBAC 用户"""
        await self._ensure_rbac_tables()
        import json
        async with self._pool.acquire() as conn:
            await conn.execute("""
                INSERT INTO rbac_users (user_id, username, roles, metadata)
                VALUES ($1, $2, $3, $4)
                ON CONFLICT (user_id) DO UPDATE SET
                    username = EXCLUDED.username,
                    roles = EXCLUDED.roles,
                    metadata = EXCLUDED.metadata
            """, user_id, username, json.dumps(roles), json.dumps(metadata or {}))

    async def load_rbac_users(self) -> List[Dict[str, Any]]:
        """加载所有 RBAC 用户"""
        await self._ensure_rbac_tables()
        import json
        async with self._pool.acquire() as conn:
            records = await conn.fetch("SELECT * FROM rbac_users")
            results = []
            for r in records:
                roles = r["roles"] if isinstance(r["roles"], list) else json.loads(r["roles"] or "[]")
                meta = r["metadata"] if isinstance(r["metadata"], dict) else json.loads(r["metadata"] or "{}")
                results.append({
                    "user_id": r["user_id"],
                    "username": r["username"],
                    "roles": roles,
                    "metadata": meta,
                })
            return results

    async def save_rbac_acl(self, kb_id: str, is_public: bool, allowed_roles: list,
                            denied_roles: list, allowed_users: list, denied_users: list) -> None:
        """保存知识库 ACL"""
        await self._ensure_rbac_tables()
        import json
        async with self._pool.acquire() as conn:
            await conn.execute("""
                INSERT INTO rbac_kb_acls (kb_id, is_public, allowed_roles, denied_roles, allowed_users, denied_users)
                VALUES ($1, $2, $3, $4, $5, $6)
                ON CONFLICT (kb_id) DO UPDATE SET
                    is_public = EXCLUDED.is_public,
                    allowed_roles = EXCLUDED.allowed_roles,
                    denied_roles = EXCLUDED.denied_roles,
                    allowed_users = EXCLUDED.allowed_users,
                    denied_users = EXCLUDED.denied_users
            """, kb_id, is_public, json.dumps(allowed_roles), json.dumps(denied_roles),
                json.dumps(allowed_users), json.dumps(denied_users))

    async def load_rbac_acls(self) -> List[Dict[str, Any]]:
        """加载所有知识库 ACL"""
        await self._ensure_rbac_tables()
        import json
        async with self._pool.acquire() as conn:
            records = await conn.fetch("SELECT * FROM rbac_kb_acls")
            results = []
            for r in records:
                results.append({
                    "kb_id": r["kb_id"],
                    "is_public": r["is_public"],
                    "allowed_roles": r["allowed_roles"] if isinstance(r["allowed_roles"], list) else json.loads(r["allowed_roles"] or "[]"),
                    "denied_roles": r["denied_roles"] if isinstance(r["denied_roles"], list) else json.loads(r["denied_roles"] or "[]"),
                    "allowed_users": r["allowed_users"] if isinstance(r["allowed_users"], list) else json.loads(r["allowed_users"] or "[]"),
                    "denied_users": r["denied_users"] if isinstance(r["denied_users"], list) else json.loads(r["denied_users"] or "[]"),
                })
            return results

    async def delete_rbac_acl(self, kb_id: str) -> None:
        """删除知识库 ACL"""
        await self._ensure_rbac_tables()
        async with self._pool.acquire() as conn:
            await conn.execute("DELETE FROM rbac_kb_acls WHERE kb_id = $1", kb_id)


# 全局实例
_postgres_store: Optional[PostgresMetadataStore] = None


def get_postgres_store() -> PostgresMetadataStore:
    """获取 PostgreSQL 元数据存储实例"""
    global _postgres_store
    if _postgres_store is None:
        _postgres_store = PostgresMetadataStore()
    return _postgres_store
