"""
LLM路由器测试模块
"""

import pytest
from unittest.mock import AsyncMock, patch, MagicMock
import sys
from pathlib import Path

# 添加项目根目录到Python路径
PROJECT_ROOT = str(Path(__file__).resolve().parent.parent)
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

# 直接导入LLM路由器，避免导入完整的RAG模块导致循环依赖
import importlib.util
spec = importlib.util.spec_from_file_location("llm_router", PROJECT_ROOT + "/src/rag/llm/llm_router.py")
llm_router_module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(llm_router_module)
LLMRouter = llm_router_module.LLMRouter
LLMResponse = llm_router_module.LLMResponse


class TestLLMRouter:
    """LLM路由器测试类"""

    def test_config_loading(self):
        """测试配置加载"""
        config = {
            "default_model": "test-model",
            "models": {
                "test-model": {
                    "api_key": "test-key",
                    "api_base": "http://localhost:8080",
                    "temperature": 0.5,
                    "max_tokens": 1024,
                    "timeout": 30,
                }
            }
        }
        
        router = LLMRouter(config)
        assert router._default_model == "test-model"
        assert router.available_models == ["test-model"]

    def test_available_models(self):
        """测试获取可用模型列表"""
        config = {
            "default_model": "model1",
            "models": {
                "model1": {"api_key": "key1", "api_base": "http://localhost"},
                "model2": {"api_key": "key2", "api_base": "http://localhost"},
                "model3": {"api_key": "key3", "api_base": "http://localhost"},
            }
        }
        
        router = LLMRouter(config)
        models = router.available_models
        assert len(models) == 3
        assert "model1" in models
        assert "model2" in models
        assert "model3" in models

    @pytest.mark.asyncio
    async def test_chat_single_message(self):
        """测试单消息调用"""
        config = {
            "default_model": "test-model",
            "models": {
                "test-model": {
                    "api_key": "test-key",
                    "api_base": "http://localhost:8080",
                }
            }
        }
        
        router = LLMRouter(config)
        
        # Mock the OpenAI client
        with patch.object(router, '_get_client') as mock_get_client:
            mock_client = AsyncMock()
            mock_response = MagicMock()
            mock_response.choices = [MagicMock()]
            mock_response.choices[0].message.content = "Hello, world!"
            mock_response.usage.prompt_tokens = 10
            mock_response.usage.completion_tokens = 5
            mock_response.usage.total_tokens = 15
            mock_response.choices[0].finish_reason = "stop"
            mock_client.chat.completions.create = AsyncMock(return_value=mock_response)
            mock_get_client.return_value = mock_client
            
            response = await router.chat("Hello")
            
            assert isinstance(response, LLMResponse)
            assert response.content == "Hello, world!"
            assert response.model_name == "test-model"
            assert response.token_usage["total_tokens"] == 15

    @pytest.mark.asyncio
    async def test_chat_with_messages_list(self):
        """测试消息列表调用"""
        config = {
            "default_model": "test-model",
            "models": {
                "test-model": {
                    "api_key": "test-key",
                    "api_base": "http://localhost:8080",
                }
            }
        }
        
        router = LLMRouter(config)
        
        with patch.object(router, '_get_client') as mock_get_client:
            mock_client = AsyncMock()
            mock_response = MagicMock()
            mock_response.choices = [MagicMock()]
            mock_response.choices[0].message.content = "Response from messages"
            mock_response.usage.prompt_tokens = 20
            mock_response.usage.completion_tokens = 10
            mock_response.usage.total_tokens = 30
            mock_response.choices[0].finish_reason = "stop"
            mock_client.chat.completions.create = AsyncMock(return_value=mock_response)
            mock_get_client.return_value = mock_client
            
            messages = [
                {"role": "system", "content": "You are a helpful assistant"},
                {"role": "user", "content": "What is AI?"}
            ]
            response = await router.chat(messages)
            
            assert response.content == "Response from messages"
            assert response.model_name == "test-model"

    @pytest.mark.asyncio
    async def test_chat_with_different_model(self):
        """测试指定不同模型"""
        config = {
            "default_model": "model1",
            "models": {
                "model1": {"api_key": "key1", "api_base": "http://localhost"},
                "model2": {"api_key": "key2", "api_base": "http://localhost"},
            }
        }
        
        router = LLMRouter(config)
        
        with patch.object(router, '_get_client') as mock_get_client:
            mock_client = AsyncMock()
            mock_response = MagicMock()
            mock_response.choices = [MagicMock()]
            mock_response.choices[0].message.content = "Response from model2"
            mock_response.usage.prompt_tokens = 5
            mock_response.usage.completion_tokens = 5
            mock_response.usage.total_tokens = 10
            mock_response.choices[0].finish_reason = "stop"
            mock_client.chat.completions.create = AsyncMock(return_value=mock_response)
            mock_get_client.return_value = mock_client
            
            response = await router.chat("Hello", model_name="model2")
            
            assert response.content == "Response from model2"
            assert response.model_name == "model2"
            mock_get_client.assert_called_with("model2")

    @pytest.mark.asyncio
    async def test_stream_response(self):
        """测试流式响应"""
        config = {
            "default_model": "test-model",
            "models": {
                "test-model": {
                    "api_key": "test-key",
                    "api_base": "http://localhost:8080",
                }
            }
        }
        
        router = LLMRouter(config)
        
        async def mock_stream():
            chunks = ["Hello", " ", "World", "!"]
            for chunk in chunks:
                mock_chunk = MagicMock()
                mock_chunk.choices = [MagicMock()]
                mock_chunk.choices[0].delta.content = chunk
                yield mock_chunk
        
        with patch.object(router, '_get_client') as mock_get_client:
            mock_client = AsyncMock()
            mock_client.chat.completions.create = AsyncMock(return_value=mock_stream())
            mock_get_client.return_value = mock_client
            
            result = []
            async for chunk in router.stream("Hello"):
                result.append(chunk)
            
            assert "".join(result) == "Hello World!"

    def test_model_not_configured(self):
        """测试调用未配置的模型"""
        config = {
            "default_model": "model1",
            "models": {
                "model1": {"api_key": "key1", "api_base": "http://localhost"},
            }
        }
        
        router = LLMRouter(config)
        
        with pytest.raises(ValueError, match="模型 model2 未配置"):
            router._get_client("model2")

    def test_config_access_direct(self):
        """测试直接配置访问"""
        config_dict = {
            "default_model": "qwen-plus",
            "models": {
                "qwen-plus": {"api_key": "", "api_base": "http://localhost"},
                "gpt-4o-mini": {"api_key": "", "api_base": ""},
            }
        }
        
        router = LLMRouter(config_dict)
        assert router._default_model == "qwen-plus"
        assert len(router.available_models) == 2
        assert "qwen-plus" in router.available_models
        assert "gpt-4o-mini" in router.available_models


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
