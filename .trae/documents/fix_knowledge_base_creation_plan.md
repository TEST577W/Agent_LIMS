# 知识库创建失败修复计划

## 问题分析

根据错误日志：
```
创建知识库 Collection 失败: Collection [rag_4a12daea-af7a-49ed-af00-74d9c02cf8b8] does not exist
```

**根本原因**：在 `milvus_client_factory.py` 文件中，创建 Milvus 客户端时使用了错误的数据库路径。

当前代码（第 30 行）：
```python
client = MilvusClient("src\\rag\\vector_store\\DB\\" + local_path.name)
```

问题在于：
1. `resolve_local_milvus_path()` 函数已经计算出正确的绝对路径（如 `D:\workitems\LIMS_test_items_opt_by_ai\4.project_code\data\milvus\milvus_demo.db`）
2. 但创建客户端时只使用了文件名 `local_path.name`（如 `milvus_demo.db`）
3. 导致 Milvus 连接到了错误的位置（`src/rag/vector_store/DB/milvus_demo.db`），而不是正确的数据库路径
4. 这使得 `has_collection()` 检查返回 False（因为连接到了空数据库），然后创建时可能因状态问题抛出异常

## 修复方案

修改 `milvus_client_factory.py` 第 30 行，使用正确的绝对路径：

```python
client = MilvusClient(str(local_path))
```

## 修改文件

- `src/rag/vector_store/milvus_client_factory.py`：修复数据库路径问题

## 验证方式

创建知识库时不再抛出 "Collection does not exist" 错误，能够正常创建并使用知识库。