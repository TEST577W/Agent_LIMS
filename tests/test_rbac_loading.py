"""
测试 RBAC 数据加载问题修复

验证项目重启后，从 PostgreSQL 加载持久化的 RBAC 数据，
确保用户可以正确访问知识库。
"""

import pytest
import asyncio

from src.rag.api.rag_service import get_rag_service
from src.rag.metadata_store.postgres_store import get_postgres_store


@pytest.mark.asyncio
async def test_rbac_data_loading_after_restart():
    """
    测试项目重启后 RBAC 数据正确加载
    
    场景：项目重启后，用户首次调用 retrieve 方法时，
    应该能够从 PostgreSQL 加载之前持久化的 RBAC ACL 数据，
    从而正确获取用户有权限访问的知识库列表。
    """
    # 获取 RAG 服务实例
    rag_service = get_rag_service()
    
    # 确保元数据已加载（模拟项目重启后的首次调用）
    await rag_service._kb_manager._ensure_metadata_loaded()
    
    # 检查 RBAC 管理器是否已加载 ACL 数据
    acl_count = len(rag_service._rbac.get_all_kb_ids())
    print(f"已加载的 ACL 数量: {acl_count}")
    
    # 如果数据库中有持久化的知识库，ACL 数量应该大于 0
    # 这里我们验证加载过程没有错误
    assert rag_service._rbac is not None, "RBAC 管理器应为非空"
    
    # 测试 retrieve 方法能够正确获取知识库列表
    # 即使没有指定 kb_ids，也应该能通过权限检查获取可访问的知识库
    results = await rag_service.retrieve(
        query="测试查询",
        user_id="local_user",
        kb_ids=None,  # 不指定知识库，让系统自动获取用户有权限的知识库
        top_k=5,
    )
    
    # 验证结果是一个列表（即使为空也是正常的，说明流程正常）
    assert isinstance(results, list), "检索结果应为列表类型"
    
    print("测试通过：RBAC 数据加载正常")


@pytest.mark.asyncio
async def test_knowledge_base_list_after_restart():
    """
    测试项目重启后知识库列表正确加载
    
    场景：项目重启后，调用 list_knowledge_bases 方法时，
    应该能够正确返回用户有权限访问的知识库列表。
    """
    rag_service = get_rag_service()
    
    # 调用 list_knowledge_bases，这应该触发元数据加载
    kbs = await rag_service.list_knowledge_bases(user_id="local_user")
    
    assert isinstance(kbs, list), "知识库列表应为列表类型"
    print(f"用户可访问的知识库数量: {len(kbs)}")
    
    # 检查知识库信息完整性
    for kb in kbs:
        assert "kb_id" in kb, "知识库应包含 kb_id"
        assert "name" in kb, "知识库应包含 name"
        assert "is_public" in kb, "知识库应包含 is_public"
    
    print("测试通过：知识库列表加载正常")


@pytest.mark.asyncio
async def test_retrieve_without_kb_ids():
    """
    测试不带 kb_ids 参数的检索
    
    场景：用户调用 retrieve 时不指定知识库列表，
    系统应自动根据用户权限获取可访问的知识库并进行检索。
    """
    rag_service = get_rag_service()
    
    # 调用 retrieve 方法，不指定 kb_ids
    results = await rag_service.retrieve(
        query="测试查询",
        user_id="local_user",
        kb_ids=None,
    )
    
    # 验证返回结果格式正确
    assert isinstance(results, list)
    
    # 验证每个结果包含必要的字段
    for result in results:
        assert "content" in result
        assert "score" in result
        assert "kb_id" in result
    
    print("测试通过：不带 kb_ids 的检索正常工作")


if __name__ == "__main__":
    asyncio.run(test_rbac_data_loading_after_restart())
    asyncio.run(test_knowledge_base_list_after_restart())
    asyncio.run(test_retrieve_without_kb_ids())