# ChromaDB 查询错误修复计划

## 问题分析

当用户询问知识库相关问题时，出现以下错误：
```
Expected include item to be one of documents, embeddings, metadatas, distances, uris, data, got ids
```

**根本原因**：ChromaDB 新版本中，`collection.get()` 和 `collection.query()` 方法的 `include` 参数不再支持 `"ids"` 选项，但代码中仍在多处使用。

## 需要修改的文件

**文件**：`src/rag/vector_store/chroma_store.py`

**修改位置**：
1. `delete_by_doc_id` 方法（第 167-170 行）- `include=["ids"]` 改为 `include=[]`
2. `get_all_child_chunks` 方法（第 188-191 行）- `include=["ids", "documents", "metadatas"]` 改为 `include=["documents", "metadatas"]`
3. `get_parent_chunks` 方法（第 302-305 行）- `include=["ids", "documents", "metadatas"]` 改为 `include=["documents", "metadatas"]`

## 修复方案

ChromaDB 新版本中，文档 ID 会默认返回，无需在 `include` 参数中指定。只需移除 `include` 中的 `"ids"` 即可。

## 验证计划

修复完成后，运行测试文件验证：
- `tests/test_chroma_query.py`

## 风险评估

- 低风险：修改仅涉及参数调整，不影响业务逻辑
- 兼容性：移除 `"ids"` 后，ID 仍会默认返回，不影响后续数据处理
