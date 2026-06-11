"""
记忆管理模块 FastAPI 路由

提供 RESTful API 接口，供外部系统和 Agent 通过 HTTP 调用记忆管理模块。
"""

from typing import List, Optional

from fastapi import APIRouter, HTTPException, Query, Request
from pydantic import BaseModel, Field

from src.rag.memory.api.memory_service import get_memory_service


router = APIRouter(prefix="/memory", tags=["Memory"])


# ==================== API Key 认证 ====================

import os

async def verify_api_key(request: Request):
    """验证 API Key（如果配置了 RAG_API_KEY）"""
    api_key = os.getenv("RAG_API_KEY", "")
    if not api_key:
        return
    auth_header = request.headers.get("X-API-Key", "")
    if auth_header != api_key:
        raise HTTPException(status_code=401, detail="无效的 API Key")


# ==================== 请求模型 ====================

class CreateSessionRequest(BaseModel):
    """创建会话请求"""
    agent_id: str = Field(..., description="Agent ID")
    user_id: str = Field(..., description="用户 ID")


class AddMessageRequest(BaseModel):
    """添加消息请求"""
    role: str = Field(..., description="角色: user/assistant/system")
    content: str = Field(..., description="消息内容", min_length=1)
    metadata: Optional[dict] = Field(None, description="附加元数据")


class MemoryRetrieveRequest(BaseModel):
    """记忆感知检索请求"""
    query: str = Field(..., description="查询文本", min_length=1)
    agent_id: str = Field(..., description="Agent ID")
    user_id: str = Field("", description="用户 ID")
    session_id: str = Field("", description="会话 ID")
    kb_ids: Optional[List[str]] = Field(None, description="知识库 ID 列表")
    top_k: int = Field(5, description="返回结果数", ge=1, le=50)


class AddMemoryRequest(BaseModel):
    """手动添加记忆请求"""
    content: str = Field(..., description="记忆内容", min_length=1)
    memory_type: str = Field("semantic", description="记忆类型: episodic/semantic/procedural")
    user_id: str = Field("", description="用户 ID")
    scope: str = Field("user_specific", description="作用域: agent_global/user_specific")
    importance_score: float = Field(0.5, description="重要性分数", ge=0, le=1)
    tags: Optional[List[str]] = Field(None, description="标签列表")
    metadata: Optional[dict] = Field(None, description="附加元数据")


# ==================== 会话管理接口 ====================

@router.post("/sessions", summary="创建会话")
async def create_session(request: CreateSessionRequest, req: Request = None):
    """创建新会话，返回 session_id 等信息"""
    await verify_api_key(req)
    service = get_memory_service()
    try:
        result = await service.create_session(
            agent_id=request.agent_id,
            user_id=request.user_id,
        )
        return {"success": True, "data": result}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/sessions/{session_id}/messages", summary="添加消息")
async def add_message(session_id: str, request: AddMessageRequest, req: Request = None):
    """添加消息到会话"""
    await verify_api_key(req)
    service = get_memory_service()
    try:
        result = await service.add_message(
            session_id=session_id,
            role=request.role,
            content=request.content,
            metadata=request.metadata,
        )
        return {"success": True, "data": result}
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.delete("/sessions/{session_id}", summary="关闭会话")
async def close_session(session_id: str, req: Request = None):
    """
    关闭会话，触发长期记忆提取

    关闭时会自动从会话中提取长期记忆并保存。
    """
    await verify_api_key(req)
    service = get_memory_service()
    try:
        result = await service.close_session(session_id)
        return {"success": True, "data": result}
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


# ==================== 记忆感知检索接口 ====================

@router.post("/retrieve", summary="记忆感知检索")
async def retrieve_with_memory(request: MemoryRetrieveRequest, req: Request = None):
    """
    记忆感知检索 - 融合短期/长期记忆与RAG知识库

    这是 Agent 调用记忆增强检索的核心接口。
    """
    await verify_api_key(req)
    service = get_memory_service()
    try:
        result = await service.retrieve_with_memory(
            query=request.query,
            agent_id=request.agent_id,
            user_id=request.user_id,
            session_id=request.session_id,
            kb_ids=request.kb_ids,
            top_k=request.top_k,
        )
        return {"success": True, "data": result}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


# ==================== 长期记忆管理接口 ====================

@router.get("/{agent_id}/memories", summary="查询长期记忆")
async def get_memories(
    agent_id: str,
    user_id: str = Query("", description="用户 ID"),
    memory_type: Optional[str] = Query(None, description="记忆类型: episodic/semantic/procedural"),
    limit: int = Query(50, description="返回数量上限", ge=1, le=200),
    offset: int = Query(0, description="偏移量", ge=0),
    req: Request = None,
):
    """查询长期记忆列表"""
    await verify_api_key(req)
    service = get_memory_service()
    try:
        result = await service.get_memories(
            agent_id=agent_id,
            user_id=user_id,
            memory_type=memory_type,
            limit=limit,
            offset=offset,
        )
        return {"success": True, "data": result}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/{agent_id}/memories", summary="添加长期记忆")
async def add_memory(agent_id: str, request: AddMemoryRequest, req: Request = None):
    """手动添加一条长期记忆"""
    await verify_api_key(req)
    service = get_memory_service()
    try:
        result = await service.add_memory(
            agent_id=agent_id,
            user_id=request.user_id,
            content=request.content,
            memory_type=request.memory_type,
            scope=request.scope,
            importance_score=request.importance_score,
            tags=request.tags,
            metadata=request.metadata,
        )
        return {"success": True, "data": result}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.delete("/memories/{memory_id}", summary="删除记忆")
async def delete_memory(memory_id: str, req: Request = None):
    """删除指定记忆"""
    await verify_api_key(req)
    service = get_memory_service()
    try:
        result = await service.delete_memory(memory_id)
        return {"success": True, "data": result}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


# ==================== 生命周期管理接口 ====================

@router.post("/{agent_id}/consolidate", summary="触发记忆整合")
async def trigger_consolidation(
    agent_id: str,
    user_id: str = Query("", description="用户 ID"),
    req: Request = None,
):
    """手动触发记忆整合，合并相似记忆为高阶摘要"""
    await verify_api_key(req)
    service = get_memory_service()
    try:
        result = await service.trigger_consolidation(
            agent_id=agent_id,
            user_id=user_id,
        )
        return {"success": True, "data": result}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/{agent_id}/forget", summary="触发遗忘")
async def trigger_forgetting(
    agent_id: str,
    user_id: str = Query("", description="用户 ID"),
    req: Request = None,
):
    """手动触发遗忘，清理过期低价值记忆"""
    await verify_api_key(req)
    service = get_memory_service()
    try:
        result = await service.trigger_forgetting(
            agent_id=agent_id,
            user_id=user_id,
        )
        return {"success": True, "data": result}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/{agent_id}/stats", summary="记忆统计")
async def get_memory_stats(
    agent_id: str,
    user_id: str = Query("", description="用户 ID"),
    req: Request = None,
):
    """获取记忆统计信息"""
    await verify_api_key(req)
    service = get_memory_service()
    try:
        result = await service.get_memory_stats(
            agent_id=agent_id,
            user_id=user_id,
        )
        return {"success": True, "data": result}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


# ==================== 健康检查 ====================

@router.get("/health", summary="健康检查")
async def health_check():
    """记忆管理模块健康检查"""
    return {"status": "healthy", "module": "memory"}
