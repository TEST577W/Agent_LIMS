# Reranker 自动降级机制 - 产品需求文档

## Overview
- **Summary**: 实现 Reranker 模型加载失败时的自动降级切换机制，当首选模型（如 bge_reranker）加载超时或失败时，自动尝试切换到备用方案（jina 或 third_party_api）
- **Purpose**: 提高系统稳定性，确保即使本地模型加载失败，系统仍能正常运行
- **Target Users**: 所有使用 RAG 系统的用户

## Goals
- 当 bge_reranker 加载超时/失败时，自动尝试 jina 方案
- 当 jina 也失败时，自动尝试 third_party_api 方案
- 支持配置降级优先级顺序
- 提供详细的降级日志记录

## Non-Goals (Out of Scope)
- 不修改现有 reranker 的核心实现
- 不改变 API 接口

## Background & Context
当前系统在启动时预加载 reranker 模型，但如果本地模型（如 bge_reranker）加载超时，会导致整个预加载失败或服务不可用。需要实现自动降级机制。

## Functional Requirements
- **FR-1**: 支持配置降级候选列表（fallback_candidates）
- **FR-2**: bge_reranker 加载失败时自动尝试下一个候选
- **FR-3**: 每个候选尝试都有超时限制
- **FR-4**: 记录降级过程日志

## Non-Functional Requirements
- **NFR-1**: 降级切换过程不影响服务启动
- **NFR-2**: 降级日志清晰可追溯

## Constraints
- 降级顺序应优先使用本地模型，再使用远程 API

## Assumptions
- 配置文件中已正确配置了 jina 和 third_party_api 的 API 密钥

## Acceptance Criteria

### AC-1: 降级机制触发
- **Given**: bge_reranker 加载超时
- **When**: 启动预加载时
- **Then**: 自动尝试 jina 方案
- **Verification**: `programmatic`

### AC-2: 多级降级
- **Given**: bge_reranker 和 jina 都失败
- **When**: 启动预加载时
- **Then**: 自动尝试 third_party_api 方案
- **Verification**: `programmatic`

### AC-3: 降级日志
- **Given**: 发生降级切换
- **When**: 任何候选失败时
- **Then**: 日志记录降级原因和切换目标
- **Verification**: `human-judgement`

## Open Questions
- [ ] 是否需要支持自定义降级顺序？