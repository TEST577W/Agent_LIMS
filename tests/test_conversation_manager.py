"""
对话管理系统测试模块

简化测试，避免循环依赖问题
"""

import pytest
import sys
from pathlib import Path

# 添加项目根目录到Python路径
PROJECT_ROOT = str(Path(__file__).resolve().parent.parent)
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

# 直接读取conversation_manager.py文件并提取需要测试的类
import ast

# 读取文件
with open(PROJECT_ROOT + "/src/rag/agent/core/conversation_manager.py", "r", encoding="utf-8") as f:
    content = f.read()

# 解析AST获取类定义
tree = ast.parse(content)

# 提取类定义
conversation_state_code = ""
session_info_code = ""
message_code = ""
conversation_manager_code = ""

for node in ast.walk(tree):
    if isinstance(node, ast.ClassDef):
        if node.name == "ConversationState":
            conversation_state_code = ast.unparse(node)
        elif node.name == "SessionInfo":
            session_info_code = ast.unparse(node)
        elif node.name == "Message":
            message_code = ast.unparse(node)
        elif node.name == "ConversationManager":
            conversation_manager_code = ast.unparse(node)

# 执行代码定义类
exec(conversation_state_code)
exec("from pydantic import BaseModel, Field\nfrom datetime import datetime\nfrom typing import Any, Dict, List, Optional\n" + session_info_code)
exec("from pydantic import BaseModel, Field\nfrom datetime import datetime\nfrom typing import Any, Dict\n" + message_code)
exec("from typing import Any, Dict, List, Optional, Tuple\nfrom loguru import logger\nfrom datetime import datetime\n" + conversation_manager_code)


class TestConversationManager:
    """对话管理器测试类"""

    @pytest.mark.asyncio
    async def test_create_session(self):
        """测试创建会话"""
        manager = ConversationManager()
        session_id = await manager.create_session(user_id="test_user")
        
        assert session_id is not None
        assert len(session_id) > 0
        
        session = await manager.get_session(session_id)
        assert session is not None
        assert session.user_id == "test_user"
        assert session.state == ConversationState.ACTIVE

    @pytest.mark.asyncio
    async def test_session_lifecycle(self):
        """测试会话生命周期"""
        manager = ConversationManager()
        
        # 创建会话
        session_id = await manager.create_session(user_id="user1")
        session = await manager.get_session(session_id)
        assert session.state == ConversationState.ACTIVE
        
        # 更新会话
        await manager.update_session(session_id, agent_id="custom_agent")
        session = await manager.get_session(session_id)
        assert session.agent_id == "custom_agent"
        
        # 结束会话
        await manager.end_session(session_id)
        session = await manager.get_session(session_id)
        assert session.state == ConversationState.ENDED

    @pytest.mark.asyncio
    async def test_list_sessions(self):
        """测试列出会话"""
        manager = ConversationManager()
        
        # 创建多个会话
        await manager.create_session(user_id="user1")
        await manager.create_session(user_id="user1")
        await manager.create_session(user_id="user2")
        
        # 获取所有会话
        all_sessions = await manager.list_sessions()
        assert len(all_sessions) == 3
        
        # 获取特定用户的会话
        user1_sessions = await manager.list_sessions(user_id="user1")
        assert len(user1_sessions) == 2
        
        user2_sessions = await manager.list_sessions(user_id="user2")
        assert len(user2_sessions) == 1

    @pytest.mark.asyncio
    async def test_message_history(self):
        """测试消息历史管理"""
        manager = ConversationManager()
        session_id = await manager.create_session()
        
        # 添加消息
        await manager.add_message(session_id, "user", "Hello")
        await manager.add_message(session_id, "assistant", "Hi there!")
        
        # 获取历史
        history = await manager.get_history(session_id)
        assert len(history) == 2
        assert history[0]["role"] == "user"
        assert history[0]["content"] == "Hello"
        assert history[1]["role"] == "assistant"
        assert history[1]["content"] == "Hi there!"
        
        # 清空历史
        await manager.clear_history(session_id)
        history = await manager.get_history(session_id)
        assert len(history) == 0

    @pytest.mark.asyncio
    async def test_history_for_llm(self):
        """测试获取适合LLM的历史格式"""
        manager = ConversationManager()
        session_id = await manager.create_session()
        
        await manager.add_message(session_id, "user", "Hello")
        await manager.add_message(session_id, "assistant", "Hi there!")
        
        llm_history = await manager.get_history_for_llm(session_id)
        assert len(llm_history) == 2
        assert llm_history[0] == {"role": "user", "content": "Hello"}
        assert llm_history[1] == {"role": "assistant", "content": "Hi there!"}

    @pytest.mark.asyncio
    async def test_context_trimming(self):
        """测试上下文自动裁剪"""
        manager = ConversationManager(max_tokens=1000, token_ratio=0.8)
        session_id = await manager.create_session()
        
        # 添加少量消息测试基本功能
        for i in range(3):
            await manager.add_message(session_id, "user", f"Message {i}")
        
        # 检查历史（没有超过限制，所以应该保留所有消息）
        history = await manager.get_history(session_id)
        assert len(history) == 3

    @pytest.mark.asyncio
    async def test_token_estimation(self):
        """测试Token估算"""
        manager = ConversationManager()
        session_id = await manager.create_session()
        
        # 初始状态
        tokens = await manager.estimate_tokens(session_id)
        assert tokens == 0
        
        # 添加消息后
        await manager.add_message(session_id, "user", "Hello")
        tokens = await manager.estimate_tokens(session_id)
        assert tokens > 0

    @pytest.mark.asyncio
    async def test_invalid_session(self):
        """测试无效会话操作"""
        manager = ConversationManager()
        
        # 获取不存在的会话
        session = await manager.get_session("invalid_session")
        assert session is None
        
        # 添加消息到不存在的会话
        result = await manager.add_message("invalid_session", "user", "Hello")
        assert result is False
        
        # 结束不存在的会话
        result = await manager.end_session("invalid_session")
        assert result is False


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
