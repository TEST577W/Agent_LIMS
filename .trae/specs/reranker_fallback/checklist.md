# Reranker 自动降级机制 - 验证检查清单

- [x] Checkpoint 1: create_reranker 支持自动降级逻辑
- [x] Checkpoint 2: 配置文件包含 fallback_candidates 配置项
- [x] Checkpoint 3: bge_reranker 加载失败时自动切换到 jina
- [x] Checkpoint 4: jina 失败时自动切换到 third_party_api
- [x] Checkpoint 5: 降级过程有详细日志记录
- [x] Checkpoint 6: 所有模块导入验证通过，代码无语法错误