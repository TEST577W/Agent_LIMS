"""
RAG Agent 核心类 - Agent决策引擎

实现思考-行动循环，支持工具调用和直接回答两种模式。
"""

import json
from typing import Any, Dict, List, Optional

from loguru import logger
from pydantic import BaseModel, Field
from typing import AsyncGenerator


class AgentState:
    """Agent状态"""
    IDLE = "idle"
    THINKING = "thinking"
    TOOL_CALL = "tool_call"
    ANSWERING = "answering"


class AgentResult(BaseModel):
    """Agent执行结果"""
    answer: str = Field("", description="最终回答")
    success: bool = Field(True, description="是否成功")
    error: str = Field("", description="错误信息")
    tool_used: str = Field("", description="使用的工具名称")
    thought: str = Field("", description="思考过程")
    sources: List[dict] = Field(default_factory=list, description="引用来源")


class RAGAgent:
    """
    RAG Agent 核心类
    
    实现思考-行动循环，能够：
    1. 分析用户问题
    2. 判断是否需要调用工具
    3. 调用工具获取信息
    4. 整合信息生成回答
    
    使用示例:
        agent = RAGAgent()
        result = await agent.chat("试验委托书需要哪些信息？")
        print(result.answer)
    """
    
    def __init__(self, agent_id: str = "default_agent"):
        self.agent_id = agent_id
        # 延迟导入避免循环依赖
        from src.rag.agent.tools import rag_tool as _builtin_rag_tools  # noqa: F401
        from src.rag.llm.llm_router import get_llm_router
        from src.rag.agent.tools.base import get_tool_registry
        from src.rag.agent.tools.tool_selector import get_tool_selector
        
        self._llm_router = get_llm_router()
        self._tool_registry = get_tool_registry()
        self._tool_selector = get_tool_selector()
        self._state = AgentState.IDLE
        self._conversation_history: List[Dict[str, str]] = []
    
    @property
    def state(self) -> str:
        """获取当前状态"""
        return self._state
    
    def add_to_history(self, role: str, content: str) -> None:
        """添加对话历史"""
        self._conversation_history.append({
            "role": role,
            "content": content,
        })
    
    def get_history(self) -> List[Dict[str, str]]:
        """获取对话历史"""
        return self._conversation_history.copy()
    
    def clear_history(self) -> None:
        """清空对话历史"""
        self._conversation_history.clear()
    
    def _build_system_prompt(self) -> str:
        """构建系统提示词"""
        tools = self._tool_registry.get_tool_metadata_list()
        
        tools_desc = ""
        if tools:
            tools_desc = "\n可用工具列表:\n"
            for tool in tools:
                params_str = ", ".join([f"{p.name}: {p.type}" for p in tool.parameters])
                tools_desc += f"- {tool.name}: {tool.description} (参数: {params_str})\n"
        
        return f"""
你是一个智能助手，擅长回答研发过程中的问题。

{tools_desc}

你的任务是根据用户的问题，决定是否需要调用工具来获取信息，然后基于获取的信息或你的内部知识给出详细的回答。

思考过程：
1. 分析用户问题，判断是否需要调用工具
2. 如果需要调用工具，使用<tool_call>标签指定工具和参数
3. 如果不需要调用工具，直接给出回答

工具调用格式：
<tool_call>
{{
  "tool_name": "工具名称",
  "parameters": {{参数键值对}}
}}
</tool_call>

注意：
- 如果问题是简单的事实性问题或常识，不需要调用工具
- 如果问题涉及特定领域知识或需要查找文档，应该调用工具
- 回答时请使用自然、友好的语言
- 如果调用了工具，请基于工具返回的结果进行总结回答
"""
    
    async def _think(self, query: str) -> Dict[str, Any]:
        """
        思考过程 - 分析问题并决定是否调用工具
        
        Returns:
            {
                "need_tool": bool,
                "tool_name": str,
                "parameters": dict,
                "thought": str,
            }
        """
        self._state = AgentState.THINKING
        
        # 构建提示词
        prompt = self._build_system_prompt()
        
        # 添加对话历史
        history_str = ""
        if self._conversation_history:
            history_str = "\n对话历史:\n"
            for msg in self._conversation_history[-5:]:  # 只保留最近5条
                history_str += f"{msg['role']}: {msg['content']}\n"
        
        prompt += f"""
{history_str}

用户问题：{query}

请分析是否需要调用工具，并输出你的思考和决定。
如果需要调用工具，请使用<tool_call>标签；否则直接回答问题。
"""
        
        try:
            response = await self._llm_router.chat(prompt)
            content = response.content
            
            # 检查是否包含工具调用
            if "<tool_call>" in content and "</tool_call>" in content:
                start = content.find("<tool_call>") + len("<tool_call>")
                end = content.find("</tool_call>")
                tool_call_json = content[start:end].strip()
                
                try:
                    tool_call = json.loads(tool_call_json)
                    return {
                        "need_tool": True,
                        "tool_name": tool_call.get("tool_name", ""),
                        "parameters": tool_call.get("parameters", {}),
                        "thought": content[:start],
                    }
                except json.JSONDecodeError:
                    logger.warning(f"工具调用JSON解析失败: {tool_call_json}")
            
            return {
                "need_tool": False,
                "tool_name": "",
                "parameters": {},
                "thought": content,
            }
        except Exception as e:
            logger.error(f"思考过程失败: {e}")
            return {
                "need_tool": False,
                "tool_name": "",
                "parameters": {},
                "thought": f"思考失败: {str(e)}",
            }
    
    async def _call_tool(self, tool_name: str, **parameters) -> Dict[str, Any]:
        """
        调用工具
        
        Returns:
            {"success": bool, "result": Any, "error": str}
        """
        self._state = AgentState.TOOL_CALL
        
        logger.info(f"调用工具: {tool_name}, 参数: {parameters}")
        
        result = await self._tool_registry.execute(tool_name, **parameters)
        
        if result.get("success"):
            logger.info(f"工具调用成功: {tool_name}")
        else:
            logger.error(f"工具调用失败: {tool_name}, 错误: {result.get('error')}")
        
        return result
    
    async def _answer(self, query: str, tool_results: Optional[List[Dict[str, Any]]] = None) -> str:
        """
        生成最终回答
        
        Args:
            query: 用户问题
            tool_results: 工具调用结果列表
        
        Returns:
            最终回答文本
        """
        self._state = AgentState.ANSWERING
        
        # 构建回答提示词
        prompt = f"""
你是一个智能助手，请基于提供的信息回答用户的问题。

用户问题：{query}
"""
        
        if tool_results and any(r.get("success") for r in tool_results):
            prompt += "\n参考信息:\n"
            for i, result in enumerate(tool_results):
                if result.get("success"):
                    prompt += f"【工具{i+1}结果】\n{json.dumps(result['result'], ensure_ascii=False, indent=2)}\n\n"
        
        prompt += "\n请基于以上信息，用自然、友好的语言回答用户的问题。"
        
        try:
            response = await self._llm_router.chat(prompt)
            return response.content
        except Exception as e:
            logger.error(f"生成回答失败: {e}")
            return f"抱歉，我在处理您的问题时遇到了困难: {str(e)}"
    
    async def chat(self, query: str, user_id: str = "", session_id: str = "") -> AgentResult:
        """
        核心对话接口
        
        Args:
            query: 用户问题
            user_id: 用户ID
            session_id: 会话ID
        
        Returns:
            AgentResult对象
        """
        logger.info(f"Agent对话: query='{query[:50]}...', user={user_id}, session={session_id}")
        
        # 记录用户问题到历史
        self.add_to_history("user", query)
        
        # Step 1: 思考
        thinking = await self._think(query)
        thought = thinking.get("thought", "")
        need_tool = thinking.get("need_tool", False)
        tool_name = thinking.get("tool_name", "")
        parameters = thinking.get("parameters", {})
        
        # 添加agent_id和user_id到参数
        if "agent_id" not in parameters:
            parameters["agent_id"] = self.agent_id
        if "user_id" not in parameters and user_id:
            parameters["user_id"] = user_id
        if "session_id" not in parameters and session_id:
            parameters["session_id"] = session_id
        
        tool_results = []
        used_tool = ""
        
        # Step 2: 调用工具（如果需要）
        if need_tool and tool_name:
            tool_result = await self._call_tool(tool_name, **parameters)
            tool_results.append(tool_result)
            used_tool = tool_name
            
            # 记录工具调用到历史
            self.add_to_history("tool", f"{tool_name}: {json.dumps(parameters)}")
        
        # Step 3: 生成回答
        answer = await self._answer(query, tool_results)
        
        # 记录回答到历史
        self.add_to_history("assistant", answer)
        
        # 提取来源
        sources = []
        for result in tool_results:
            if result.get("success") and isinstance(result.get("result"), list):
                for item in result["result"]:
                    if isinstance(item, dict):
                        sources.append({
                            "source": item.get("source", ""),
                            "content": item.get("content", "")[:200] + "..." if len(item.get("content", "")) > 200 else item.get("content", ""),
                        })
        
        self._state = AgentState.IDLE
        
        return AgentResult(
            answer=answer,
            success=True,
            error="",
            tool_used=used_tool,
            thought=thought,
            sources=sources,
        )
    
    async def chat_stream(self, query: str, user_id: str = "", session_id: str = "") -> AsyncGenerator[str, None]:
        """
        流式对话接口
        
        Args:
            query: 用户问题
            user_id: 用户ID
            session_id: 会话ID
        
        Yields:
            流式回答的每个chunk
        """
        logger.info(f"Agent流式对话: query='{query[:50]}...'")
        
        # 先执行思考和工具调用（非流式）
        self.add_to_history("user", query)
        
        thinking = await self._think(query)
        need_tool = thinking.get("need_tool", False)
        tool_name = thinking.get("tool_name", "")
        parameters = thinking.get("parameters", {})
        
        if "agent_id" not in parameters:
            parameters["agent_id"] = self.agent_id
        if "user_id" not in parameters and user_id:
            parameters["user_id"] = user_id
        
        tool_results = []
        if need_tool and tool_name:
            tool_result = await self._call_tool(tool_name, **parameters)
            tool_results.append(tool_result)
        
        # 构建流式回答提示词
        prompt = f"""
你是一个智能助手，请基于提供的信息回答用户的问题。

用户问题：{query}
"""
        
        if tool_results and any(r.get("success") for r in tool_results):
            prompt += "\n参考信息:\n"
            for i, result in enumerate(tool_results):
                if result.get("success"):
                    prompt += f"【工具{i+1}结果】\n{json.dumps(result['result'], ensure_ascii=False, indent=2)}\n\n"
        
        prompt += "\n请基于以上信息，用自然、友好的语言回答用户的问题。"
        
        # 流式生成回答
        async for chunk in self._llm_router.stream(prompt):
            yield chunk
        
        # 记录回答到历史
        self.add_to_history("assistant", "[流式回答]")


# ==================== 全局单例 ====================

_global_rag_agent: Optional["RAGAgent"] = None


def get_rag_agent(agent_id: str = "default_agent") -> "RAGAgent":
    """获取全局RAG Agent实例"""
    global _global_rag_agent
    if _global_rag_agent is None:
        _global_rag_agent = RAGAgent(agent_id)
    return _global_rag_agent
