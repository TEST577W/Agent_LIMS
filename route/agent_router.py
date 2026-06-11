"""
Agent 模块 FastAPI 路由

提供 Agent 对话接口、会话管理接口和工具管理接口。
对应规格：Task 7 (Agent API路由)
"""

import json
import os
from typing import Optional

from fastapi import APIRouter, HTTPException, Query, Request
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field

from src.rag.api.agent_api import (
    get_agent_api,
    ChatRequest,
    SessionCreateRequest,
)


router = APIRouter(prefix="/agent", tags=["Agent"])


# ==================== API Key 认证 ====================


async def verify_api_key(request: Request):
    """验证 API Key（如果配置了 RAG_API_KEY）"""
    api_key = os.getenv("RAG_API_KEY", "")
    if not api_key:
        return
    auth_header = request.headers.get("X-API-Key", "")
    if auth_header != api_key:
        raise HTTPException(status_code=401, detail="无效的 API Key")


def serialize_session(session_info):
    """将后端会话对象转换为前端会话模型。"""
    return {
        "id": session_info.session_id,
        "userId": session_info.user_id or None,
        "status": session_info.state,
        "createdAt": session_info.created_at,
        "updatedAt": session_info.last_active_at,
    }


# ==================== Agent 对话接口 ====================

@router.post("/chat", summary="Agent 问答接口")
async def chat(request: ChatRequest, req: Request = None):
    """
    Agent 问答接口，支持多轮对话。

    - 不传 session_id 时自动创建新会话
    - 支持流式响应（stream=true）
    - 支持指定输出格式（output_format: text/json/markdown）
    """
    await verify_api_key(req)
    api = get_agent_api()
    try:
        if request.stream:
            async def event_stream():
                try:
                    async for chunk in api.chat_stream(request):
                        yield f"data: {json.dumps({'content': chunk, 'sessionId': request.session_id}, ensure_ascii=False)}\n\n"
                    yield "data: [DONE]\n\n"
                except Exception as e:
                    yield f"data: {json.dumps({'error': str(e)}, ensure_ascii=False)}\n\n"
                    yield "data: [DONE]\n\n"

            return StreamingResponse(event_stream(), media_type="text/event-stream")

        response = await api.chat(request)
        return {
            "success": response.success,
            "message": response.error or None,
            "data": {
                "sessionId": response.session_id,
                "message": {
                    "role": "assistant",
                    "content": response.answer,
                },
            },
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


# ==================== 会话管理接口 ====================

@router.post("/sessions", summary="创建会话")
async def create_session(request: SessionCreateRequest, req: Request = None):
    """创建新的对话会话"""
    await verify_api_key(req)
    api = get_agent_api()
    try:
        session_info = await api.create_session(request)
        return {"success": True, "data": serialize_session(session_info)}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/sessions/{session_id}", summary="获取会话信息")
async def get_session(session_id: str, req: Request = None):
    """获取指定会话的详细信息"""
    await verify_api_key(req)
    api = get_agent_api()
    try:
        session_info = await api.get_session(session_id)
        if session_info:
            return {"success": True, "data": serialize_session(session_info)}
        raise HTTPException(status_code=404, detail="会话不存在")
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.delete("/sessions/{session_id}", summary="结束会话")
async def end_session(session_id: str, req: Request = None):
    """结束指定会话"""
    await verify_api_key(req)
    api = get_agent_api()
    try:
        result = await api.end_session(session_id)
        return {"success": result, "data": None}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/sessions", summary="列出会话")
async def list_sessions(
    user_id: Optional[str] = Query(None, description="用户 ID（不传则返回所有）"),
    req: Request = None,
):
    """列出所有会话或指定用户的会话"""
    await verify_api_key(req)
    api = get_agent_api()
    try:
        sessions = await api.list_sessions(user_id=user_id)
        return {
            "success": True,
            "data": [serialize_session(s) for s in sessions],
            "count": len(sessions),
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


# ==================== 工具管理接口 ====================

@router.get("/tools", summary="列出可用工具")
async def list_tools(req: Request = None):
    """列出所有已注册的可用工具"""
    await verify_api_key(req)
    api = get_agent_api()
    try:
        tools = await api.list_tools()
        return {
            "success": True,
            "data": [t.model_dump() for t in tools],
            "count": len(tools),
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/tools/{tool_name}", summary="获取工具详情")
async def get_tool_info(tool_name: str, req: Request = None):
    """获取指定工具的详细信息"""
    await verify_api_key(req)
    api = get_agent_api()
    try:
        tool_info = await api.get_tool_info(tool_name)
        if tool_info:
            return {"success": True, "data": tool_info.model_dump()}
        raise HTTPException(status_code=404, detail=f"工具 {tool_name} 未找到")
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


# ==================== 插件管理接口 ====================

class PluginReloadRequest(BaseModel):
    """插件重载请求"""
    plugin_name: str = Field(..., description="插件名称")


class PluginResponse(BaseModel):
    """插件信息响应"""
    name: str
    version: str
    description: str
    author: str
    state: str
    file_path: str
    load_time: float
    error_message: str


@router.get("/plugins", summary="列出已加载插件")
async def list_plugins(req: Request = None):
    """列出所有已加载的插件"""
    await verify_api_key(req)
    try:
        from src.rag.agent.tools.plugin_manager import get_plugin_manager
        plugin_manager = get_plugin_manager()
        plugins = plugin_manager.get_plugin_infos()
        return {
            "success": True,
            "data": [
                {
                    "name": p.name,
                    "version": p.version,
                    "description": p.description,
                    "author": p.author,
                    "state": p.state.value,
                    "file_path": p.file_path,
                    "load_time": p.load_time,
                    "error_message": p.error_message,
                }
                for p in plugins
            ],
            "count": len(plugins),
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/plugins/reload", summary="热重载插件")
async def reload_plugin(request: PluginReloadRequest, req: Request = None):
    """热重载指定插件（修改插件代码后无需重启服务）"""
    await verify_api_key(req)
    try:
        from src.rag.agent.tools.plugin_manager import get_plugin_manager
        plugin_manager = get_plugin_manager()
        info = await plugin_manager.reload_plugin(request.plugin_name)
        return {
            "success": True,
            "data": {
                "name": info.name,
                "version": info.version,
                "state": info.state.value,
                "error_message": info.error_message,
            },
        }
    except FileNotFoundError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/plugins/load", summary="加载插件")
async def load_plugin(request: PluginReloadRequest, req: Request = None):
    """加载指定插件"""
    await verify_api_key(req)
    try:
        from src.rag.agent.tools.plugin_manager import get_plugin_manager
        plugin_manager = get_plugin_manager()
        # 查找插件文件并加载
        plugin_file = plugin_manager._find_plugin_file(request.plugin_name)
        if not plugin_file:
            raise HTTPException(status_code=404, detail=f"插件 {request.plugin_name} 未找到")
        info = await plugin_manager.load_plugin_from_file(plugin_file)
        return {
            "success": True,
            "data": {
                "name": info.name,
                "version": info.version,
                "state": info.state.value,
            },
        }
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.delete("/plugins/{plugin_name}", summary="卸载插件")
async def unload_plugin(plugin_name: str, req: Request = None):
    """卸载指定插件"""
    await verify_api_key(req)
    try:
        from src.rag.agent.tools.plugin_manager import get_plugin_manager
        plugin_manager = get_plugin_manager()
        result = await plugin_manager.unload_plugin(plugin_name)
        return {"success": result, "message": f"插件 {plugin_name} 已卸载"}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/plugins/watch/start", summary="启动文件监控")
async def start_plugin_watch(req: Request = None):
    """启动插件文件监控（检测到文件变化自动热重载）"""
    await verify_api_key(req)
    try:
        from src.rag.agent.tools.plugin_manager import get_plugin_manager
        plugin_manager = get_plugin_manager()
        plugin_manager.start_watching()
        return {"success": True, "message": "文件监控已启动"}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/plugins/watch/stop", summary="停止文件监控")
async def stop_plugin_watch(req: Request = None):
    """停止插件文件监控"""
    await verify_api_key(req)
    try:
        from src.rag.agent.tools.plugin_manager import get_plugin_manager
        plugin_manager = get_plugin_manager()
        plugin_manager.stop_watching()
        return {"success": True, "message": "文件监控已停止"}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


# ==================== 健康检查 ====================

@router.get("/health", summary="Agent 模块健康检查")
async def health_check():
    """Agent 模块健康检查"""
    return {"status": "healthy", "module": "agent"}
