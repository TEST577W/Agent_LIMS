# Reranker 自动降级机制 - 实现计划

## [x] Task 1: 修改 reranker.py 添加降级机制
- **Priority**: P0
- **Depends On**: None
- **Description**: 
  - 修改 create_reranker 函数，添加自动降级逻辑
  - 实现超时机制
  - 添加详细降级日志
- **Acceptance Criteria Addressed**: AC-1, AC-2, AC-3
- **Test Requirements**:
  - `programmatic`: 验证降级逻辑正常工作
  - `human-judgement`: 验证降级日志清晰

## [x] Task 2: 更新配置文件添加降级候选配置
- **Priority**: P0
- **Depends On**: Task 1
- **Description**: 
  - 在 rag_config.yaml 中添加 fallback_candidates 配置
- **Acceptance Criteria Addressed**: FR-1
- **Test Requirements**:
  - `programmatic`: 验证配置正确加载

## [ ] Task 3: 更新 RAGService.preload 使用新的降级机制
- **Priority**: P0
- **Depends On**: Task 1
- **Description**: 
  - 更新预加载逻辑使用支持降级的 reranker 创建函数
- **Acceptance Criteria Addressed**: AC-1, AC-2
- **Test Requirements**:
  - `programmatic`: 验证预加载时自动降级生效