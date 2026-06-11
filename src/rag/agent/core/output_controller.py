"""
结构化输出控制系统

负责定义输出格式、实现Schema约束和响应质量控制。
"""

import json
from typing import Any, Dict, Optional
from enum import Enum

from loguru import logger
from pydantic import BaseModel, Field


class OutputFormat(str, Enum):
    """输出格式枚举"""
    TEXT = "text"
    JSON = "json"
    MARKDOWN = "markdown"
    HTML = "html"


class OutputConfig(BaseModel):
    """输出配置"""
    format: OutputFormat = Field(OutputFormat.TEXT, description="输出格式")
    schema_definition: Optional[Dict[str, Any]] = Field(
        None,
        alias="schema",
        serialization_alias="schema",
        description="JSON Schema约束",
    )
    max_tokens: int = Field(1024, description="最大Token数")
    temperature: float = Field(0.7, description="温度参数")
    quality: str = Field("normal", description="输出质量: low, normal, high")


class OutputResult(BaseModel):
    """输出结果"""
    content: str = Field(..., description="输出内容")
    format: OutputFormat = Field(..., description="输出格式")
    valid: bool = Field(True, description="是否符合Schema")
    error: str = Field("", description="验证错误信息")
    metadata: Dict[str, Any] = Field(default_factory=dict, description="元数据")


class OutputController:
    """
    结构化输出控制器
    
    功能：
    1. 支持多种输出格式（JSON、Markdown、HTML、纯文本）
    2. 实现JSON Schema约束验证
    3. 控制输出质量和长度
    
    使用示例:
        controller = OutputController()
        result = await controller.format_output("Hello", OutputFormat.MARKDOWN)
        print(result.content)
    """
    
    def __init__(self):
        self._format_handlers = {
            OutputFormat.TEXT: self._format_text,
            OutputFormat.JSON: self._format_json,
            OutputFormat.MARKDOWN: self._format_markdown,
            OutputFormat.HTML: self._format_html,
        }
    
    async def format_output(
        self, 
        content: str, 
        output_format: OutputFormat = OutputFormat.TEXT,
        schema: Optional[Dict[str, Any]] = None,
        **kwargs
    ) -> OutputResult:
        """
        格式化输出内容
        
        :param content: 原始内容
        :param output_format: 输出格式
        :param schema: JSON Schema约束（仅JSON格式有效）
        :param kwargs: 额外参数
        :return: 格式化后的结果
        """
        try:
            # 获取格式化处理器
            handler = self._format_handlers.get(output_format)
            if not handler:
                raise ValueError(f"Unsupported output format: {output_format}")
            
            # 执行格式化
            formatted_content = await handler(content, schema=schema, **kwargs)
            
            # 验证（仅JSON格式需要Schema验证）
            valid = True
            error = ""
            if output_format == OutputFormat.JSON and schema:
                valid, error = self._validate_json_schema(formatted_content, schema)
            
            return OutputResult(
                content=formatted_content,
                format=output_format,
                valid=valid,
                error=error,
            )
        
        except Exception as e:
            logger.error(f"Failed to format output: {str(e)}")
            return OutputResult(
                content=content,
                format=output_format,
                valid=False,
                error=str(e),
            )
    
    async def _format_text(self, content: str, **kwargs) -> str:
        """格式化纯文本输出"""
        return content.strip()
    
    async def _format_json(self, content: str, schema: Optional[Dict[str, Any]] = None, **kwargs) -> str:
        """格式化JSON输出"""
        try:
            # 尝试解析内容为JSON
            parsed = json.loads(content)
            
            # 如果有Schema，验证并返回符合Schema的结果
            if schema:
                # 简单的Schema验证
                result = self._apply_schema_constraints(parsed, schema)
                return json.dumps(result, ensure_ascii=False, indent=2)
            
            return json.dumps(parsed, ensure_ascii=False, indent=2)
        except json.JSONDecodeError:
            # 如果不是有效的JSON，尝试包装成JSON格式
            return json.dumps({"content": content}, ensure_ascii=False, indent=2)
    
    async def _format_markdown(self, content: str, **kwargs) -> str:
        """格式化Markdown输出"""
        lines = content.split('\n')
        formatted_lines = []
        
        for line in lines:
            stripped = line.strip()
            
            # 检测标题（保持原样）
            if stripped.startswith('#'):
                formatted_lines.append(stripped)
            # 检测列表项（保持原样）
            elif stripped.startswith('- ') or stripped.startswith('* '):
                formatted_lines.append(stripped)
            # 空行
            elif not stripped:
                formatted_lines.append("")
            # 普通段落（保持原样）
            else:
                formatted_lines.append(stripped)
        
        # 合并连续空行为单个空行，确保段落间有正确的间距
        result_lines = []
        prev_empty = False
        for line in formatted_lines:
            if line == "":
                if not prev_empty:
                    result_lines.append(line)
                prev_empty = True
            else:
                result_lines.append(line)
                prev_empty = False
        
        return '\n'.join(result_lines)
    
    async def _format_html(self, content: str, **kwargs) -> str:
        """格式化HTML输出"""
        lines = content.split('\n')
        html_parts = []
        in_list = False
        
        for line in lines:
            line = line.strip()
            
            # 检测标题
            if line.startswith('### '):
                if in_list:
                    html_parts.append("</ul>")
                    in_list = False
                html_parts.append(f"<h3>{line[4:]}</h3>")
            elif line.startswith('## '):
                if in_list:
                    html_parts.append("</ul>")
                    in_list = False
                html_parts.append(f"<h2>{line[3:]}</h2>")
            elif line.startswith('# '):
                if in_list:
                    html_parts.append("</ul>")
                    in_list = False
                html_parts.append(f"<h1>{line[2:]}</h1>")
            # 检测列表项
            elif line.startswith('- ') or line.startswith('* '):
                if not in_list:
                    html_parts.append("<ul>")
                    in_list = True
                html_parts.append(f"<li>{line[2:]}</li>")
            # 普通段落
            elif line:
                if in_list:
                    html_parts.append("</ul>")
                    in_list = False
                html_parts.append(f"<p>{line}</p>")
        
        # 关闭未结束的列表
        if in_list:
            html_parts.append("</ul>")
        
        return f"<div>{'\n'.join(html_parts)}</div>"
    
    def _validate_json_schema(self, json_content: str, schema: Dict[str, Any]) -> tuple[bool, str]:
        """
        验证JSON内容是否符合Schema
        
        :param json_content: JSON字符串
        :param schema: JSON Schema
        :return: (是否有效, 错误信息)
        """
        try:
            data = json.loads(json_content)
            
            # 检查必需字段
            required = schema.get('required', [])
            for field in required:
                if field not in data:
                    return False, f"Missing required field: {field}"
            
            # 检查字段类型
            properties = schema.get('properties', {})
            for field, prop_schema in properties.items():
                if field in data:
                    expected_type = prop_schema.get('type')
                    if expected_type:
                        actual_type = type(data[field]).__name__
                        # 类型映射
                        type_map = {
                            'string': ('str',),
                            'number': ('int', 'float'),
                            'integer': ('int',),
                            'boolean': ('bool',),
                            'array': ('list',),
                            'object': ('dict',),
                        }
                        expected_python_types = type_map.get(expected_type, (expected_type,))
                        if actual_type not in expected_python_types:
                            return False, f"Field '{field}' has wrong type. Expected {expected_type}, got {actual_type}"
            
            return True, ""
        except json.JSONDecodeError as e:
            return False, f"Invalid JSON: {str(e)}"
        except Exception as e:
            return False, str(e)
    
    def _apply_schema_constraints(self, data: Any, schema: Dict[str, Any]) -> Any:
        """
        应用Schema约束到数据
        
        :param data: 原始数据
        :param schema: JSON Schema
        :return: 符合Schema约束的数据
        """
        if not isinstance(data, dict):
            return data
        
        properties = schema.get('properties', {})
        required = schema.get('required', [])
        
        result = {}
        
        for field, prop_schema in properties.items():
            # 如果字段在数据中存在
            if field in data:
                result[field] = data[field]
            # 如果字段是必需的但不存在，设置默认值
            elif field in required:
                default = prop_schema.get('default')
                result[field] = default
        
        return result
    
    async def extract_structured_data(self, content: str) -> Dict[str, Any]:
        """
        从内容中提取结构化数据
        
        :param content: 原始内容
        :return: 结构化数据字典
        """
        try:
            # 尝试直接解析JSON
            return json.loads(content)
        except json.JSONDecodeError:
            # 尝试从文本中提取JSON块
            start = content.find('{')
            end = content.rfind('}')
            
            if start != -1 and end != -1 and start < end:
                try:
                    return json.loads(content[start:end+1])
                except json.JSONDecodeError:
                    pass
            
            # 返回原始内容作为fallback
            return {"content": content}


# ==================== 全局单例 ====================

_global_output_controller: Optional[OutputController] = None


def get_output_controller() -> OutputController:
    """获取全局输出控制器实例"""
    global _global_output_controller
    if _global_output_controller is None:
        _global_output_controller = OutputController()
    return _global_output_controller
