# Checklist

- [x] `rag_config.yaml` 中 `retriever.reranker.model` 设置为 `"bge_reranker"`
- [x] `create_reranker` 函数正确读取 `retriever.reranker.model` 配置
- [x] 当 `model == "bge_reranker"` 时，`create_reranker` 返回 `BGEReranker` 实例
- [x] `BGEReranker` 使用正确的模型名称 (`BAAI/bge-reranker-large`)
