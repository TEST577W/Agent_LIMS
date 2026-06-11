"""
Agent API 路由模块

提供Agent对话接口、会话管理接口和工具管理接口。
"""

from typing import Any, AsyncGenerator, Dict, List, Optional
from pydantic import AliasChoices, BaseModel, ConfigDict, Field
from loguru import logger

# 使用延迟导入避免循环依赖
def _get_rag_agent():
    from src.rag.agent.core.rag_agent import get_rag_agent
    return get_rag_agent()

def _get_conversation_manager():
    from src.rag.agent.core.conversation_manager import get_conversation_manager
    return get_conversation_manager()

def _get_tool_registry():
    from src.rag.agent.tools import rag_tool as _builtin_rag_tools  # noqa: F401
    from src.rag.agent.tools.base import get_tool_registry
    return get_tool_registry()


# ==================== 请求/响应模型 ====================

class ChatRequest(BaseModel):
    """聊天请求模型"""
    model_config = ConfigDict(populate_by_name=True, extra="ignore")

    query: str = Field(
        ...,
        description="用户查询",
        validation_alias=AliasChoices("query", "message"),
    )
    session_id: Optional[str] = Field(
        None,
        description="会话ID",
        validation_alias=AliasChoices("session_id", "sessionId"),
    )
    user_id: Optional[str] = Field("", description="用户ID")
    stream: bool = Field(False, description="是否流式响应")
    output_format: Optional[str] = Field("text", description="输出格式: text, json, markdown")


class ChatResponse(BaseModel):
    """聊天响应模型"""
    answer: str = Field(..., description="回答内容")
    success: bool = Field(True, description="是否成功")
    error: str = Field("", description="错误信息")
    session_id: str = Field(..., description="会话ID")
    tool_used: str = Field("", description="使用的工具名称")
    thought: str = Field("", description="思考过程")
    sources: List[Dict[str, Any]] = Field(default_factory=list, description="引用来源")


class SessionCreateRequest(BaseModel):
    """创建会话请求模型"""
    model_config = ConfigDict(populate_by_name=True, extra="ignore")

    user_id: Optional[str] = Field("", description="用户ID")
    agent_id: Optional[str] = Field("default_agent", description="Agent ID")


class SessionInfoResponse(BaseModel):
    """会话信息响应模型"""
    session_id: str = Field(..., description="会话ID")
    user_id: str = Field("", description="用户ID")
    agent_id: str = Field(..., description="Agent ID")
    state: str = Field(..., description="会话状态")
    created_at: str = Field(..., description="创建时间")
    last_active_at: str = Field(..., description="最后活跃时间")


class ToolInfoResponse(BaseModel):
    """工具信息响应模型"""
    name: str = Field(..., description="工具名称")
    description: str = Field(..., description="工具描述")
    parameters: List[Dict[str, Any]] = Field(default_factory=list, description="参数列表")


# ==================== API类 ====================

class AgentAPI:
    """
    Agent API 类
    
    提供以下接口：
    1. chat(): 问答接口（支持多轮对话）
    2. create_session(): 创建会话
    3. get_session(): 获取会话信息
    4. end_session(): 结束会话
    5. list_sessions(): 列出会话
    6. list_tools(): 列出可用工具
    """
    
    async def chat(self, request: ChatRequest) -> ChatResponse:
        """
        问答接口
        
        :param request: 聊天请求
        :return: 聊天响应
        """
        try:
            # 获取或创建会话
            conversation_manager = _get_conversation_manager()
            
            if not request.session_id:
                request.session_id = await conversation_manager.create_session(
                    user_id=request.user_id
                )
            
            # 获取Agent并执行聊天
            agent = _get_rag_agent()
            result = await agent.chat(
                query=request.query,
                user_id=request.user_id or "",
                session_id=request.session_id,
            )
            
            # 将消息记录到对话管理器（用于会话历史查询）
            # 注：agent.chat() 内部已维护了自己的对话历史用于LLM上下文，
            # 这里只同步到 ConversationManager 用于外部查询
            await conversation_manager.add_message(
                request.session_id, "user", request.query
            )
            await conversation_manager.add_message(
                request.session_id, "assistant", result.answer
            )
            
            return ChatResponse(
                answer=result.answer,
                success=result.success,
                error=result.error,
                session_id=request.session_id,
                tool_used=result.tool_used,
                thought=result.thought,
                sources=result.sources,
            )
        
        except Exception as e:
            logger.error(f"Agent chat error: {str(e)}")
            return ChatResponse(
                answer="",
                success=False,
                error=str(e),
                session_id=request.session_id or "",
            )

    async def chat_stream(self, request: ChatRequest) -> AsyncGenerator[str, None]:
        """
        流式问答接口

        :param request: 聊天请求
        :yield: 回答片段
        """
        conversation_manager = _get_conversation_manager()

        if not request.session_id:
            request.session_id = await conversation_manager.create_session(
                user_id=request.user_id
            )

        agent = _get_rag_agent()

        await conversation_manager.add_message(
            request.session_id, "user", request.query
        )

        chunks: List[str] = []
        try:
            async for chunk in agent.chat_stream(
                query=request.query,
                user_id=request.user_id or "",
                session_id=request.session_id,
            ):
                chunks.append(chunk)
                yield chunk
        except Exception as e:
            logger.error(f"Agent chat stream error: {str(e)}")
            raise
        finally:
            if chunks:
                await conversation_manager.add_message(
                    request.session_id, "assistant", "".join(chunks)
                )
    
    async def create_session(self, request: SessionCreateRequest) -> SessionInfoResponse:
        """
        创建会话
        
        :param request: 创建会话请求
        :return: 会话信息
        """
        try:
            conversation_manager = _get_conversation_manager()
            session_id = await conversation_manager.create_session(
                user_id=request.user_id or "",
                agent_id=request.agent_id or "default_agent",
            )
            
            session_info = await conversation_manager.get_session(session_id)
            if session_info:
                return SessionInfoResponse(
                    session_id=session_info.session_id,
                    user_id=session_info.user_id,
                    agent_id=session_info.agent_id,
                    state=session_info.state,
                    created_at=session_info.created_at.isoformat(),
                    last_active_at=session_info.last_active_at.isoformat(),
                )
            
            return SessionInfoResponse(
                session_id=session_id,
                user_id=request.user_id or "",
                agent_id=request.agent_id or "default_agent",
                state="active",
                created_at="",
                last_active_at="",
            )
        
        except Exception as e:
            logger.error(f"Create session error: {str(e)}")
            raise
    
    async def get_session(self, session_id: str) -> Optional[SessionInfoResponse]:
        """
        获取会话信息
        
        :param session_id: 会话ID
        :return: 会话信息
        """
        try:
            conversation_manager = _get_conversation_manager()
            session_info = await conversation_manager.get_session(session_id)
            
            if session_info:
                return SessionInfoResponse(
                    session_id=session_info.session_id,
                    user_id=session_info.user_id,
                    agent_id=session_info.agent_id,
                    state=session_info.state,
                    created_at=session_info.created_at.isoformat(),
                    last_active_at=session_info.last_active_at.isoformat(),
                )
            
            return None
        
        except Exception as e:
            logger.error(f"Get session error: {str(e)}")
            raise
    
    async def end_session(self, session_id: str) -> bool:
        """
        结束会话
        
        :param session_id: 会话ID
        :return: 是否成功结束
        """
        try:
            conversation_manager = _get_conversation_manager()
            return await conversation_manager.end_session(session_id)
        except Exception as e:
            logger.error(f"End session error: {str(e)}")
            raise
    
    async def list_sessions(self, user_id: Optional[str] = None) -> List[SessionInfoResponse]:
        """
        列出会话
        
        :param user_id: 用户ID（可选）
        :return: 会话列表
        """
        try:
            conversation_manager = _get_conversation_manager()
            sessions = await conversation_manager.list_sessions(user_id=user_id)
            
            return [
                SessionInfoResponse(
                    session_id=session.session_id,
                    user_id=session.user_id,
                    agent_id=session.agent_id,
                    state=session.state,
                    created_at=session.created_at.isoformat(),
                    last_active_at=session.last_active_at.isoformat(),
                )
                for session in sessions
            ]
        
        except Exception as e:
            logger.error(f"List sessions error: {str(e)}")
            raise
    
    async def list_tools(self) -> List[ToolInfoResponse]:
        """
        列出可用工具
        
        :return: 工具列表
        """
        try:
            tool_registry = _get_tool_registry()
            tools = tool_registry.get_all_tools()
            
            return [
                ToolInfoResponse(
                    name=tool.name,
                    description=tool.description,
                    parameters=[
                        {"name": param.name, "type": param.type, "description": param.description}
                        for param in tool.get_metadata().parameters
                    ]
                )
                for tool in tools
            ]
        
        except Exception as e:
            logger.error(f"List tools error: {str(e)}")
            raise
    
    async def get_tool_info(self, tool_name: str) -> Optional[ToolInfoResponse]:
        """
        获取工具详情
        
        :param tool_name: 工具名称
        :return: 工具信息
        """
        try:
            tool_registry = _get_tool_registry()
            tool = tool_registry.get_tool(tool_name)
            
            if tool:
                metadata = tool.get_metadata()
                return ToolInfoResponse(
                    name=tool.name,
                    description=tool.description,
                    parameters=[
                        {"name": param.name, "type": param.type, "description": param.description}
                        for param in metadata.parameters
                    ]
                )
            
            return None
        
        except Exception as e:
            logger.error(f"Get tool info error: {str(e)}")
            raise


# ==================== 全局单例 ====================

_global_agent_api: Optional[AgentAPI] = None


def get_agent_api() -> AgentAPI:
    """获取全局Agent API实例"""
    global _global_agent_api
    if _global_agent_api is None:
        _global_agent_api = AgentAPI()
    return _global_agent_api
