"""
错误处理与恢复系统

负责错误分类、降级策略和用户友好的错误提示。
"""

from enum import Enum
from typing import Any, Dict, Optional, Callable
from loguru import logger
from pydantic import BaseModel, Field


class ErrorType(str, Enum):
    """错误类型枚举"""
    # LLM相关错误
    LLM_TIMEOUT = "llm_timeout"
    LLM_API_ERROR = "llm_api_error"
    LLM_RATE_LIMIT = "llm_rate_limit"
    LLM_AUTH_ERROR = "llm_auth_error"
    
    # 工具相关错误
    TOOL_NOT_FOUND = "tool_not_found"
    TOOL_EXECUTION_ERROR = "tool_execution_error"
    TOOL_PARAMETER_ERROR = "tool_parameter_error"
    
    # 知识库相关错误
    KB_NOT_FOUND = "kb_not_found"
    KB_EMPTY = "kb_empty"
    KB_QUERY_ERROR = "kb_query_error"
    
    # 会话相关错误
    SESSION_NOT_FOUND = "session_not_found"
    SESSION_EXPIRED = "session_expired"
    
    # 系统错误
    SYSTEM_ERROR = "system_error"
    NETWORK_ERROR = "network_error"
    VALIDATION_ERROR = "validation_error"
    
    # 未知错误
    UNKNOWN = "unknown"


class ErrorSeverity(str, Enum):
    """错误严重程度"""
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


class AgentError(BaseModel):
    """Agent错误模型"""
    model_config = {"arbitrary_types_allowed": True}
    
    error_type: ErrorType = Field(..., description="错误类型")
    message: str = Field(..., description="错误消息")
    severity: ErrorSeverity = Field(ErrorSeverity.MEDIUM, description="严重程度")
    original_error: Optional[Exception] = Field(None, description="原始异常")
    context: Dict[str, Any] = Field(default_factory=dict, description="上下文信息")
    retry_count: int = Field(0, description="重试次数")


class RecoveryStrategy(str, Enum):
    """恢复策略"""
    RETRY = "retry"
    FALLBACK = "fallback"
    NOTIFY_USER = "notify_user"
    SKIP = "skip"


class ErrorHandler:
    """
    错误处理器
    
    功能：
    1. 错误分类识别
    2. 降级策略执行
    3. 用户友好的错误提示
    
    使用示例:
        handler = ErrorHandler()
        try:
            # 执行可能出错的操作
            result = await risky_operation()
        except Exception as e:
            error = handler.classify_error(e)
            strategy = handler.get_recovery_strategy(error)
            if strategy == RecoveryStrategy.RETRY:
                result = await retry_operation()
            else:
                user_message = handler.get_user_message(error)
                return user_message
    """
    
    def __init__(self, max_retries: int = 3):
        self._max_retries = max_retries
        self._error_type_map = self._build_error_type_map()
        self._recovery_strategy_map = self._build_recovery_strategy_map()
        self._user_messages = self._build_user_messages()
    
    def _build_error_type_map(self) -> Dict[str, ErrorType]:
        """构建错误类型映射"""
        return {
            # LLM相关
            "timeout": ErrorType.LLM_TIMEOUT,
            "TimeoutError": ErrorType.LLM_TIMEOUT,
            "rate limit": ErrorType.LLM_RATE_LIMIT,
            "RateLimitError": ErrorType.LLM_RATE_LIMIT,
            "authentication": ErrorType.LLM_AUTH_ERROR,
            "AuthorizationError": ErrorType.LLM_AUTH_ERROR,
            "APIError": ErrorType.LLM_API_ERROR,
            "OpenAIError": ErrorType.LLM_API_ERROR,
            
            # 工具相关
            "tool not found": ErrorType.TOOL_NOT_FOUND,
            "ToolNotFoundError": ErrorType.TOOL_NOT_FOUND,
            "tool execution": ErrorType.TOOL_EXECUTION_ERROR,
            "ToolExecutionError": ErrorType.TOOL_EXECUTION_ERROR,
            "parameter": ErrorType.TOOL_PARAMETER_ERROR,
            "ValidationError": ErrorType.TOOL_PARAMETER_ERROR,
            
            # 知识库相关
            "knowledge base not found": ErrorType.KB_NOT_FOUND,
            "KBNotFoundError": ErrorType.KB_NOT_FOUND,
            "kb empty": ErrorType.KB_EMPTY,
            "KBEmptyError": ErrorType.KB_EMPTY,
            "query error": ErrorType.KB_QUERY_ERROR,
            
            # 会话相关
            "session not found": ErrorType.SESSION_NOT_FOUND,
            "SessionNotFoundError": ErrorType.SESSION_NOT_FOUND,
            "session expired": ErrorType.SESSION_EXPIRED,
            "SessionExpiredError": ErrorType.SESSION_EXPIRED,
            
            # 网络相关
            "ConnectionError": ErrorType.NETWORK_ERROR,
            "requests.exceptions.ConnectionError": ErrorType.NETWORK_ERROR,
            "asyncio.TimeoutError": ErrorType.NETWORK_ERROR,
        }
    
    def _build_recovery_strategy_map(self) -> Dict[ErrorType, RecoveryStrategy]:
        """构建恢复策略映射"""
        return {
            ErrorType.LLM_TIMEOUT: RecoveryStrategy.RETRY,
            ErrorType.LLM_RATE_LIMIT: RecoveryStrategy.FALLBACK,
            ErrorType.LLM_AUTH_ERROR: RecoveryStrategy.NOTIFY_USER,
            ErrorType.LLM_API_ERROR: RecoveryStrategy.RETRY,
            ErrorType.TOOL_NOT_FOUND: RecoveryStrategy.NOTIFY_USER,
            ErrorType.TOOL_EXECUTION_ERROR: RecoveryStrategy.RETRY,
            ErrorType.TOOL_PARAMETER_ERROR: RecoveryStrategy.NOTIFY_USER,
            ErrorType.KB_NOT_FOUND: RecoveryStrategy.NOTIFY_USER,
            ErrorType.KB_EMPTY: RecoveryStrategy.FALLBACK,
            ErrorType.KB_QUERY_ERROR: RecoveryStrategy.RETRY,
            ErrorType.SESSION_NOT_FOUND: RecoveryStrategy.NOTIFY_USER,
            ErrorType.SESSION_EXPIRED: RecoveryStrategy.NOTIFY_USER,
            ErrorType.NETWORK_ERROR: RecoveryStrategy.RETRY,
            ErrorType.VALIDATION_ERROR: RecoveryStrategy.NOTIFY_USER,
            ErrorType.SYSTEM_ERROR: RecoveryStrategy.FALLBACK,
            ErrorType.UNKNOWN: RecoveryStrategy.FALLBACK,
        }
    
    def _build_user_messages(self) -> Dict[ErrorType, str]:
        """构建用户友好的错误消息"""
        return {
            ErrorType.LLM_TIMEOUT: "AI服务暂时响应较慢，请稍候重试。",
            ErrorType.LLM_RATE_LIMIT: "当前请求过于频繁，请稍后再试。",
            ErrorType.LLM_AUTH_ERROR: "AI服务认证失败，请联系管理员。",
            ErrorType.LLM_API_ERROR: "AI服务暂时不可用，请稍后重试。",
            ErrorType.TOOL_NOT_FOUND: "所需功能暂未实现。",
            ErrorType.TOOL_EXECUTION_ERROR: "功能执行失败，请稍后重试。",
            ErrorType.TOOL_PARAMETER_ERROR: "输入参数有误，请检查后重试。",
            ErrorType.KB_NOT_FOUND: "未找到指定的知识库。",
            ErrorType.KB_EMPTY: "知识库为空，请先添加文档。",
            ErrorType.KB_QUERY_ERROR: "知识库查询失败，请稍后重试。",
            ErrorType.SESSION_NOT_FOUND: "会话不存在，请重新开始对话。",
            ErrorType.SESSION_EXPIRED: "会话已过期，请重新开始对话。",
            ErrorType.NETWORK_ERROR: "网络连接异常，请检查网络后重试。",
            ErrorType.VALIDATION_ERROR: "输入内容不符合要求，请检查后重试。",
            ErrorType.SYSTEM_ERROR: "系统内部错误，请稍后重试。",
            ErrorType.UNKNOWN: "发生未知错误，请稍后重试。",
        }
    
    def classify_error(self, exception: Exception, context: Optional[Dict[str, Any]] = None) -> AgentError:
        """
        分类错误类型
        
        :param exception: 异常对象
        :param context: 上下文信息
        :return: AgentError对象
        """
        error_message = str(exception).lower()
        error_class = exception.__class__.__name__
        
        # 优先根据错误消息匹配
        error_type = ErrorType.UNKNOWN
        for keyword, et in self._error_type_map.items():
            if keyword.lower() in error_message:
                error_type = et
                break
        
        # 如果没有匹配，根据异常类名匹配
        if error_type == ErrorType.UNKNOWN:
            for keyword, et in self._error_type_map.items():
                if keyword == error_class:
                    error_type = et
                    break
        
        # 确定严重程度
        severity = self._get_severity(error_type)
        
        return AgentError(
            error_type=error_type,
            message=str(exception),
            severity=severity,
            original_error=exception,
            context=context or {},
        )
    
    def _get_severity(self, error_type: ErrorType) -> ErrorSeverity:
        """确定错误严重程度"""
        critical_errors = {
            ErrorType.LLM_AUTH_ERROR,
            ErrorType.SYSTEM_ERROR,
        }
        high_errors = {
            ErrorType.LLM_TIMEOUT,
            ErrorType.LLM_API_ERROR,
            ErrorType.NETWORK_ERROR,
        }
        medium_errors = {
            ErrorType.LLM_RATE_LIMIT,
            ErrorType.TOOL_EXECUTION_ERROR,
            ErrorType.KB_QUERY_ERROR,
        }
        
        if error_type in critical_errors:
            return ErrorSeverity.CRITICAL
        elif error_type in high_errors:
            return ErrorSeverity.HIGH
        elif error_type in medium_errors:
            return ErrorSeverity.MEDIUM
        else:
            return ErrorSeverity.LOW
    
    def get_recovery_strategy(self, error: AgentError) -> RecoveryStrategy:
        """
        获取恢复策略
        
        :param error: AgentError对象
        :return: 恢复策略
        """
        return self._recovery_strategy_map.get(error.error_type, RecoveryStrategy.FALLBACK)
    
    def get_user_message(self, error: AgentError) -> str:
        """
        获取用户友好的错误消息
        
        :param error: AgentError对象
        :return: 用户友好的错误消息
        """
        return self._user_messages.get(error.error_type, self._user_messages[ErrorType.UNKNOWN])
    
    async def execute_recovery(
        self,
        error: AgentError,
        operation: Optional[Callable] = None,
        fallback_operation: Optional[Callable] = None
    ) -> Any:
        """
        执行恢复策略
        
        :param error: AgentError对象
        :param operation: 重试操作
        :param fallback_operation: 降级操作
        :return: 恢复结果或错误消息
        """
        strategy = self.get_recovery_strategy(error)
        
        if strategy == RecoveryStrategy.RETRY and operation and error.retry_count < self._max_retries:
            logger.info(f"Retry operation, attempt {error.retry_count + 1}/{self._max_retries}")
            error.retry_count += 1
            try:
                return await operation()
            except Exception as e:
                new_error = self.classify_error(e, error.context)
                new_error.retry_count = error.retry_count
                return await self.execute_recovery(new_error, operation, fallback_operation)
        
        elif strategy == RecoveryStrategy.FALLBACK and fallback_operation:
            logger.info("Using fallback operation")
            try:
                return await fallback_operation()
            except Exception as e:
                logger.error(f"Fallback operation failed: {e}")
                return self.get_user_message(error)
        
        return self.get_user_message(error)


# ==================== 全局单例 ====================

_global_error_handler: Optional[ErrorHandler] = None


def get_error_handler() -> ErrorHandler:
    """获取全局错误处理器实例"""
    global _global_error_handler
    if _global_error_handler is None:
        _global_error_handler = ErrorHandler()
    return _global_error_handler
