"""
RBAC 权限控制模块

基于角色的访问控制（Role-Based Access Control）：
- 用户 → 角色 → 权限
- 知识库 → 可访问角色列表
- 检索时根据用户角色过滤可访问的知识库

支持：
- 预定义角色: admin, editor, viewer, guest
- 自定义角色
- 知识库级别的权限控制
- 文档级别的权限控制（可选）
"""

import uuid
from dataclasses import dataclass, field
from enum import Enum
from typing import Optional

from loguru import logger

from src.rag.config import get_rag_config


class Permission(str, Enum):
    """权限枚举"""
    # 知识库权限
    KB_CREATE = "kb:create"
    KB_READ = "kb:read"
    KB_UPDATE = "kb:update"
    KB_DELETE = "kb:delete"
    KB_READ_PUBLIC = "kb:read:public"
    # 文档权限
    DOC_CREATE = "doc:create"
    DOC_READ = "doc:read"
    DOC_UPDATE = "doc:update"
    DOC_DELETE = "doc:delete"
    # 用户管理权限
    USER_MANAGE = "user:manage"


@dataclass
class Role:
    """角色定义"""
    role_id: str
    name: str
    description: str = ""
    permissions: set[Permission] = field(default_factory=set)

    def has_permission(self, perm: Permission) -> bool:
        # admin 拥有所有权限
        if Permission.USER_MANAGE in self.permissions and self.name == "admin":
            return True
        return perm in self.permissions


@dataclass
class User:
    """用户"""
    user_id: str
    username: str
    roles: list[str] = field(default_factory=list)
    metadata: dict = field(default_factory=dict)


@dataclass
class KnowledgeBaseACL:
    """知识库访问控制"""
    kb_id: str
    is_public: bool = False
    allowed_roles: list[str] = field(default_factory=list)
    denied_roles: list[str] = field(default_factory=list)
    allowed_users: list[str] = field(default_factory=list)
    denied_users: list[str] = field(default_factory=list)


class RBACManager:
    """RBAC 权限管理器"""

    def __init__(self, config=None, metadata_store=None):
        self.config = config or get_rag_config()
        self._enabled = self.config.get("permission.enabled", True)
        self._roles: dict[str, Role] = {}
        self._users: dict[str, User] = {}
        self._kb_acls: dict[str, KnowledgeBaseACL] = {}
        self._metadata_store = metadata_store  # 用于持久化

        # 加载预定义角色
        self._load_predefined_roles()

    def _load_predefined_roles(self) -> None:
        """从配置文件加载预定义角色"""
        roles_config = self.config.get("permission.roles", {})

        role_permissions_map = {
            "admin": [
                Permission.KB_CREATE, Permission.KB_READ, Permission.KB_UPDATE, Permission.KB_DELETE,
                Permission.DOC_CREATE, Permission.DOC_READ, Permission.DOC_UPDATE, Permission.DOC_DELETE,
                Permission.USER_MANAGE,
            ],
            "editor": [
                Permission.KB_CREATE, Permission.KB_READ, Permission.KB_UPDATE, Permission.KB_DELETE,
                Permission.DOC_CREATE, Permission.DOC_READ, Permission.DOC_UPDATE, Permission.DOC_DELETE,
            ],
            "viewer": [
                Permission.KB_READ, Permission.DOC_READ,
            ],
            "guest": [
                Permission.KB_READ_PUBLIC,
            ],
        }

        for role_name, role_cfg in roles_config.items():
            perms = role_cfg.get("permissions", [])
            permissions = set()
            for p in perms:
                try:
                    permissions.add(Permission(p))
                except ValueError:
                    logger.warning(f"未知权限: {p}，角色: {role_name}")

            # 如果配置中没有指定权限，使用默认映射
            if not permissions and role_name in role_permissions_map:
                permissions = set(role_permissions_map[role_name])

            self._roles[role_name] = Role(
                role_id=role_name,
                name=role_name,
                description=role_cfg.get("description", ""),
                permissions=permissions,
            )

        # 确保核心角色存在
        for role_name, perms in role_permissions_map.items():
            if role_name not in self._roles:
                self._roles[role_name] = Role(
                    role_id=role_name,
                    name=role_name,
                    permissions=set(perms),
                )

        logger.info(f"已加载 {len(self._roles)} 个预定义角色")

    # -------------------- 角色管理 --------------------
    def create_role(self, name: str, permissions: list[Permission], description: str = "") -> Role:
        """创建自定义角色"""
        if name in self._roles:
            raise ValueError(f"角色已存在: {name}")
        role = Role(
            role_id=str(uuid.uuid4()),
            name=name,
            description=description,
            permissions=set(permissions),
        )
        self._roles[name] = role
        logger.info(f"创建角色: {name}, 权限: {[p.value for p in permissions]}")
        return role

    def update_role(self, name: str, permissions: Optional[list[Permission]] = None, description: Optional[str] = None) -> Role:
        """更新角色"""
        if name not in self._roles:
            raise ValueError(f"角色不存在: {name}")
        role = self._roles[name]
        if permissions is not None:
            role.permissions = set(permissions)
        if description is not None:
            role.description = description
        return role

    def delete_role(self, name: str) -> None:
        """删除角色（预定义角色不可删除）"""
        if name in ("admin", "editor", "viewer", "guest"):
            raise ValueError(f"预定义角色不可删除: {name}")
        if name not in self._roles:
            raise ValueError(f"角色不存在: {name}")
        del self._roles[name]

    def get_role(self, name: str) -> Optional[Role]:
        """获取角色"""
        return self._roles.get(name)

    def list_roles(self) -> list[Role]:
        """列出所有角色"""
        return list(self._roles.values())

    # -------------------- 用户管理 --------------------
    def register_user(self, user_id: str, username: str, roles: list[str]) -> User:
        """注册用户"""
        if user_id in self._users:
            raise ValueError(f"用户已存在: {user_id}")

        # 验证角色存在
        for r in roles:
            if r not in self._roles:
                raise ValueError(f"角色不存在: {r}")

        user = User(user_id=user_id, username=username, roles=roles)
        self._users[user_id] = user
        logger.info(f"注册用户: {username} (角色: {roles})")

        # 异步持久化
        self._persist_user_async(user_id, username, roles)
        return user

    def _persist_user_async(self, user_id: str, username: str, roles: list[str]):
        """异步持久化用户到数据库"""
        if self._metadata_store:
            import asyncio
            try:
                loop = asyncio.get_running_loop()
                loop.create_task(self._metadata_store.save_rbac_user(user_id, username, roles))
            except RuntimeError:
                pass  # 无运行中的事件循环，跳过

    def update_user_roles(self, user_id: str, roles: list[str]) -> User:
        """更新用户角色"""
        if user_id not in self._users:
            raise ValueError(f"用户不存在: {user_id}")
        for r in roles:
            if r not in self._roles:
                raise ValueError(f"角色不存在: {r}")
        self._users[user_id].roles = roles

        # 异步持久化
        self._persist_user_async(user_id, self._users[user_id].username, roles)
        return self._users[user_id]

    def get_user(self, user_id: str) -> Optional[User]:
        """获取用户"""
        return self._users.get(user_id)

    def remove_user(self, user_id: str) -> None:
        """移除用户"""
        if user_id in self._users:
            del self._users[user_id]

    # -------------------- 知识库 ACL --------------------
    def set_kb_acl(
        self,
        kb_id: str,
        is_public: bool = False,
        allowed_roles: Optional[list[str]] = None,
        denied_roles: Optional[list[str]] = None,
        allowed_users: Optional[list[str]] = None,
        denied_users: Optional[list[str]] = None,
    ) -> KnowledgeBaseACL:
        """设置知识库访问控制"""
        acl = KnowledgeBaseACL(
            kb_id=kb_id,
            is_public=is_public,
            allowed_roles=allowed_roles or [],
            denied_roles=denied_roles or [],
            allowed_users=allowed_users or [],
            denied_users=denied_users or [],
        )
        self._kb_acls[kb_id] = acl
        logger.info(f"设置知识库 ACL: {kb_id}, public={is_public}, allowed_roles={allowed_roles}")

        # 异步持久化
        if self._metadata_store:
            import asyncio
            try:
                loop = asyncio.get_running_loop()
                loop.create_task(self._metadata_store.save_rbac_acl(
                    kb_id, is_public, acl.allowed_roles, acl.denied_roles,
                    acl.allowed_users, acl.denied_users
                ))
            except RuntimeError:
                pass

        return acl

    def get_kb_acl(self, kb_id: str) -> KnowledgeBaseACL:
        """获取知识库 ACL"""
        if kb_id not in self._kb_acls:
            # 默认 ACL：公开，所有人可访问
            return KnowledgeBaseACL(kb_id=kb_id, is_public=True)
        return self._kb_acls[kb_id]

    def remove_kb_acl(self, kb_id: str) -> None:
        """移除知识库 ACL"""
        self._kb_acls.pop(kb_id, None)

        # 异步持久化删除
        if self._metadata_store:
            import asyncio
            try:
                loop = asyncio.get_running_loop()
                loop.create_task(self._metadata_store.delete_rbac_acl(kb_id))
            except RuntimeError:
                pass

    # -------------------- 权限检查 --------------------
    def check_permission(self, user_id: str, permission: Permission, kb_id: Optional[str] = None) -> bool:
        """
        检查用户是否有指定权限

        Args:
            user_id: 用户 ID
            permission: 要检查的权限
            kb_id: 知识库 ID（可选，用于知识库级别的权限检查）

        Returns:
            是否有权限
        """
        if not self._enabled:
            return True

        user = self._users.get(user_id)
        if not user:
            # 未注册用户视为 guest
            guest_role = self._roles.get("guest")
            if not guest_role:
                return False
            # guest 只能访问公开知识库
            if kb_id and permission in (Permission.KB_READ, Permission.DOC_READ):
                acl = self.get_kb_acl(kb_id)
                return acl.is_public
            return guest_role.has_permission(permission)

        # 检查用户所有角色是否拥有该权限
        has_perm = False
        for role_name in user.roles:
            role = self._roles.get(role_name)
            if role and role.has_permission(permission):
                has_perm = True
                break

        if not has_perm:
            return False

        # 知识库级别的 ACL 检查
        if kb_id and kb_id in self._kb_acls:
            acl = self._kb_acls[kb_id]

            # 黑名单优先
            if user_id in acl.denied_users:
                return False

            # 角色黑名单
            for role_name in user.roles:
                if role_name in acl.denied_roles:
                    return False

            # 白名单检查：用户在用户白名单中，或角色在角色白名单中
            has_access = False
            
            # 检查用户白名单
            if acl.allowed_users and user_id in acl.allowed_users:
                has_access = True
            
            # 检查角色白名单
            if not has_access and acl.allowed_roles:
                if any(r in acl.allowed_roles for r in user.roles):
                    has_access = True
            
            # 如果设置了任何白名单但用户不在其中
            if (acl.allowed_users or acl.allowed_roles) and not has_access:
                return False

        return True

    def get_accessible_kb_ids(self, user_id: str) -> list[str]:
        """
        获取用户可访问的所有知识库 ID

        用于检索时过滤知识库范围。
        """
        accessible = []

        for kb_id in self._kb_acls.keys():
            if self.check_permission(user_id, Permission.KB_READ, kb_id):
                accessible.append(kb_id)

        return accessible

    def get_all_kb_ids(self) -> list[str]:
        """
        获取所有知识库 ID（包括未设置 ACL 的知识库）

        用于需要遍历所有知识库的场景。
        """
        return list(self._kb_acls.keys())

    def filter_kb_ids_by_permission(self, user_id: str, kb_ids: list[str]) -> list[str]:
        """
        过滤知识库列表，只保留用户有权限访问的

        Args:
            user_id: 用户 ID
            kb_ids: 待过滤的知识库 ID 列表

        Returns:
            有权限访问的知识库 ID 列表
        """
        return [kb_id for kb_id in kb_ids if self.check_permission(user_id, Permission.KB_READ, kb_id)]

    async def load_from_store(self) -> None:
        """从 PostgreSQL 加载持久化的 RBAC 数据"""
        if not self._metadata_store:
            return

        try:
            # 加载用户
            users = await self._metadata_store.load_rbac_users()
            for u in users:
                self._users[u["user_id"]] = User(
                    user_id=u["user_id"],
                    username=u["username"],
                    roles=u["roles"],
                    metadata=u.get("metadata", {}),
                )

            # 加载 ACL
            acls = await self._metadata_store.load_rbac_acls()
            for a in acls:
                self._kb_acls[a["kb_id"]] = KnowledgeBaseACL(
                    kb_id=a["kb_id"],
                    is_public=a["is_public"],
                    allowed_roles=a["allowed_roles"],
                    denied_roles=a["denied_roles"],
                    allowed_users=a["allowed_users"],
                    denied_users=a["denied_users"],
                )

            logger.info(f"RBAC 数据加载完成: {len(self._users)} 个用户, {len(self._kb_acls)} 个 ACL")
        except Exception as e:
            logger.warning(f"加载 RBAC 持久化数据失败: {e}")

