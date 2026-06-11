"""
结构化输出控制测试模块
"""

import pytest
import json
import sys
from pathlib import Path

# 添加项目根目录到Python路径
PROJECT_ROOT = str(Path(__file__).resolve().parent.parent)
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

# 直接读取output_controller.py文件并提取需要测试的类
import ast

# 读取文件
with open(PROJECT_ROOT + "/src/rag/agent/core/output_controller.py", "r", encoding="utf-8") as f:
    content = f.read()

# 解析AST获取类定义
tree = ast.parse(content)

# 提取类定义
output_format_code = ""
output_result_code = ""
output_controller_code = ""

for node in ast.walk(tree):
    if isinstance(node, ast.ClassDef):
        if node.name == "OutputFormat":
            output_format_code = ast.unparse(node)
        elif node.name == "OutputResult":
            output_result_code = ast.unparse(node)
        elif node.name == "OutputController":
            output_controller_code = ast.unparse(node)

# 执行代码定义类
exec("from enum import Enum\n" + output_format_code)
exec("from pydantic import BaseModel, Field\nfrom typing import Dict, Any\n" + output_result_code)
exec("import json\nfrom typing import Any, Dict, List, Optional, Union\nfrom enum import Enum\nfrom loguru import logger\n" + output_controller_code)


class TestOutputController:
    """输出控制器测试类"""

    @pytest.mark.asyncio
    async def test_format_text(self):
        """测试文本格式输出"""
        controller = OutputController()
        
        result = await controller.format_output("  Hello World!  ", OutputFormat.TEXT)
        
        assert isinstance(result, OutputResult)
        assert result.content == "Hello World!"
        assert result.format == OutputFormat.TEXT
        assert result.valid == True

    @pytest.mark.asyncio
    async def test_format_json(self):
        """测试JSON格式输出"""
        controller = OutputController()
        
        # 测试有效的JSON输入
        result = await controller.format_output('{"name": "test", "value": 123}', OutputFormat.JSON)
        
        assert isinstance(result, OutputResult)
        assert result.format == OutputFormat.JSON
        assert result.valid == True
        
        # 验证JSON内容
        data = json.loads(result.content)
        assert data["name"] == "test"
        assert data["value"] == 123

    @pytest.mark.asyncio
    async def test_format_json_with_schema(self):
        """测试带Schema约束的JSON输出"""
        controller = OutputController()
        
        schema = {
            "type": "object",
            "properties": {
                "name": {"type": "string"},
                "value": {"type": "number"}
            },
            "required": ["name"]
        }
        
        # 测试符合Schema的输入
        result = await controller.format_output('{"name": "test", "value": 123}', OutputFormat.JSON, schema=schema)
        
        assert isinstance(result, OutputResult)
        assert result.format == OutputFormat.JSON
        assert result.valid == True
        
        data = json.loads(result.content)
        assert "name" in data
        assert "value" in data

    @pytest.mark.asyncio
    async def test_format_markdown(self):
        """测试Markdown格式输出"""
        controller = OutputController()
        
        content = """# 标题

- 列表项1
- 列表项2

正文内容"""
        
        result = await controller.format_output(content, OutputFormat.MARKDOWN)
        
        assert isinstance(result, OutputResult)
        assert result.format == OutputFormat.MARKDOWN
        assert "标题" in result.content
        assert "列表项1" in result.content

    @pytest.mark.asyncio
    async def test_format_html(self):
        """测试HTML格式输出"""
        controller = OutputController()
        
        content = """# 标题

- 列表项1
- 列表项2

正文内容"""
        
        result = await controller.format_output(content, OutputFormat.HTML)
        
        assert isinstance(result, OutputResult)
        assert result.format == OutputFormat.HTML
        assert "<h1>标题</h1>" in result.content
        assert "<li>列表项1</li>" in result.content
        assert "<p>正文内容</p>" in result.content

    @pytest.mark.asyncio
    async def test_schema_validation(self):
        """测试JSON Schema验证"""
        controller = OutputController()
        
        schema = {
            "type": "object",
            "properties": {
                "name": {"type": "string"},
                "age": {"type": "number"}
            },
            "required": ["name"]
        }
        
        # 测试类型错误（字符串字段传入数字）
        result = await controller.format_output('{"name": 123}', OutputFormat.JSON, schema=schema)
        assert result.valid == False
        assert "wrong type" in result.error.lower()

    @pytest.mark.asyncio
    async def test_extract_structured_data(self):
        """测试提取结构化数据"""
        controller = OutputController()
        
        # 测试纯JSON
        result = await controller.extract_structured_data('{"key": "value"}')
        assert result == {"key": "value"}
        
        # 测试文本中的JSON块
        content = "结果是: {\"key\": \"value\"} 结束"
        result = await controller.extract_structured_data(content)
        assert result == {"key": "value"}
        
        # 测试非JSON内容
        result = await controller.extract_structured_data("普通文本内容")
        assert "content" in result
        assert result["content"] == "普通文本内容"

    @pytest.mark.asyncio
    async def test_unsupported_format(self):
        """测试不支持的格式"""
        controller = OutputController()
        
        # 使用不存在的格式（应该抛出异常）
        try:
            result = await controller.format_output("test", "invalid_format")
            # 如果没有抛出异常，检查结果
            assert result.valid == False
        except Exception:
            # 预期会抛出异常
            pass


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
