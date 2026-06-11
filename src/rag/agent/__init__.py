"""
Agent模块

提供Agent决策引擎、工具调用框架、对话管理、输出控制等核心能力。
"""

from .core.rag_agent import RAGAgent, AgentResult, get_rag_agent
from .core.conversation_manager import (
    ConversationManager,
    ConversationState,
    SessionInfo,
    Message,
    get_conversation_manager,
)
from .core.output_controller import (
    OutputController,
    OutputFormat,
    OutputConfig,
    OutputResult,
    get_output_controller,
)
from .tools.base import (
    BaseTool,
    ToolParameter,
    ToolMetadata,
    ToolRegistry,
    get_tool_registry,
    tool,
)
from .tools.rag_tool import (
    RAGSearchTool,
    RAGSearchWithMemoryTool,
    KnowledgeBaseListTool,
)
from .tools.tool_selector import ToolSelector, get_tool_selector

__all__ = [
    "RAGAgent",
    "AgentResult",
    "get_rag_agent",
    "ConversationManager",
    "ConversationState",
    "SessionInfo",
    "Message",
    "get_conversation_manager",
    "OutputController",
    "OutputFormat",
    "OutputConfig",
    "OutputResult",
    "get_output_controller",
    "BaseTool",
    "ToolParameter",
    "ToolMetadata",
    "ToolRegistry",
    "get_tool_registry",
    "tool",
    "RAGSearchTool",
    "RAGSearchWithMemoryTool",
    "KnowledgeBaseListTool",
    "ToolSelector",
    "get_tool_selector",
]
