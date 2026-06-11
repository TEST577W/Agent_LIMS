# 修复 Rerank 模型配置问题 Spec

## Why
当前项目中 rerank 模型配置没有正确使用 `rag_config.yaml` 中指定的 `bge_reranker` 模型，而是使用了 `third_party_api` 中的 `qwen3-rerank` 模型。

## What Changes
- 检查 `create_reranker` 函数的配置读取逻辑
- 确保 `retriever.reranker.model` 配置被正确读取和使用
- 如有必要，修复配置路径或添加调试日志

## Impact
- 受影响代码：`src/rag/retriever/reranker.py`
- 受影响配置：`config/rag_config.yaml`

## ADDED Requirements
### Requirement: Reranker 模型配置正确加载
当 `rag_config.yaml` 中 `retriever.reranker.model` 设置为 `"bge_reranker"` 时，系统 SHALL 使用 `BGEReranker` 本地模型。

#### Scenario: 使用 bge_reranker 模型
- **GIVEN** `rag_config.yaml` 中 `retriever.reranker.model` 设置为 `"bge_reranker"`
- **WHEN** 调用 `create_reranker()` 创建重排序器
- **THEN** 返回 `BGEReranker` 实例，使用 `BAAI/bge-reranker-large` 模型

#### Scenario: 使用 third_party_api 模型
- **GIVEN** `rag_config.yaml` 中 `retriever.reranker.model` 设置为 `"third_party_api"`
- **WHEN** 调用 `create_reranker()` 创建重排序器
- **THEN** 返回 `ThirdPartyAPIReranker` 实例，使用配置的 API 模型

## MODIFIED Requirements
### Requirement: create_reranker 函数
修改 `create_reranker` 函数，确保正确根据 `retriever.reranker.model` 配置创建对应的 reranker 实例。

## REMOVED Requirements
无

## 验证方法
1. 检查配置加载日志，确认 `model` 字段被正确读取
2. 验证创建的 reranker 类型与配置一致
3. 如使用 `bge_reranker`，确认使用的是 `BAAI/bge-reranker-large` 模型
