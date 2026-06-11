"""
长期记忆 - 本地 Markdown 文件降级存储

当 PostgreSQL / Milvus 未配置或不可用时，自动将长期记忆以 Markdown 文件形式
保存到本地磁盘，便于后续检索和迁移。

目录结构:
    {storage_dir}/
    ├── {agent_id}/
    │   ├── _global/                  # Agent 全局记忆
    │   │   ├── _index.json           # 索引文件（快速查找）
    │   │   ├── {memory_id}.md        # 单条记忆文件
    │   │   └── ...
    │   └── {user_id}/                # 用户专属记忆
    │       ├── _index.json
    │       ├── {memory_id}.md
    │       └── ...
    └── ...

每个 .md 文件格式:
    ---
    memory_id: xxx
    memory_type: episodic
    scope: user_specific
    agent_id: xxx
    user_id: xxx
    ...
    ---
    记忆正文内容
"""

import json
import os
import re
import time
import uuid
from pathlib import Path
from typing import Any, Dict, List, Optional

from loguru import logger

from src.rag.memory.config import MemoryConfig, get_memory_config
from src.rag.memory.models import MemoryEntry, MemoryScope, MemoryStatus, MemoryType


class MarkdownFileMemoryStore:
    """
    基于本地 Markdown 文件的长期记忆存储

    作为 PostgreSQL + Milvus 双存储的降级方案，提供完整的 CRUD 接口，
    数据结构与 LongTermMemoryStore 完全兼容，方便后续迁移。
    """

    def __init__(self, config: Optional[MemoryConfig] = None):
        self.config = config or get_memory_config()
        self._storage_dir = self._resolve_storage_dir()
        os.makedirs(self._storage_dir, exist_ok=True)
        logger.info(f"Markdown 文件记忆存储已初始化: {self._storage_dir}")

    def _resolve_storage_dir(self) -> str:
        """解析存储目录（支持相对路径和绝对路径）"""
        storage_dir = self.config.long_term_file_fallback_storage_dir
        if os.path.isabs(storage_dir):
            return storage_dir
        # 相对于项目根目录
        project_root = Path(__file__).resolve().parents[4]
        return str(project_root / storage_dir)

    # ==================== 路径辅助 ====================

    def _memory_dir(self, agent_id: str, user_id: str = "") -> str:
        """
        获取记忆文件所在目录
        - Agent全局: {storage_dir}/{agent_id}/_global/
        - 用户专属: {storage_dir}/{agent_id}/{user_id}/
        """
        sub = "_global" if not user_id else user_id
        dir_path = os.path.join(self._storage_dir, agent_id, sub)
        os.makedirs(dir_path, exist_ok=True)
        return dir_path

    def _memory_file_path(self, agent_id: str, user_id: str, memory_id: str) -> str:
        """获取单条记忆文件路径"""
        mem_dir = self._memory_dir(agent_id, user_id)
        return os.path.join(mem_dir, f"{memory_id}.md")

    def _index_file_path(self, agent_id: str, user_id: str = "") -> str:
        """获取索引文件路径"""
        mem_dir = self._memory_dir(agent_id, user_id)
        return os.path.join(mem_dir, "_index.json")

    # ==================== 索引管理 ====================

    def _load_index(self, agent_id: str, user_id: str = "") -> List[Dict[str, Any]]:
        """加载索引文件"""
        index_path = self._index_file_path(agent_id, user_id)
        if not os.path.exists(index_path):
            return []
        try:
            with open(index_path, "r", encoding="utf-8") as f:
                return json.load(f)
        except (json.JSONDecodeError, IOError) as e:
            logger.warning(f"加载索引文件失败 ({index_path}): {e}")
            return []

    def _save_index(self, agent_id: str, user_id: str, entries: List[Dict[str, Any]]) -> None:
        """保存索引文件"""
        index_path = self._index_file_path(agent_id, user_id)
        try:
            with open(index_path, "w", encoding="utf-8") as f:
                json.dump(entries, f, ensure_ascii=False, indent=2)
        except IOError as e:
            logger.error(f"保存索引文件失败 ({index_path}): {e}")

    def _entry_to_index_record(self, entry: MemoryEntry) -> Dict[str, Any]:
        """将 MemoryEntry 转为索引记录（轻量，不含 content）"""
        return {
            "memory_id": entry.memory_id,
            "memory_type": entry.memory_type.value,
            "scope": entry.scope.value,
            "agent_id": entry.agent_id,
            "user_id": entry.user_id,
            "session_id": entry.session_id,
            "importance_score": entry.importance_score,
            "access_count": entry.access_count,
            "decay_factor": entry.decay_factor,
            "created_at": entry.created_at,
            "updated_at": entry.updated_at,
            "last_accessed_at": entry.last_accessed_at,
            "tags": entry.tags,
            "related_memory_ids": entry.related_memory_ids,
            "metadata": entry.metadata,
            "status": entry.status.value,
        }

    def _rebuild_index_entry(self, agent_id: str, user_id: str, entry: MemoryEntry) -> None:
        """更新或新增索引中的一条记录"""
        index = self._load_index(agent_id, user_id)
        # 查找是否已存在
        for i, rec in enumerate(index):
            if rec["memory_id"] == entry.memory_id:
                index[i] = self._entry_to_index_record(entry)
                self._save_index(agent_id, user_id, index)
                return
        # 不存在则追加
        index.append(self._entry_to_index_record(entry))
        self._save_index(agent_id, user_id, index)

    def _remove_index_entry(self, agent_id: str, user_id: str, memory_id: str) -> None:
        """从索引中移除一条记录"""
        index = self._load_index(agent_id, user_id)
        index = [r for r in index if r["memory_id"] != memory_id]
        self._save_index(agent_id, user_id, index)

    # ==================== Markdown 文件读写 ====================

    @staticmethod
    def _entry_to_markdown(entry: MemoryEntry) -> str:
        """将 MemoryEntry 序列化为 Markdown 文件内容（YAML frontmatter + 正文）"""
        tags_str = ", ".join(entry.tags) if entry.tags else ""
        related_str = ", ".join(entry.related_memory_ids) if entry.related_memory_ids else ""
        metadata_str = json.dumps(entry.metadata, ensure_ascii=False) if entry.metadata else "{}"

        lines = [
            "---",
            f"memory_id: {entry.memory_id}",
            f"memory_type: {entry.memory_type.value}",
            f"scope: {entry.scope.value}",
            f"agent_id: {entry.agent_id}",
            f"user_id: {entry.user_id}",
            f"session_id: {entry.session_id}",
            f"importance_score: {entry.importance_score}",
            f"access_count: {entry.access_count}",
            f"decay_factor: {entry.decay_factor}",
            f"created_at: {entry.created_at}",
            f"updated_at: {entry.updated_at}",
            f"last_accessed_at: {entry.last_accessed_at}",
            f"tags: [{tags_str}]",
            f"related_memory_ids: [{related_str}]",
            f"metadata: {metadata_str}",
            f"status: {entry.status.value}",
            "---",
            "",
            entry.content,
        ]
        return "\n".join(lines)

    @staticmethod
    def _parse_markdown_to_entry(file_content: str) -> Optional[MemoryEntry]:
        """从 Markdown 文件内容解析出 MemoryEntry"""
        # 提取 YAML frontmatter
        match = re.match(r"^---\s*\n(.*?)\n---\s*\n?(.*)", file_content, re.DOTALL)
        if not match:
            return None

        frontmatter_str = match.group(1)
        content = match.group(2).strip()

        # 简易 YAML 解析（逐行 key: value）
        meta: Dict[str, str] = {}
        for line in frontmatter_str.splitlines():
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            colon_idx = line.find(":")
            if colon_idx == -1:
                continue
            key = line[:colon_idx].strip()
            value = line[colon_idx + 1:].strip()
            meta[key] = value

        def parse_list(val: str) -> List[str]:
            """解析 [a, b, c] 格式列表"""
            val = val.strip()
            if val.startswith("[") and val.endswith("]"):
                val = val[1:-1]
            if not val.strip():
                return []
            return [item.strip().strip('"').strip("'") for item in val.split(",") if item.strip()]

        def parse_float(val: str, default: float = 0.0) -> float:
            try:
                return float(val)
            except (ValueError, TypeError):
                return default

        def parse_int(val: str, default: int = 0) -> int:
            try:
                return int(val)
            except (ValueError, TypeError):
                return default

        try:
            metadata = json.loads(meta.get("metadata", "{}"))
        except json.JSONDecodeError:
            metadata = {}

        try:
            entry = MemoryEntry(
                memory_id=meta.get("memory_id", str(uuid.uuid4())),
                memory_type=MemoryType(meta.get("memory_type", "episodic")),
                scope=MemoryScope(meta.get("scope", "user_specific")),
                content=content,
                agent_id=meta.get("agent_id", ""),
                user_id=meta.get("user_id", ""),
                session_id=meta.get("session_id", ""),
                importance_score=parse_float(meta.get("importance_score", "0.5"), 0.5),
                access_count=parse_int(meta.get("access_count", "0"), 0),
                decay_factor=parse_float(meta.get("decay_factor", "0.99"), 0.99),
                created_at=parse_int(meta.get("created_at", str(int(time.time())))),
                updated_at=parse_int(meta.get("updated_at", str(int(time.time())))),
                last_accessed_at=parse_int(meta.get("last_accessed_at", str(int(time.time())))),
                tags=parse_list(meta.get("tags", "[]")),
                related_memory_ids=parse_list(meta.get("related_memory_ids", "[]")),
                metadata=metadata,
                status=MemoryStatus(meta.get("status", "active")),
            )
            return entry
        except (ValueError, KeyError) as e:
            logger.warning(f"解析记忆文件失败: {e}")
            return None

    # ==================== CRUD ====================

    async def save_memory(self, entry: MemoryEntry) -> str:
        """
        保存记忆到本地 Markdown 文件
        返回 memory_id
        """
        now = int(time.time())
        if not entry.created_at:
            entry.created_at = now
        if not entry.updated_at:
            entry.updated_at = now
        if not entry.last_accessed_at:
            entry.last_accessed_at = now

        # 确定归属目录
        user_id = entry.user_id if entry.scope == MemoryScope.USER_SPECIFIC else ""
        file_path = self._memory_file_path(entry.agent_id, user_id, entry.memory_id)

        # 写入 Markdown 文件
        md_content = self._entry_to_markdown(entry)
        try:
            with open(file_path, "w", encoding="utf-8") as f:
                f.write(md_content)
        except IOError as e:
            logger.error(f"写入记忆文件失败 ({file_path}): {e}")
            raise

        # 更新索引
        self._rebuild_index_entry(entry.agent_id, user_id, entry)

        logger.debug(f"记忆已保存到文件: {entry.memory_id} -> {file_path}")
        return entry.memory_id

    async def get_memory(self, memory_id: str) -> Optional[MemoryEntry]:
        """从文件中获取单条记忆（需遍历所有用户目录）"""
        # 遍历存储目录查找 memory_id 对应的文件
        for agent_dir in self._iter_agent_dirs():
            agent_id = os.path.basename(agent_dir)
            for user_dir in self._iter_user_dirs(agent_dir):
                user_id = self._user_id_from_dir(user_dir)
                file_path = os.path.join(user_dir, f"{memory_id}.md")
                if os.path.exists(file_path):
                    try:
                        with open(file_path, "r", encoding="utf-8") as f:
                            return self._parse_markdown_to_entry(f.read())
                    except IOError as e:
                        logger.error(f"读取记忆文件失败 ({file_path}): {e}")
                        return None
        return None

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
        基于关键词匹配的记忆检索（降级模式无向量检索）

        降级模式下使用简单文本匹配，返回匹配到的记忆。
        注意：query_embedding 在降级模式下被忽略，因为无向量存储。
        实际的语义检索需要在数据库就绪后进行。
        """
        all_results: List[dict] = []

        # 收集候选记忆
        candidates: List[MemoryEntry] = []

        if user_id:
            index = self._load_index(agent_id, user_id)
            for rec in index:
                entry = await self.get_memory(rec["memory_id"])
                if entry:
                    candidates.append(entry)

        if include_global:
            global_index = self._load_index(agent_id, "")
            for rec in global_index:
                entry = await self.get_memory(rec["memory_id"])
                if entry:
                    candidates.append(entry)

        # 过滤类型
        if memory_types:
            candidates = [c for c in candidates if c.memory_type in memory_types]

        # 过滤非活跃状态
        candidates = [c for c in candidates if c.status == MemoryStatus.ACTIVE]

        # 按重要性 + 时间衰减排序（无向量分数）
        now = int(time.time())
        for mem in candidates:
            days_since = max(1, (now - mem.last_accessed_at) / 86400)
            time_score = 1.0 / (1.0 + days_since * 0.01)
            final_score = mem.importance_score * 0.7 + time_score * 0.3
            all_results.append({
                "memory_id": mem.memory_id,
                "score": final_score,
                "content": mem.content,
                "memory_type": mem.memory_type.value,
                "importance_score": mem.importance_score,
                "access_count": mem.access_count,
                "created_at": mem.created_at,
                "last_accessed_at": mem.last_accessed_at,
                "tags": ",".join(mem.tags),
                "scope": mem.scope.value,
            })

        all_results.sort(key=lambda x: x["score"], reverse=True)
        return all_results[:top_k]

    async def update_access(self, memory_id: str) -> None:
        """更新访问统计"""
        now = int(time.time())
        entry = await self.get_memory(memory_id)
        if not entry:
            return

        entry.access_count += 1
        entry.last_accessed_at = now
        entry.updated_at = now

        user_id = entry.user_id if entry.scope == MemoryScope.USER_SPECIFIC else ""
        file_path = self._memory_file_path(entry.agent_id, user_id, entry.memory_id)
        md_content = self._entry_to_markdown(entry)
        try:
            with open(file_path, "w", encoding="utf-8") as f:
                f.write(md_content)
            self._rebuild_index_entry(entry.agent_id, user_id, entry)
        except IOError as e:
            logger.error(f"更新访问统计失败 ({memory_id}): {e}")

    async def update_memory(self, memory_id: str, **kwargs) -> None:
        """更新记忆字段"""
        entry = await self.get_memory(memory_id)
        if not entry:
            logger.warning(f"更新失败: 记忆不存在 {memory_id}")
            return

        now = int(time.time())
        allowed_fields = {
            "importance_score", "decay_factor", "tags",
            "related_memory_ids", "metadata", "status", "content",
        }

        updated = False
        for key, value in kwargs.items():
            if key not in allowed_fields:
                continue
            if key == "status" and isinstance(value, MemoryStatus):
                setattr(entry, key, value)
                updated = True
            else:
                setattr(entry, key, value)
                updated = True

        if not updated:
            return

        entry.updated_at = now
        user_id = entry.user_id if entry.scope == MemoryScope.USER_SPECIFIC else ""
        file_path = self._memory_file_path(entry.agent_id, user_id, entry.memory_id)
        md_content = self._entry_to_markdown(entry)
        try:
            with open(file_path, "w", encoding="utf-8") as f:
                f.write(md_content)
            self._rebuild_index_entry(entry.agent_id, user_id, entry)
        except IOError as e:
            logger.error(f"更新记忆文件失败 ({memory_id}): {e}")

    async def delete_memory(self, memory_id: str) -> None:
        """删除记忆文件和索引"""
        entry = await self.get_memory(memory_id)
        if not entry:
            return

        user_id = entry.user_id if entry.scope == MemoryScope.USER_SPECIFIC else ""
        file_path = self._memory_file_path(entry.agent_id, user_id, entry.memory_id)

        # 删除文件
        if os.path.exists(file_path):
            try:
                os.remove(file_path)
            except IOError as e:
                logger.error(f"删除记忆文件失败 ({file_path}): {e}")

        # 从索引移除
        self._remove_index_entry(entry.agent_id, user_id, memory_id)
        logger.debug(f"记忆文件已删除: {memory_id}")

    async def list_memories(
        self,
        agent_id: str,
        user_id: str = "",
        memory_type: Optional[MemoryType] = None,
        status: Optional[MemoryStatus] = None,
        limit: int = 50,
        offset: int = 0,
    ) -> List[MemoryEntry]:
        """列出记忆（从索引读取，支持过滤）"""
        index = self._load_index(agent_id, user_id)

        # 过滤
        if memory_type:
            index = [r for r in index if r.get("memory_type") == memory_type.value]
        if status:
            index = [r for r in index if r.get("status") == status.value]

        # 按 created_at 降序排序
        index.sort(key=lambda r: r.get("created_at", 0), reverse=True)

        # 分页
        page = index[offset:offset + limit]

        # 加载完整记忆
        entries: List[MemoryEntry] = []
        for rec in page:
            entry = await self.get_memory(rec["memory_id"])
            if entry:
                entries.append(entry)

        return entries

    async def get_memories_for_consolidation(
        self,
        agent_id: str,
        user_id: str = "",
        limit: int = 50,
    ) -> List[MemoryEntry]:
        """获取待整合的记忆（status=active，按 created_at 升序）"""
        return await self.list_memories(
            agent_id=agent_id,
            user_id=user_id,
            status=MemoryStatus.ACTIVE,
            limit=limit,
        )

    async def get_expired_memories(
        self,
        agent_id: str,
        user_id: str = "",
        max_age_days: int = 90,
        min_importance: float = 0.1,
    ) -> List[MemoryEntry]:
        """获取过期记忆（超龄且低重要性）"""
        cutoff_time = int(time.time()) - (max_age_days * 86400)
        index = self._load_index(agent_id, user_id)

        expired_ids = [
            r for r in index
            if r.get("created_at", 0) < cutoff_time
            and r.get("importance_score", 1.0) < min_importance
            and r.get("status") == "active"
        ]

        entries: List[MemoryEntry] = []
        for rec in expired_ids:
            entry = await self.get_memory(rec["memory_id"])
            if entry:
                entries.append(entry)

        return entries

    # ==================== 目录遍历辅助 ====================

    def _iter_agent_dirs(self) -> List[str]:
        """遍历所有 agent 目录"""
        if not os.path.exists(self._storage_dir):
            return []
        return [
            os.path.join(self._storage_dir, d)
            for d in os.listdir(self._storage_dir)
            if os.path.isdir(os.path.join(self._storage_dir, d))
        ]

    def _iter_user_dirs(self, agent_dir: str) -> List[str]:
        """遍历 agent 目录下的所有用户子目录"""
        if not os.path.exists(agent_dir):
            return []
        return [
            os.path.join(agent_dir, d)
            for d in os.listdir(agent_dir)
            if os.path.isdir(os.path.join(agent_dir, d))
        ]

    @staticmethod
    def _user_id_from_dir(user_dir: str) -> str:
        """从目录名提取 user_id（_global 返回空串）"""
        name = os.path.basename(user_dir)
        return "" if name == "_global" else name

    # ==================== 迁移辅助 ====================

    def get_all_memory_ids(self, agent_id: str, user_id: str = "") -> List[str]:
        """获取指定 agent/user 下所有记忆 ID（用于迁移）"""
        index = self._load_index(agent_id, user_id)
        return [r["memory_id"] for r in index]

    def get_storage_stats(self) -> Dict[str, Any]:
        """获取存储统计信息"""
        stats: Dict[str, Any] = {
            "storage_dir": self._storage_dir,
            "total_agents": 0,
            "total_users": 0,
            "total_memories": 0,
            "agents": {},
        }

        for agent_dir in self._iter_agent_dirs():
            agent_id = os.path.basename(agent_dir)
            agent_stats: Dict[str, Any] = {"users": {}, "total_memories": 0}

            for user_dir in self._iter_user_dirs(agent_dir):
                user_id = self._user_id_from_dir(user_dir)
                index = self._load_index(agent_id, user_id)
                count = len(index)
                agent_stats["users"][user_id or "_global"] = count
                agent_stats["total_memories"] += count
                stats["total_users"] += 1

            stats["agents"][agent_id] = agent_stats
            stats["total_memories"] += agent_stats["total_memories"]
            stats["total_agents"] += 1

        return stats

    async def close(self):
        """关闭（文件存储无需关闭连接，保持接口兼容）"""
        logger.info("Markdown 文件记忆存储已关闭")

