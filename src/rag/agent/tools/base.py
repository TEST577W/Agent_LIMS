"""
工具调用框架 - 工具基类和注册机制

提供工具的统一接口定义和动态注册机制。
"""

import inspect
from abc import ABC, abstractmethod
from typing import Any, Callable, Dict, List, Optional, Type, get_type_hints

from pydantic import BaseModel, Field


class ToolParameter(BaseModel):
    """工具参数定义"""
    name: str = Field(..., description="参数名称")
    type: str = Field(..., description="参数类型")
    description: str = Field(..., description="参数描述")
    required: bool = Field(True, description="是否必填")
    default: Optional[Any] = Field(None, description="默认值")


class ToolMetadata(BaseModel):
    """工具元数据"""
    name: str = Field(..., description="工具名称")
    description: str = Field(..., description="工具描述")
    parameters: List[ToolParameter] = Field(default_factory=list, description="参数列表")
    return_type: str = Field("str", description="返回类型")
    category: str = Field("general", description="工具分类")


class BaseTool(ABC):
    """
    工具基类 - 所有工具必须继承此类
    
    使用示例:
        class MyTool(BaseTool):
            name = "my_tool"
            description = "这是我的工具"
            
            def _run(self, param1: str, param2: int = 10) -> str:
                return f"param1={param1}, param2={param2}"
    """
    
    name: str = ""
    description: str = ""
    category: str = "general"
    
    @abstractmethod
    async def _run(self, **kwargs) -> Any:
        """执行工具的核心方法"""
        pass
    
    async def run(self, **kwargs) -> Dict[str, Any]:
        """
        执行工具
        
        Returns:
            {"success": bool, "result": Any, "error": str}
        """
        try:
            signature = inspect.signature(self._run)
            accepted_kwargs = {
                name: value
                for name, value in kwargs.items()
                if name in signature.parameters
            }
            result = await self._run(**accepted_kwargs)
            return {
                "success": True,
                "result": result,
                "error": "",
            }
        except Exception as e:
            return {
                "success": False,
                "result": None,
                "error": str(e),
            }
    
    def get_metadata(self) -> ToolMetadata:
        """获取工具元数据"""
        # 获取 _run 方法的类型提示
        hints = get_type_hints(self._run)
        parameters = []
        
        # 排除 'return' 键
        for param_name, param_type in hints.items():
            if param_name == "return":
                return_type = param_type.__name__ if hasattr(param_type, "__name__") else str(param_type)
                continue
            
            # 检查是否有默认值
            signature = inspect.signature(self._run)
            param_info = signature.parameters.get(param_name)
            has_default = param_info is not None and param_info.default is not inspect.Parameter.empty
            default_value = param_info.default if has_default else None
            
            parameters.append(ToolParameter(
                name=param_name,
                type=param_type.__name__ if hasattr(param_type, "__name__") else str(param_type),
                description="",
                required=not has_default,
                default=default_value,
            ))
        
        return ToolMetadata(
            name=self.name,
            description=self.description,
            parameters=parameters,
            return_type=return_type if 'return_type' in locals() else "Any",
            category=self.category,
        )


class ToolRegistry:
    """
    工具注册表 - 管理所有可用工具
    
    使用示例:
        registry = ToolRegistry()
        
        # 注册工具
        registry.register(MyTool())
        
        # 获取所有工具
        tools = registry.get_all_tools()
        
        # 获取指定工具
        tool = registry.get_tool("my_tool")
        
        # 执行工具
        result = await registry.execute("my_tool", param1="value")
    """
    
    _instance: Optional["ToolRegistry"] = None
    
    def __new__(cls, *args, **kwargs):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            cls._instance._tools: Dict[str, BaseTool] = {}
        return cls._instance
    
    def register(self, tool: BaseTool) -> None:
        """注册工具"""
        if not isinstance(tool, BaseTool):
            raise ValueError("工具必须继承 BaseTool")
        
        self._tools[tool.name] = tool
    
    def register_class(self, tool_class: Type[BaseTool]) -> None:
        """注册工具类（自动实例化）"""
        if not issubclass(tool_class, BaseTool):
            raise ValueError("工具类必须继承 BaseTool")
        
        tool_instance = tool_class()
        self.register(tool_instance)
    
    def get_tool(self, tool_name: str) -> Optional[BaseTool]:
        """获取指定工具"""
        return self._tools.get(tool_name)
    
    def get_all_tools(self) -> List[BaseTool]:
        """获取所有工具"""
        return list(self._tools.values())
    
    def get_tool_metadata_list(self) -> List[ToolMetadata]:
        """获取所有工具的元数据列表"""
        return [tool.get_metadata() for tool in self._tools.values()]
    
    async def execute(self, tool_name: str, **kwargs) -> Dict[str, Any]:
        """执行指定工具"""
        tool = self.get_tool(tool_name)
        if not tool:
            return {
                "success": False,
                "result": None,
                "error": f"工具 {tool_name} 未注册",
            }
        
        return await tool.run(**kwargs)
    
    def clear(self) -> None:
        """清空所有工具"""
        self._tools.clear()
    
    def get_tool_categories(self) -> List[str]:
        """获取所有工具分类"""
        categories = set()
        for tool in self._tools.values():
            categories.add(tool.category)
        return sorted(list(categories))


def get_tool_registry() -> ToolRegistry:
    """获取全局工具注册表实例"""
    return ToolRegistry()


def tool(name: str, description: str, category: str = "general") -> Callable:
    """
    装饰器：快速注册工具
    
    使用示例:
        @tool(name="my_tool", description="这是我的工具")
        async def my_tool_func(param1: str, param2: int = 10) -> str:
            return f"param1={param1}, param2={param2}"
    """
    tool_name = name
    tool_description = description
    tool_category = category
    
    def decorator(func: Callable) -> Type[BaseTool]:
        class DecoratedTool(BaseTool):
            name = tool_name
            description = tool_description
            category = tool_category
            
            async def _run(self, **kwargs):
                return await func(**kwargs)
        
        # 注册工具
        get_tool_registry().register_class(DecoratedTool)
        return func
    
    return decorator
