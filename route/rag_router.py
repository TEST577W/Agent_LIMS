"""
RAG 模块 FastAPI 路由

提供 RESTful API 接口，方便外部系统和 Agent 通过 HTTP 调用 RAG 模块。
"""

import os
import shutil
import tempfile
from typing import Optional

from fastapi import APIRouter, File, HTTPException, UploadFile, Query, Request
from pydantic import BaseModel, Field

from src.rag.api.rag_service import get_rag_service


router = APIRouter(prefix="/rag", tags=["RAG"])
DEFAULT_LOCAL_USER_ID = "local_user"


# ==================== API Key 认证 ====================


async def verify_api_key(request: Request):
    """验证 API Key（如果配置了 RAG_API_KEY）"""
    api_key = os.getenv("RAG_API_KEY", "")
    if not api_key:
        return  # 未配置则跳过认证
    auth_header = request.headers.get("X-API-Key", "")
    if auth_header != api_key:
        raise HTTPException(status_code=401, detail="无效的 API Key")


def resolve_user_id(user_id: str) -> str:
    """为本地单用户界面提供稳定的默认用户。"""
    normalized = (user_id or "").strip()
    # 支持多个常见的默认用户标识符
    if normalized in ("", "default_user", "anonymous", "guest"):
        return DEFAULT_LOCAL_USER_ID
    return normalized


def ensure_local_user(service, user_id: str) -> str:
    """确保本地默认用户具备编辑知识库所需角色。"""
    resolved_user_id = resolve_user_id(user_id)
    try:
        service.register_user(resolved_user_id, resolved_user_id, ["editor"])
    except ValueError:
        try:
            service.update_user_roles(resolved_user_id, ["editor"])
        except ValueError:
            pass
    return resolved_user_id


# ==================== 请求/响应模型 ====================

class RetrieveRequest(BaseModel):
    """检索请求"""
    query: str = Field(..., description="查询文本", min_length=1)
    user_id: str = Field("", description="用户 ID")
    kb_ids: Optional[list[str]] = Field(None, description="知识库 ID 列表")
    top_k: int = Field(5, description="返回结果数量", ge=1, le=50)
    enable_rerank: bool = Field(True, description="是否启用重排序")
    expand_parent: bool = Field(True, description="是否扩展 Parent-Child 上下文")


class CreateKBRequest(BaseModel):
    """创建知识库请求"""
    name: str = Field(..., description="知识库名称", min_length=1)
    description: str = Field("", description="知识库描述")
    is_public: bool = Field(False, description="是否公开")
    allowed_roles: Optional[list[str]] = Field(None, description="允许访问的角色")
    owner_user_id: str = Field("", description="所有者用户 ID")


class UpdateKBRequest(BaseModel):
    """更新知识库请求"""
    name: Optional[str] = Field(None, description="知识库名称")
    description: Optional[str] = Field(None, description="知识库描述")
    is_public: Optional[bool] = Field(None, description="是否公开")


class UpdateDocRequest(BaseModel):
    """更新文档请求"""
    new_file_path: str = Field(..., description="新文件路径")


class RegisterUserRequest(BaseModel):
    """注册用户请求"""
    user_id: str = Field(..., description="用户 ID")
    username: str = Field(..., description="用户名")
    roles: list[str] = Field(..., description="角色列表")


class UpdateUserRolesRequest(BaseModel):
    """更新用户角色请求"""
    roles: list[str] = Field(..., description="角色列表")


class SetKBPermissionRequest(BaseModel):
    """设置知识库权限请求"""
    is_public: bool = Field(False, description="是否公开")
    allowed_roles: Optional[list[str]] = Field(None, description="允许访问的角色")
    denied_roles: Optional[list[str]] = Field(None, description="禁止访问的角色")
    allowed_users: Optional[list[str]] = Field(None, description="允许访问的用户")
    denied_users: Optional[list[str]] = Field(None, description="禁止访问的用户")


# ==================== 检索接口 ====================

@router.post("/retrieve", summary="检索知识库")
async def retrieve(request: RetrieveRequest, req: Request = None):
    """
    检索知识库，返回与查询最相关的文档片段。

    这是 Agent 调用 RAG 模块的核心接口。
    """
    await verify_api_key(req)
    service = get_rag_service()
    resolved_user_id = ensure_local_user(service, request.user_id)
    try:
        results = await service.retrieve(
            query=request.query,
            user_id=resolved_user_id,
            kb_ids=request.kb_ids,
            top_k=request.top_k,
            enable_rerank=request.enable_rerank,
            expand_parent=request.expand_parent,
        )
        return {"success": True, "data": results, "count": len(results)}
    except PermissionError as e:
        raise HTTPException(status_code=403, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


# ==================== 知识库管理接口 ====================

@router.post("/knowledge-bases", summary="创建知识库")
async def create_knowledge_base(request: CreateKBRequest, req: Request = None):
    """创建新的知识库"""
    await verify_api_key(req)
    service = get_rag_service()
    owner_user_id = ensure_local_user(service, request.owner_user_id)
    try:
        result = await service.create_knowledge_base(
            name=request.name,
            description=request.description,
            is_public=request.is_public,
            allowed_roles=request.allowed_roles,
            owner_user_id=owner_user_id,
        )
        return {"success": True, "data": result}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/knowledge-bases", summary="列出知识库")
async def list_knowledge_bases(user_id: str = Query("", description="用户 ID"), req: Request = None):
    """列出用户有权限访问的知识库"""
    await verify_api_key(req)
    service = get_rag_service()
    resolved_user_id = ensure_local_user(service, user_id)
    try:
        result = await service.list_knowledge_bases(resolved_user_id)
        return {"success": True, "data": result, "count": len(result)}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.put("/knowledge-bases/{kb_id}", summary="更新知识库")
async def update_knowledge_base(kb_id: str, request: UpdateKBRequest, req: Request = None):
    """更新知识库信息"""
    await verify_api_key(req)
    service = get_rag_service()
    try:
        result = await service.update_knowledge_base(
            kb_id=kb_id,
            name=request.name,
            description=request.description,
            is_public=request.is_public,
        )
        return {"success": True, "data": result}
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.delete("/knowledge-bases/{kb_id}", summary="删除知识库")
async def delete_knowledge_base(kb_id: str, user_id: str = Query("", description="用户 ID"), req: Request = None):
    """删除知识库（需要管理员权限）"""
    await verify_api_key(req)
    service = get_rag_service()
    resolved_user_id = ensure_local_user(service, user_id)
    try:
        result = await service.delete_knowledge_base(kb_id, resolved_user_id)
        return {"success": True, "data": {"deleted": result}}
    except PermissionError as e:
        raise HTTPException(status_code=403, detail=str(e))
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


# ==================== 文档管理接口 ====================

# 文件上传配置
MAX_FILE_SIZE = 50 * 1024 * 1024  # 50MB
ALLOWED_EXTENSIONS = {".pdf"}
ALLOWED_CONTENT_TYPES = {"application/pdf"}


@router.post("/knowledge-bases/{kb_id}/documents", summary="上传文档")
async def upload_document(
    kb_id: str,
    file: UploadFile = File(..., description="PDF 文件"),
    user_id: str = Query("", description="用户 ID"),
    req: Request = None,
):
    """
    上传 PDF 文档到知识库

    完整流水线：PDF → Markdown → 切分 → Embedding → 入库

    限制：
    - 文件大小不超过 50MB
    - 仅支持 PDF 格式
    """
    service = get_rag_service()
    await verify_api_key(req)
    resolved_user_id = ensure_local_user(service, user_id)

    # 验证文件名
    if not file.filename:
        raise HTTPException(status_code=400, detail="文件名不能为空")

    # 验证文件扩展名
    file_ext = os.path.splitext(file.filename)[1].lower()
    if file_ext not in ALLOWED_EXTENSIONS:
        raise HTTPException(status_code=400, detail=f"仅支持以下文件格式: {', '.join(ALLOWED_EXTENSIONS)}")

    # 验证 Content-Type
    if file.content_type and file.content_type.lower() not in ALLOWED_CONTENT_TYPES:
        raise HTTPException(status_code=400, detail=f"无效的文件类型: {file.content_type}")

    # 读取文件内容并验证大小
    content = await file.read()
    if len(content) > MAX_FILE_SIZE:
        raise HTTPException(status_code=400, detail=f"文件大小超过限制（最大 {MAX_FILE_SIZE // (1024 * 1024)}MB）")

    # 保存上传文件到临时目录
    try:
        tmp_dir = tempfile.mkdtemp(prefix="rag_upload_")
        file_path = os.path.join(tmp_dir, file.filename)
        with open(file_path, "wb") as f:
            f.write(content)

        result = await service.add_document(
            kb_id=kb_id,
            file_path=file_path,
            user_id=resolved_user_id,
        )
        return {"success": True, "data": result}
    except PermissionError as e:
        raise HTTPException(status_code=403, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
    finally:
        # 清理临时文件
        if "tmp_dir" in locals():
            shutil.rmtree(tmp_dir, ignore_errors=True)


@router.get("/knowledge-bases/{kb_id}/documents", summary="列出文档")
async def list_documents(kb_id: str, user_id: str = Query("", description="用户 ID"), req: Request = None):
    """列出知识库中的文档"""
    await verify_api_key(req)
    service = get_rag_service()
    resolved_user_id = ensure_local_user(service, user_id)
    try:
        result = await service.list_documents(kb_id, resolved_user_id)
        return {"success": True, "data": result, "count": len(result)}
    except PermissionError as e:
        raise HTTPException(status_code=403, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.delete("/knowledge-bases/{kb_id}/documents/{doc_id}", summary="删除文档")
async def delete_document(kb_id: str, doc_id: str, user_id: str = Query("", description="用户 ID"), req: Request = None):
    """删除知识库中的文档"""
    await verify_api_key(req)
    service = get_rag_service()
    resolved_user_id = ensure_local_user(service, user_id)
    try:
        result = await service.delete_document(kb_id, doc_id, resolved_user_id)
        return {"success": True, "data": {"deleted": result}}
    except PermissionError as e:
        raise HTTPException(status_code=403, detail=str(e))
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.put("/knowledge-bases/{kb_id}/documents/{doc_id}", summary="更新文档")
async def update_document(kb_id: str, doc_id: str, request: UpdateDocRequest, req: Request = None):
    """更新文档（替换为新版本）"""
    await verify_api_key(req)
    service = get_rag_service()
    try:
        result = await service.update_document(kb_id, doc_id, request.new_file_path)
        return {"success": True, "data": result}
    except PermissionError as e:
        raise HTTPException(status_code=403, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


# ==================== 权限管理接口 ====================

@router.post("/users", summary="注册用户")
async def register_user(request: RegisterUserRequest, req: Request = None):
    """注册新用户"""
    await verify_api_key(req)
    service = get_rag_service()
    try:
        result = service.register_user(request.user_id, request.username, request.roles)
        return {"success": True, "data": result}
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.put("/users/{user_id}/roles", summary="更新用户角色")
async def update_user_roles(user_id: str, request: UpdateUserRolesRequest, req: Request = None):
    """更新用户角色"""
    await verify_api_key(req)
    service = get_rag_service()
    try:
        result = service.update_user_roles(user_id, request.roles)
        return {"success": True, "data": result}
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))


@router.put("/knowledge-bases/{kb_id}/permissions", summary="设置知识库权限")
async def set_kb_permission(kb_id: str, request: SetKBPermissionRequest, req: Request = None):
    """设置知识库的访问权限"""
    await verify_api_key(req)
    service = get_rag_service()
    try:
        result = service.set_kb_permission(
            kb_id=kb_id,
            is_public=request.is_public,
            allowed_roles=request.allowed_roles,
            denied_roles=request.denied_roles,
            allowed_users=request.allowed_users,
            denied_users=request.denied_users,
        )
        return {"success": True, "data": result}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


# ==================== 健康检查 ====================

@router.get("/health", summary="健康检查")
async def health_check():
    """RAG 模块健康检查"""
    return {"status": "healthy", "module": "rag"}
