"""
工具调用框架测试模块
"""

import pytest
from unittest.mock import AsyncMock, patch, MagicMock
import sys
from pathlib import Path

# 添加项目根目录到Python路径
PROJECT_ROOT = str(Path(__file__).resolve().parent.parent)
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

# 直接导入工具框架模块
import importlib.util
spec = importlib.util.spec_from_file_location("base", PROJECT_ROOT + "/src/rag/agent/tools/base.py")
base_module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(base_module)
BaseTool = base_module.BaseTool
ToolRegistry = base_module.ToolRegistry
get_tool_registry = base_module.get_tool_registry
tool = base_module.tool


class TestToolBase:
    """工具基类测试"""

    def test_base_tool_inherits_abc(self):
        """测试BaseTool继承ABC"""
        assert hasattr(BaseTool, '__abstractmethods__')

    def test_tool_metadata(self):
        """测试工具元数据"""
        class MyTool(BaseTool):
            name = "test_tool"
            description = "Test tool"
            category = "test"
            
            async def _run(self, param1: str, param2: int = 10) -> str:
                return f"{param1} {param2}"
        
        tool_instance = MyTool()
        metadata = tool_instance.get_metadata()
        
        assert metadata.name == "test_tool"
        assert metadata.description == "Test tool"
        assert metadata.category == "test"
        assert len(metadata.parameters) == 2
        
        param1 = next(p for p in metadata.parameters if p.name == "param1")
        assert param1.type == "str"
        assert param1.required == True
        
        param2 = next(p for p in metadata.parameters if p.name == "param2")
        assert param2.type == "int"
        assert param2.required == False
        assert param2.default == 10

    @pytest.mark.asyncio
    async def test_tool_run_success(self):
        """测试工具执行成功"""
        class MyTool(BaseTool):
            name = "test_tool"
            description = "Test tool"
            
            async def _run(self, name: str) -> str:
                return f"Hello, {name}!"
        
        tool_instance = MyTool()
        result = await tool_instance.run(name="World")
        
        assert result["success"] == True
        assert result["result"] == "Hello, World!"
        assert result["error"] == ""

    @pytest.mark.asyncio
    async def test_tool_run_error(self):
        """测试工具执行失败"""
        class ErrorTool(BaseTool):
            name = "error_tool"
            description = "Error tool"
            
            async def _run(self):
                raise ValueError("Test error")
        
        tool_instance = ErrorTool()
        result = await tool_instance.run()
        
        assert result["success"] == False
        assert result["result"] == None
        assert "Test error" in result["error"]

    @pytest.mark.asyncio
    async def test_tool_run_ignores_unknown_context_kwargs(self):
        """测试工具执行时忽略未声明的上下文参数"""
        class QueryTool(BaseTool):
            name = "query_tool"
            description = "Query tool"

            async def _run(self, query: str) -> str:
                return query

        tool_instance = QueryTool()
        result = await tool_instance.run(
            query="检索测试",
            agent_id="default_agent",
            session_id="session-1",
        )

        assert result["success"] == True
        assert result["result"] == "检索测试"


class TestToolRegistry:
    """工具注册表测试"""

    def test_registry_is_singleton(self):
        """测试注册表是单例"""
        registry1 = get_tool_registry()
        registry2 = get_tool_registry()
        assert registry1 is registry2

    def test_register_tool(self):
        """测试注册工具"""
        registry = get_tool_registry()
        registry.clear()
        
        class MyTool(BaseTool):
            name = "my_tool"
            description = "My tool"
            
            async def _run(self):
                return "done"
        
        registry.register(MyTool())
        
        assert registry.get_tool("my_tool") is not None
        assert len(registry.get_all_tools()) == 1

    def test_register_class(self):
        """测试注册工具类"""
        registry = get_tool_registry()
        registry.clear()
        
        class MyTool(BaseTool):
            name = "my_tool"
            description = "My tool"
            
            async def _run(self):
                return "done"
        
        registry.register_class(MyTool)
        
        assert registry.get_tool("my_tool") is not None

    def test_register_invalid_tool(self):
        """测试注册无效工具"""
        registry = get_tool_registry()
        
        with pytest.raises(ValueError, match="工具必须继承 BaseTool"):
            registry.register("not_a_tool")

    def test_get_tool_not_found(self):
        """测试获取不存在的工具"""
        registry = get_tool_registry()
        assert registry.get_tool("nonexistent") is None

    @pytest.mark.asyncio
    async def test_execute_tool(self):
        """测试执行工具"""
        registry = get_tool_registry()
        registry.clear()
        
        class MyTool(BaseTool):
            name = "my_tool"
            description = "My tool"
            
            async def _run(self, x: int, y: int):
                return x + y
        
        registry.register(MyTool())
        
        result = await registry.execute("my_tool", x=3, y=5)
        
        assert result["success"] == True
        assert result["result"] == 8

    @pytest.mark.asyncio
    async def test_execute_tool_not_found(self):
        """测试执行不存在的工具"""
        registry = get_tool_registry()
        
        result = await registry.execute("nonexistent")
        
        assert result["success"] == False
        assert "未注册" in result["error"]

    def test_get_tool_metadata_list(self):
        """测试获取工具元数据列表"""
        registry = get_tool_registry()
        registry.clear()
        
        class Tool1(BaseTool):
            name = "tool1"
            description = "Tool 1"
            
            async def _run(self):
                pass
        
        class Tool2(BaseTool):
            name = "tool2"
            description = "Tool 2"
            
            async def _run(self):
                pass
        
        registry.register(Tool1())
        registry.register(Tool2())
        
        metadata_list = registry.get_tool_metadata_list()
        
        assert len(metadata_list) == 2
        names = [m.name for m in metadata_list]
        assert "tool1" in names
        assert "tool2" in names


class TestToolDecorator:
    """工具装饰器测试"""

    def test_tool_decorator(self):
        """测试工具装饰器"""
        registry = get_tool_registry()
        registry.clear()
        
        @tool(name="decorated_tool", description="Decorated tool", category="test")
        async def my_func(param1: str) -> str:
            return f"Result: {param1}"
        
        tool_instance = registry.get_tool("decorated_tool")
        assert tool_instance is not None
        assert tool_instance.name == "decorated_tool"
        assert tool_instance.description == "Decorated tool"
        assert tool_instance.category == "test"


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
