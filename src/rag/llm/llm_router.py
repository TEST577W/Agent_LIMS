"""
LLM路由器 - 统一的LLM集成层

提供统一的LLM调用接口，支持多模型切换、流式响应和重试机制。

设计原则：
1. 统一接口：所有LLM服务使用相同的调用接口
2. 多模型支持：支持OpenAI、DashScope、自定义API等
3. 流式响应：支持SSE流式输出
4. 重试机制：自动重试失败请求
5. 错误处理：统一的错误分类和降级策略
"""

from typing import AsyncGenerator, Dict, List, Optional, Union

from loguru import logger
from tenacity import AsyncRetrying, stop_after_attempt, wait_exponential, retry_if_exception_type
from openai import AsyncOpenAI, APIError, APIConnectionError, RateLimitError
from pydantic import BaseModel, Field


class LLMConfig(BaseModel):
    """LLM配置"""
    model_config = {"protected_namespaces": ()}
    
    model_name: str = Field(..., description="模型名称")
    api_key: str = Field("", description="API密钥")
    api_base: str = Field("", description="API基础地址")
    temperature: float = Field(0.7, description="温度参数")
    max_tokens: int = Field(4096, description="最大Token数")
    timeout: int = Field(30, description="超时时间（秒）")


class LLMResponse(BaseModel):
    """LLM响应"""
    model_config = {"protected_namespaces": ()}
    
    content: str = Field("", description="响应内容")
    model_name: str = Field("", description="使用的模型名称")
    token_usage: Dict[str, int] = Field(default_factory=dict, description="Token使用统计")
    finish_reason: str = Field("", description="结束原因")


class LLMRouter:
    """
    LLM路由器 - 统一管理多个LLM模型
    
    使用示例:
        router = LLMRouter()
        await router.preinitialize()  # 预初始化（可选，用于启动时）
        response = await router.chat("你好")
        
        # 指定模型
        response = await router.chat("你好", model_name="qwen-plus")
        
        # 流式响应
        async for chunk in router.stream("你好"):
            print(chunk)
    """
    
    def __init__(self, config: Optional[Dict] = None):
        self._config = config or {}
        self._clients: Dict[str, AsyncOpenAI] = {}
        self._default_model = self._config.get("default_model", "qwen-plus")
    
    async def preinitialize(self) -> dict:
        """
        预初始化所有配置的 LLM 客户端连接，减少首次调用延迟
        
        Returns:
            dict: 预初始化结果，包含各模型的状态
        """
        results = {}
        models_config = self._config.get("models", {})
        
        logger.info("开始 LLMRouter 预初始化...")
        
        for model_name in models_config.keys():
            try:
                logger.info(f"预初始化模型客户端: {model_name}")
                client = self._get_client(model_name)
                results[model_name] = client is not None
                logger.info(f"模型 {model_name} 预初始化完成")
            except Exception as e:
                logger.warning(f"模型 {model_name} 预初始化失败: {e}")
                results[model_name] = False
        
        logger.info(f"LLMRouter 预初始化完成: {results}")
        return results
    
    @property
    def available_models(self) -> List[str]:
        """获取可用模型列表"""
        models = self._config.get("models", {})
        return list(models.keys())
    
    def _get_client(self, model_name: str) -> AsyncOpenAI:
        """获取指定模型的客户端"""
        if model_name in self._clients:
            return self._clients[model_name]
        
        models_config = self._config.get("models", {})
        model_config = models_config.get(model_name)
        
        if not model_config:
            raise ValueError(f"模型 {model_name} 未配置")
        
        api_key = model_config.get("api_key", "")
        api_base = model_config.get("api_base", "")
        
        client = AsyncOpenAI(
            api_key=api_key,
            base_url=api_base if api_base else None,
            timeout=model_config.get("timeout", 30),
        )
        
        self._clients[model_name] = client
        return client
    
    def _get_model_config(self, model_name: str) -> Dict:
        """获取模型配置"""
        models_config = self._config.get("models", {})
        return models_config.get(model_name, {})
    
    async def chat(
        self,
        messages: Union[str, List[Dict[str, str]]],
        model_name: Optional[str] = None,
        temperature: Optional[float] = None,
        max_tokens: Optional[int] = None,
        **kwargs,
    ) -> LLMResponse:
        """
        同步调用LLM
        
        Args:
            messages: 消息列表或单个字符串
            model_name: 模型名称（默认为默认模型）
            temperature: 温度参数（覆盖配置）
            max_tokens: 最大Token数（覆盖配置）
        
        Returns:
            LLMResponse对象
        """
        model_name = model_name or self._default_model
        client = self._get_client(model_name)
        model_config = self._get_model_config(model_name)
        
        # 处理消息格式
        if isinstance(messages, str):
            messages = [{"role": "user", "content": messages}]
        
        # 使用配置或默认值
        temp = temperature if temperature is not None else model_config.get("temperature", 0.7)
        tokens = max_tokens if max_tokens is not None else model_config.get("max_tokens", 4096)
        
        async def _call_llm():
            response = await client.chat.completions.create(
                model=model_name,
                messages=messages,
                temperature=temp,
                max_tokens=tokens,
                **kwargs,
            )
            
            return LLMResponse(
                content=response.choices[0].message.content,
                model_name=model_name,
                token_usage={
                    "prompt_tokens": response.usage.prompt_tokens,
                    "completion_tokens": response.usage.completion_tokens,
                    "total_tokens": response.usage.total_tokens,
                },
                finish_reason=response.choices[0].finish_reason,
            )
        
        # 带重试的调用
        try:
            async for attempt in AsyncRetrying(
                stop=stop_after_attempt(3),
                wait=wait_exponential(multiplier=1, min=1, max=5),
                retry=retry_if_exception_type((APIError, APIConnectionError, RateLimitError)),
                before_sleep=lambda retry_state: logger.warning(
                    f"LLM调用失败，第 {retry_state.attempt_number} 次重试..."
                ),
            ):
                with attempt:
                    return await _call_llm()
        except Exception as e:
            logger.error(f"LLM调用失败（已重试3次）: {e}")
            raise
    
    async def stream(
        self,
        messages: Union[str, List[Dict[str, str]]],
        model_name: Optional[str] = None,
        temperature: Optional[float] = None,
        max_tokens: Optional[int] = None,
        **kwargs,
    ) -> AsyncGenerator[str, None]:
        """
        流式调用LLM
        
        Args:
            messages: 消息列表或单个字符串
            model_name: 模型名称（默认为默认模型）
            temperature: 温度参数（覆盖配置）
            max_tokens: 最大Token数（覆盖配置）
        
        Yields:
            流式响应的每个chunk
        """
        model_name = model_name or self._default_model
        client = self._get_client(model_name)
        model_config = self._get_model_config(model_name)
        
        # 处理消息格式
        if isinstance(messages, str):
            messages = [{"role": "user", "content": messages}]
        
        # 使用配置或默认值
        temp = temperature if temperature is not None else model_config.get("temperature", 0.7)
        tokens = max_tokens if max_tokens is not None else model_config.get("max_tokens", 4096)
        
        async def _stream_llm():
            stream = await client.chat.completions.create(
                model=model_name,
                messages=messages,
                temperature=temp,
                max_tokens=tokens,
                stream=True,
                **kwargs,
            )
            
            async for chunk in stream:
                if chunk.choices:
                    content = chunk.choices[0].delta.content or ""
                    if content:
                        yield content
        
        # 带重试的调用
        try:
            async for attempt in AsyncRetrying(
                stop=stop_after_attempt(3),
                wait=wait_exponential(multiplier=1, min=1, max=5),
                retry=retry_if_exception_type((APIError, APIConnectionError, RateLimitError)),
                before_sleep=lambda retry_state: logger.warning(
                    f"LLM流式调用失败，第 {retry_state.attempt_number} 次重试..."
                ),
            ):
                with attempt:
                    async for content in _stream_llm():
                        yield content
                    return
        except Exception as e:
            logger.exception(e)
            logger.error(f"LLM流式调用失败（已重试3次）: {e}")
            raise
    
    async def generate_embedding(
        self,
        text: str,
        model_name: Optional[str] = None,
    ) -> List[float]:
        """
        生成文本嵌入向量
        
        Args:
            text: 输入文本
            model_name: 模型名称
        
        Returns:
            嵌入向量列表
        """
        model_name = model_name or self._default_model
        client = self._get_client(model_name)
        
        try:
            response = await client.embeddings.create(
                input=text,
                model=model_name,
            )
            return response.data[0].embedding
        except Exception as e:
            logger.exception(e)
            logger.error(f"生成嵌入向量失败: {e}")
            raise


# ==================== 全局单例 ====================

_global_llm_router: Optional[LLMRouter] = None


def get_llm_router(config: Optional[Dict] = None) -> LLMRouter:
    """获取全局LLM路由器实例"""
    global _global_llm_router
    if _global_llm_router is None:
        from src.rag.config import get_rag_config
        rag_config = get_rag_config()
        llm_config = rag_config.get("llm", {})
        _global_llm_router = LLMRouter(llm_config)
    return _global_llm_router
