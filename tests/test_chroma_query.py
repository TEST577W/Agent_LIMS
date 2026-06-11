"""
测试 ChromaDB 查询修复

验证修复后的 ChromaDB query 方法能够正确工作，
不再出现 'Expected include item to be one of documents, embeddings, metadatas, distances, uris, data, got ids' 错误。
"""

import asyncio
import sys
sys.path.insert(0, "D:\\workitems\\LIMS_test_items_opt_by_ai\\4.project_code")

from src.rag.config import get_rag_config
from src.rag.vector_store.chroma_store import ChromaStore


def test_chroma_query():
    """
    测试 ChromaDB query 方法
    
    验证修复后的查询接口能够正常工作。
    """
    config = get_rag_config()
    
    # 创建 ChromaStore 实例
    chroma_store = ChromaStore(config)
    
    # 创建一个测试知识库
    kb_id = "test_kb_query"
    
    try:
        # 创建 collection
        chroma_store.create_collection(kb_id)
        
        # 插入一些测试数据
        from src.rag.document_processor.chunker import Chunk, ChunkType
        
        test_chunks = [
            Chunk(
                chunk_id="chunk1",
                content="这是测试文档的第一段内容，包含测试关键词。",
                chunk_type=ChunkType.CHILD,
                metadata={"doc_id": "doc1", "source": "test.txt", "page_num": 1}
            ),
            Chunk(
                chunk_id="chunk2",
                content="这是测试文档的第二段内容，包含更多测试信息。",
                chunk_type=ChunkType.CHILD,
                metadata={"doc_id": "doc1", "source": "test.txt", "page_num": 2}
            )
        ]
        
        # 生成简单的嵌入向量（使用随机向量模拟）
        import numpy as np
        embeddings = [np.random.rand(384).tolist() for _ in range(2)]
        
        # 插入数据
        chroma_store.insert_chunks(kb_id, test_chunks, embeddings)
        
        # 执行查询（这是之前出错的地方）
        query_vector = np.random.rand(384).tolist()
        results = chroma_store.search(kb_id, query_vector, top_k=5)
        
        # 验证结果
        assert isinstance(results, list), "检索结果应为列表类型"
        print(f"检索结果数量: {len(results)}")
        
        # 验证每个结果包含必要字段
        for result in results:
            assert "chunk_id" in result, "结果应包含 chunk_id"
            assert "content" in result, "结果应包含 content"
            assert "score" in result, "结果应包含 score"
            assert "doc_id" in result, "结果应包含 doc_id"
            assert "source" in result, "结果应包含 source"
        
        print("测试通过：ChromaDB 查询功能正常")
        
    finally:
        # 清理测试数据
        try:
            chroma_store.drop_collection(kb_id)
            print("测试数据已清理")
        except Exception as e:
            print(f"清理测试数据时出错: {e}")


def test_chroma_query_empty_kb():
    """
    测试查询空知识库
    
    验证当知识库不存在时，查询不会抛出异常。
    """
    config = get_rag_config()
    chroma_store = ChromaStore(config)
    
    kb_id = "non_existent_kb"
    
    # 查询不存在的知识库
    import numpy as np
    query_vector = np.random.rand(384).tolist()
    results = chroma_store.search(kb_id, query_vector, top_k=5)
    
    assert isinstance(results, list), "检索结果应为列表类型"
    assert len(results) == 0, "空知识库应返回空列表"
    
    print("测试通过：查询空知识库正常")


if __name__ == "__main__":
    test_chroma_query()
    test_chroma_query_empty_kb()
    print("\n所有测试通过！")