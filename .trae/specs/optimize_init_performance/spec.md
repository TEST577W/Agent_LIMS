# RAG 初始化性能优化 - 产品需求文档

## Overview
- **Summary**: 将用户提问时触发的耗时初始化操作提前到程序启动阶段执行，减少首次查询的响应延迟
- **Purpose**: 优化用户体验，减少首次提问的等待时间
- **Target Users**: 所有使用 RAG 系统的用户，特别是首次使用的用户

## Goals
- 将 Embedding 模型加载移到启动阶段
- 将 Reranker 模型加载移到启动阶段
- 将知识库元数据缓存预加载移到启动阶段
- 将 LLM 客户端初始化移到启动阶段
- 将 RAGAgent 和工具选择器初始化移到启动阶段

## Non-Goals (Out of Scope)
- 不修改核心业务逻辑
- 不改变数据存储方式
- 不影响现有功能的正确性
- 不修改 API 接口

## Background & Context
当前系统采用懒加载策略，多个核心组件在首次使用时才初始化：
- Embedding 模型（本地模型如 BAAI/bge-large-zh-v1.5）
- Reranker 模型（如 BAAI/bge-reranker-large）
- 知识库元数据缓存（从 PostgreSQL 加载）
- LLM 客户端连接
- RAGAgent 和 ToolSelector

这导致用户首次提问时需要等待所有这些组件初始化，造成较长的响应延迟。

## Functional Requirements
- **FR-1**: 在应用启动时预加载 Embedding 模型
- **FR-2**: 在应用启动时预加载 Reranker 模型
- **FR-3**: 在应用启动时预加载知识库元数据缓存
- **FR-4**: 在应用启动时初始化 LLM 客户端连接
- **FR-5**: 在应用启动时初始化 RAGAgent 和 ToolSelector

## Non-Functional Requirements
- **NFR-1**: 启动时间增加不超过 30 秒（取决于模型大小）
- **NFR-2**: 首次查询响应时间减少 50% 以上
- **NFR-3**: 不影响运行时性能

## Constraints
- **Technical**: Python async context manager 生命周期管理
- **Dependencies**: 模型文件必须可用，PostgreSQL 必须在启动时运行

## Assumptions
- 应用启动时 PostgreSQL 服务已就绪
- 模型文件已下载或可通过网络获取
- 系统有足够内存加载模型

## Acceptance Criteria

### AC-1: Embedding 模型预加载
- **Given**: 应用启动中
- **When**: 执行 lifespan startup
- **Then**: Embedding 模型应被加载到内存
- **Verification**: `programmatic` - 检查 Embedder._model 不为 None

### AC-2: Reranker 模型预加载
- **Given**: 应用启动中
- **When**: 执行 lifespan startup
- **Then**: Reranker 模型应被加载到内存（如果启用）
- **Verification**: `programmatic` - 检查 BGEReranker._model 不为 None

### AC-3: 元数据缓存预加载
- **Given**: 应用启动中
- **When**: 执行 lifespan startup
- **Then**: 知识库元数据应从 PostgreSQL 加载到内存缓存
- **Verification**: `programmatic` - 检查 KnowledgeBaseManager._metadata_loaded 为 True

### AC-4: LLM 客户端预初始化
- **Given**: 应用启动中
- **When**: 执行 lifespan startup
- **Then**: LLM 客户端应已创建并可连接
- **Verification**: `programmatic` - 检查 LLMRouter._clients 不为空

### AC-5: RAGAgent 和 ToolSelector 预初始化
- **Given**: 应用启动中
- **When**: 执行 lifespan startup
- **Then**: RAGAgent 和 ToolSelector 实例应已创建
- **Verification**: `programmatic` - 检查全局单例已初始化

## Open Questions
- [ ] 是否需要添加启动超时配置？
- [ ] 是否需要添加健康检查端点验证预加载是否成功？