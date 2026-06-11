"""
工具选择器 - 根据问题自动选择合适的工具

分析用户问题，判断是否需要调用工具以及调用哪个工具。
"""

import json
from typing import Any, Dict, List, Optional

from loguru import logger

from src.rag.agent.tools.base import ToolMetadata, get_tool_registry
from src.rag.llm.llm_router import get_llm_router


class ToolSelector:
    """
    工具选择器
    
    根据用户问题分析并选择合适的工具进行调用。
    """
    
    def __init__(self):
        self._registry = get_tool_registry()
        self._llm_router = get_llm_router()
    
    def get_available_tools(self) -> List[ToolMetadata]:
        """获取所有可用工具的元数据"""
        return self._registry.get_tool_metadata_list()
    
    def get_tools_for_prompt(self) -> str:
        """生成工具描述字符串（用于LLM prompt）"""
        tools = self.get_available_tools()
        
        if not tools:
            return "无可用工具"
        
        tool_descriptions = []
        for tool in tools:
            params_desc = []
            for param in tool.parameters:
                required = "（必填）" if param.required else ""
                params_desc.append(f"- {param.name}: {param.type}{required}")
            
            tool_desc = f"""工具名称: {tool.name}
描述: {tool.description}
参数:
{chr(10).join(params_desc)}
"""
            tool_descriptions.append(tool_desc)
        
        return chr(10).join(tool_descriptions)
    
    async def analyze_query(self, query: str) -> Dict[str, Any]:
        """
        分析用户查询，判断是否需要调用工具
        
        Returns:
            {
                "need_tool": bool,      # 是否需要调用工具
                "tool_name": str,       # 推荐的工具名称（如果需要）
                "parameters": dict,     # 提取的参数（如果需要）
                "reason": str,          # 分析原因
            }
        """
        tools = self.get_available_tools()
        
        if not tools:
            return {
                "need_tool": False,
                "tool_name": "",
                "parameters": {},
                "reason": "无可用工具",
            }
        
        # 使用LLM分析查询并选择工具
        prompt = f"""
你是一个智能工具选择助手。请根据用户的问题分析是否需要调用工具，并选择最合适的工具。

可用工具列表：
{self.get_tools_for_prompt()}

用户问题：{query}

请输出JSON格式的分析结果：
{{
  "need_tool": true/false,
  "tool_name": "工具名称或空字符串",
  "parameters": {{参数键值对}},
  "reason": "分析原因"
}}

注意：
1. 如果问题是常识性问题或简单对话，不需要调用工具，need_tool设为false
2. 如果需要调用工具，tool_name必须是工具列表中存在的工具名称
3. parameters中的键必须与工具参数名称完全匹配
4. 只输出JSON，不要输出其他内容
"""
        
        try:
            response = await self._llm_router.chat(prompt)
            result = json.loads(response.content)
            
            logger.info(f"工具选择分析结果: need_tool={result.get('need_tool')}, tool={result.get('tool_name')}")
            return result
        except Exception as e:
            logger.error(f"工具选择分析失败: {e}")
            return {
                "need_tool": False,
                "tool_name": "",
                "parameters": {},
                "reason": f"分析失败: {str(e)}",
            }
    
    async def select_and_execute(self, query: str, **kwargs) -> Dict[str, Any]:
        """
        分析查询、选择工具并执行
        
        Returns:
            {
                "success": bool,
                "result": Any,
                "error": str,
                "tool_used": str,
                "reason": str,
            }
        """
        analysis = await self.analyze_query(query)
        
        if not analysis.get("need_tool", False):
            return {
                "success": False,
                "result": None,
                "error": "",
                "tool_used": "",
                "reason": analysis.get("reason", "不需要调用工具"),
            }
        
        tool_name = analysis.get("tool_name", "")
        parameters = analysis.get("parameters", {})
        
        # 合并额外参数
        parameters.update(kwargs)
        
        result = await self._registry.execute(tool_name, **parameters)
        
        return {
            "success": result.get("success", False),
            "result": result.get("result"),
            "error": result.get("error", ""),
            "tool_used": tool_name,
            "reason": analysis.get("reason", ""),
        }


# ==================== 全局单例 ====================

_global_tool_selector: Optional[ToolSelector] = None


def get_tool_selector() -> ToolSelector:
    """获取全局工具选择器实例"""
    global _global_tool_selector
    if _global_tool_selector is None:
        _global_tool_selector = ToolSelector()
    return _global_tool_selector
