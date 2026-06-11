# Tasks

## Task 1: 调查并修复 rerank 模型配置问题
- [x] 1.1: 检查 `create_reranker` 函数，确认配置读取逻辑正确
- [x] 1.2: 检查 YAML 配置是否正确（`model: "bge_reranker"`）
- [x] 1.3: 验证修复后 reranker 正确使用 `BGEReranker`

## Task Dependencies
- Task 1.3 依赖于 Task 1.1 和 Task 1.2 的完成
