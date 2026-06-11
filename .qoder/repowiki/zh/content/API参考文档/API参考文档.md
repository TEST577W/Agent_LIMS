# API参考文档

<cite>
**本文档引用的文件**
- [main.py](file://main.py)
- [rag_router.py](file://route/rag_router.py)
- [rag_service.py](file://src/rag/api/rag_service.py)
- [rbac.py](file://src/rag/permission/rbac.py)
- [manager.py](file://src/rag/knowledge_base/manager.py)
- [hybrid_retriever.py](file://src/rag/retriever/hybrid_retriever.py)
- [rag_config.yaml](file://config/rag_config.yaml)
</cite>

## 目录
1. [简介](#简介)
2. [项目结构](#项目结构)
3. [核心组件](#核心组件)
4. [架构总览](#架构总览)
5. [详细接口说明](#详细接口说明)
6. [依赖关系分析](#依赖关系分析)
7. [性能考虑](#性能考虑)
8. [故障排除指南](#故障排除指南)
9. [结论](#结论)
10. [附录](#附录)

## 简介
本文件为RAG知识库系统的完整API参考文档，覆盖检索接口、知识库管理接口、文档管理接口与权限管理接口。文档详细说明了各接口的HTTP方法、URL模式、请求参数、响应格式，并提供成功与错误示例。同时，文档阐述了基于RBAC的认证与授权机制、错误码定义与处理策略、API版本管理与向后兼容性说明，以及性能优化建议与最佳实践。

## 项目结构
RAG服务采用FastAPI框架，路由集中在route包下的rag_router.py，业务逻辑封装在src/rag/api/rag_service.py中，权限控制由RBAC模块提供，知识库与文档管理由KnowledgeBaseManager协调，检索由HybridRetriever实现，配置通过config/rag_config.yaml集中管理。

```mermaid
graph TB
Client["客户端/Agent"] --> FastAPI["FastAPI 应用<br/>main.py"]
FastAPI --> Router["RAG 路由<br/>route/rag_router.py"]
Router --> Service["RAG 服务层<br/>src/rag/api/rag_service.py"]
Service --> KBMgr["知识库管理器<br/>src/rag/knowledge_base/manager.py"]
Service --> RBAC["RBAC 权限控制<br/>src/rag/permission/rbac.py"]
Service --> Retriever["混合检索器<br/>src/rag/retriever/hybrid_retriever.py"]
KBMgr --> VectorStore["向量存储(Milvus)<br/>src/rag/vector_store/milvus_store.py"]
KBMgr --> MetaStore["元数据存储(PostgreSQL)<br/>src/rag/metadata_store/postgres_store.py"]
Config["配置<br/>config/rag_config.yaml"] --> Service
Config --> KBMgr
Config --> Retriever
```

**图表来源**
- [main.py:42-66](file://main.py#L42-L66)
- [rag_router.py:18-319](file://route/rag_router.py#L18-L319)
- [rag_service.py:26-421](file://src/rag/api/rag_service.py#L26-L421)
- [manager.py:76-521](file://src/rag/knowledge_base/manager.py#L76-L521)
- [rbac.py:79-342](file://src/rag/permission/rbac.py#L79-L342)
- [hybrid_retriever.py:31-394](file://src/rag/retriever/hybrid_retriever.py#L31-L394)

**章节来源**
- [main.py:12-82](file://main.py#L12-L82)
- [rag_router.py:1-319](file://route/rag_router.py#L1-L319)

## 核心组件
- RAGService：统一的服务入口，负责检索、知识库与文档管理、权限控制与缓存。
- KnowledgeBaseManager：知识库与文档的全生命周期管理，编排PDF转换、切分、嵌入、入库与BM25索引。
- RBACManager：基于角色的权限控制，支持用户、角色与知识库ACL的管理。
- HybridRetriever：混合检索器，整合向量检索、BM25检索、RRF融合、父-子上下文扩展与重排序。
- 配置系统：集中管理文档处理、Embedding、向量存储、元数据存储、缓存、检索策略与权限控制等。

**章节来源**
- [rag_service.py:26-421](file://src/rag/api/rag_service.py#L26-L421)
- [manager.py:76-521](file://src/rag/knowledge_base/manager.py#L76-L521)
- [rbac.py:79-342](file://src/rag/permission/rbac.py#L79-L342)
- [hybrid_retriever.py:31-394](file://src/rag/retriever/hybrid_retriever.py#L31-L394)
- [rag_config.yaml:1-271](file://config/rag_config.yaml#L1-L271)

## 架构总览
RAG服务通过FastAPI路由接收HTTP请求，调用RAGService进行业务处理；RAGService再委派给KnowledgeBaseManager执行知识库与文档操作，或调用HybridRetriever执行检索；权限控制由RBACManager贯穿始终；配置通过rag_config.yaml集中管理。

```mermaid
sequenceDiagram
participant C as "客户端"
participant F as "FastAPI"
participant R as "RAG 路由"
participant S as "RAG 服务"
participant K as "知识库管理器"
participant V as "向量存储"
participant M as "元数据存储"
participant P as "RBAC"
C->>F : HTTP 请求
F->>R : 路由转发
R->>S : 调用服务方法
alt 检索
S->>P : 权限检查
S->>K : 检索范围过滤
S->>K : 调用检索器
K->>V : 向量搜索
K->>M : 读取元数据
S-->>R : 检索结果
else 知识库/文档管理
S->>P : 权限检查
S->>K : 执行CRUD
K->>V : 写入/删除向量
K->>M : 持久化元数据
S-->>R : 操作结果
end
R-->>C : JSON 响应
```

**图表来源**
- [rag_router.py:77-319](file://route/rag_router.py#L77-L319)
- [rag_service.py:78-329](file://src/rag/api/rag_service.py#L78-L329)
- [manager.py:131-436](file://src/rag/knowledge_base/manager.py#L131-L436)
- [rbac.py:256-341](file://src/rag/permission/rbac.py#L256-L341)
- [hybrid_retriever.py:56-124](file://src/rag/retriever/hybrid_retriever.py#L56-L124)

## 详细接口说明

### 基础信息
- 服务名称：RAG 知识库服务
- 版本：1.0.0
- 健康检查：GET /rag/health
- CORS：允许的来源、方法与头部可在配置中调整

**章节来源**
- [main.py:42-76](file://main.py#L42-L76)
- [rag_router.py:315-319](file://route/rag_router.py#L315-L319)
- [rag_config.yaml:250-271](file://config/rag_config.yaml#L250-L271)

### 检索接口
- 路径：POST /rag/retrieve
- 功能：检索知识库，返回与查询最相关的文档片段
- 请求体参数：
  - query: 查询文本（必填）
  - user_id: 用户ID（可选）
  - kb_ids: 知识库ID列表（可选）
  - top_k: 返回结果数量（1-50，默认5）
  - enable_rerank: 是否启用重排序（布尔，默认true）
  - expand_parent: 是否扩展Parent-Child上下文（布尔，默认true）
- 成功响应：
  - success: true
  - data: 检索结果数组，每项包含content、score、source、doc_id、kb_id、chunk_type、page_num等
  - count: 结果数量
- 错误响应：
  - 403：权限不足
  - 500：内部错误

请求示例（JSON）
{
  "query": "试验委托书需要哪些信息？",
  "user_id": "user_001",
  "kb_ids": ["kb_001"],
  "top_k": 5,
  "enable_rerank": true,
  "expand_parent": true
}

成功响应示例（JSON）
{
  "success": true,
  "data": [
    {
      "content": "试验委托书应包含委托方信息、受托方信息、试验项目名称、试验依据、试验条件等。",
      "score": 0.92,
      "source": "test_request.pdf",
      "doc_id": "doc_001",
      "kb_id": "kb_001",
      "chunk_type": "parent_expanded",
      "page_num": 3
    }
  ],
  "count": 1
}

错误响应示例（JSON）
{
  "success": false,
  "error": {
    "code": "403",
    "message": "用户无权访问指定知识库"
  }
}

**章节来源**
- [rag_router.py:23-31](file://route/rag_router.py#L23-L31)
- [rag_router.py:77-98](file://route/rag_router.py#L77-L98)
- [rag_service.py:78-141](file://src/rag/api/rag_service.py#L78-L141)

### 知识库管理接口
- 创建知识库
  - 方法：POST /rag/knowledge-bases
  - 请求体参数：name、description、is_public、allowed_roles、owner_user_id
  - 成功响应：kb_id、name、description、status、is_public
  - 错误响应：500

- 列出知识库
  - 方法：GET /rag/knowledge-bases?user_id=...
  - 查询参数：user_id（可选）
  - 成功响应：data为知识库数组，每项含kb_id、name、description、status、doc_count、chunk_count、is_public、created_at等，count为数量

- 更新知识库
  - 方法：PUT /rag/knowledge-bases/{kb_id}
  - 路径参数：kb_id
  - 请求体参数：name、description、is_public（可选）
  - 成功响应：kb_id、name、description、status

- 删除知识库
  - 方法：DELETE /rag/knowledge-bases/{kb_id}?user_id=...
  - 路径参数：kb_id
  - 查询参数：user_id（可选）
  - 成功响应：deleted为true/false
  - 错误响应：403、404、500

请求示例（创建知识库）
{
  "name": "质量体系文档",
  "description": "公司质量管理体系相关文档",
  "is_public": false,
  "allowed_roles": ["admin", "editor"],
  "owner_user_id": "user_001"
}

成功响应示例（创建知识库）
{
  "success": true,
  "data": {
    "kb_id": "kb_001",
    "name": "质量体系文档",
    "description": "公司质量管理体系相关文档",
    "status": "active",
    "is_public": false
  }
}

**章节来源**
- [rag_router.py:103-161](file://route/rag_router.py#L103-L161)
- [rag_service.py:178-242](file://src/rag/api/rag_service.py#L178-L242)
- [manager.py:131-251](file://src/rag/knowledge_base/manager.py#L131-L251)

### 文档管理接口
- 上传文档（PDF）
  - 方法：POST /rag/knowledge-bases/{kb_id}/documents
  - 路径参数：kb_id
  - 查询参数：user_id（可选）
  - 表单字段：file（PDF文件，最大50MB，仅支持PDF）
  - 成功响应：doc_id、kb_id、filename、status、page_count、chunk_count
  - 错误响应：400、403、500

- 列出文档
  - 方法：GET /rag/knowledge-bases/{kb_id}/documents
  - 路径参数：kb_id
  - 查询参数：user_id（可选）
  - 成功响应：data为文档数组，每项含doc_id、kb_id、filename、status、page_count、chunk_count、created_at等，count为数量
  - 错误响应：403、500

- 删除文档
  - 方法：DELETE /rag/knowledge-bases/{kb_id}/documents/{doc_id}
  - 路径参数：kb_id、doc_id
  - 查询参数：user_id（可选）
  - 成功响应：deleted为true/false
  - 错误响应：403、404、500

- 更新文档（替换为新版本）
  - 方法：PUT /rag/knowledge-bases/{kb_id}/documents/{doc_id}
  - 路径参数：kb_id、doc_id
  - 请求体参数：new_file_path（新文件路径）
  - 成功响应：doc_id、kb_id、filename、status
  - 错误响应：403、500

请求示例（上传文档）
{
  "file": "test.pdf",
  "user_id": "user_001"
}

成功响应示例（上传文档）
{
  "success": true,
  "data": {
    "doc_id": "doc_001",
    "kb_id": "kb_001",
    "filename": "test.pdf",
    "status": "completed",
    "page_count": 10,
    "chunk_count": 45
  }
}

**章节来源**
- [rag_router.py:172-268](file://route/rag_router.py#L172-L268)
- [rag_service.py:246-299](file://src/rag/api/rag_service.py#L246-L299)
- [manager.py:269-436](file://src/rag/knowledge_base/manager.py#L269-L436)

### 权限管理接口
- 注册用户
  - 方法：POST /rag/users
  - 请求体参数：user_id、username、roles
  - 成功响应：user_id、username、roles
  - 错误响应：400

- 更新用户角色
  - 方法：PUT /rag/users/{user_id}/roles
  - 路径参数：user_id
  - 请求体参数：roles
  - 成功响应：user_id、username、roles
  - 错误响应：404

- 设置知识库权限
  - 方法：PUT /rag/knowledge-bases/{kb_id}/permissions
  - 路径参数：kb_id
  - 请求体参数：is_public、allowed_roles、denied_roles、allowed_users、denied_users
  - 成功响应：kb_id、is_public、allowed_roles、denied_roles
  - 错误响应：500

请求示例（注册用户）
{
  "user_id": "user_002",
  "username": "张三",
  "roles": ["viewer"]
}

成功响应示例（注册用户）
{
  "success": true,
  "data": {
    "user_id": "user_002",
    "username": "张三",
    "roles": ["viewer"]
  }
}

**章节来源**
- [rag_router.py:273-310](file://route/rag_router.py#L273-L310)
- [rag_service.py:303-329](file://src/rag/api/rag_service.py#L303-L329)
- [rbac.py:187-220](file://src/rag/permission/rbac.py#L187-L220)

### 认证与授权机制（RBAC）
- 角色与权限
  - 预定义角色：admin、editor、viewer、guest
  - 权限枚举：kb:create、kb:read、kb:update、kb:delete、kb:read:public、doc:create、doc:read、doc:update、doc:delete、user:manage
- 用户与知识库ACL
  - 用户注册与角色更新
  - 知识库ACL：is_public、allowed_roles、denied_roles、allowed_users、denied_users
- 权限检查流程
  - 未注册用户默认guest，仅可访问公开知识库
  - 用户角色集合满足权限即通过
  - 知识库ACL黑名单优先，白名单存在时必须在白名单内
  - 检索时根据user_id过滤可访问的kb_ids

```mermaid
flowchart TD
Start(["开始"]) --> CheckEnabled["权限控制是否启用？"]
CheckEnabled --> |否| AllowAll["放行"]
CheckEnabled --> |是| GetUser["获取用户"]
GetUser --> HasUser{"用户是否存在？"}
HasUser --> |否| GuestRole["获取 guest 角色"]
GuestRole --> PublicKB{"知识库是否公开？"}
PublicKB --> |是| AllowPublic["允许访问公开知识库"]
PublicKB --> |否| Deny["拒绝访问"]
HasUser --> |是| CheckRoles["遍历用户角色，检查权限"]
CheckRoles --> HasPerm{"任一角色拥有权限？"}
HasPerm --> |否| Deny
HasPerm --> |是| CheckACL["检查知识库ACL"]
CheckACL --> DenyUser{"用户在黑名单？"}
DenyUser --> |是| Deny
DenyUser --> |否| CheckRoleDeny["角色是否在黑名单？"]
CheckRoleDeny --> |是| Deny
CheckRoleDeny --> |否| CheckWhitelist{"白名单存在？"}
CheckWhitelist --> |否| AllowAll
CheckWhitelist --> |是| InWhitelist{"用户/角色在白名单？"}
InWhitelist --> |是| AllowAll
InWhitelist --> |否| Deny
```

**图表来源**
- [rbac.py:256-341](file://src/rag/permission/rbac.py#L256-L341)

**章节来源**
- [rbac.py:27-42](file://src/rag/permission/rbac.py#L27-L42)
- [rbac.py:187-220](file://src/rag/permission/rbac.py#L187-L220)
- [rbac.py:222-341](file://src/rag/permission/rbac.py#L222-L341)
- [rag_config.yaml:218-238](file://config/rag_config.yaml#L218-L238)

### 错误码与错误处理策略
- 400：请求参数无效或文件校验失败（如文件类型、大小）
- 403：权限不足（用户无权访问目标资源）
- 404：资源不存在（知识库、文档、用户）
- 500：内部错误（服务异常、数据库/向量存储异常、检索器异常）

错误处理策略
- 统一包装为HTTPException并返回标准JSON结构
- 服务层捕获异常并转换为HTTP状态码
- 路由层捕获PermissionError与通用异常，映射到相应HTTP状态码

**章节来源**
- [rag_router.py:193-200](file://route/rag_router.py#L193-L200)
- [rag_router.py:95-98](file://route/rag_router.py#L95-L98)
- [rag_router.py:143-146](file://route/rag_router.py#L143-L146)
- [rag_router.py:156-161](file://route/rag_router.py#L156-L161)
- [rag_router.py:220-223](file://route/rag_router.py#L220-L223)
- [rag_router.py:237-240](file://route/rag_router.py#L237-L240)
- [rag_router.py:250-255](file://route/rag_router.py#L250-L255)
- [rag_router.py:265-268](file://route/rag_router.py#L265-L268)
- [manager.py:197-201](file://src/rag/knowledge_base/manager.py#L197-L201)
- [manager.py:287-288](file://src/rag/knowledge_base/manager.py#L287-L288)
- [manager.py:432-433](file://src/rag/knowledge_base/manager.py#L432-L433)

### API版本管理与向后兼容性
- 版本号：1.0.0
- 版本发布策略：遵循语义化版本控制，重大变更时升级主版本号
- 向后兼容性：新增字段以可选形式提供，不破坏现有客户端行为；删除字段时提供迁移指引并在下一主版本移除

**章节来源**
- [main.py:45](file://main.py#L45)
- [main.py:74](file://main.py#L74)

## 依赖关系分析
RAG服务的依赖关系如下：

```mermaid
classDiagram
class RAGService {
+retrieve()
+create_knowledge_base()
+update_knowledge_base()
+delete_knowledge_base()
+add_document()
+update_document()
+delete_document()
+list_knowledge_bases()
+list_documents()
+register_user()
+update_user_roles()
+set_kb_permission()
}
class KnowledgeBaseManager {
+create_knowledge_base()
+update_knowledge_base()
+delete_knowledge_base()
+add_document()
+update_document()
+delete_document()
+list_knowledge_bases()
+list_documents()
+rbac
+vector_store
+embedder
+chunker
+converter
}
class RBACManager {
+check_permission()
+get_accessible_kb_ids()
+filter_kb_ids_by_permission()
+register_user()
+update_user_roles()
+set_kb_acl()
}
class HybridRetriever {
+retrieve()
+_vector_search()
+_bm25_search()
+_rrf_fusion()
+_expand_parent_context()
+_rewrite_query()
}
RAGService --> KnowledgeBaseManager : "依赖"
RAGService --> RBACManager : "依赖"
RAGService --> HybridRetriever : "依赖"
KnowledgeBaseManager --> RBACManager : "使用"
```

**图表来源**
- [rag_service.py:26-421](file://src/rag/api/rag_service.py#L26-L421)
- [manager.py:76-521](file://src/rag/knowledge_base/manager.py#L76-L521)
- [rbac.py:79-342](file://src/rag/permission/rbac.py#L79-L342)
- [hybrid_retriever.py:31-394](file://src/rag/retriever/hybrid_retriever.py#L31-L394)

**章节来源**
- [rag_service.py:26-421](file://src/rag/api/rag_service.py#L26-L421)
- [manager.py:76-521](file://src/rag/knowledge_base/manager.py#L76-L521)
- [rbac.py:79-342](file://src/rag/permission/rbac.py#L79-L342)
- [hybrid_retriever.py:31-394](file://src/rag/retriever/hybrid_retriever.py#L31-L394)

## 性能考虑
- 缓存策略：RAGService内置缓存，支持Redis或内存缓存，缓存键包含查询、用户、知识库、top_k、重排序与上下文扩展参数，提升高频查询性能。
- 检索优化：混合检索（向量+BM25）+ RRF融合 + 父-子上下文扩展 + 可选重排序，平衡召回与精度。
- 向量存储：Milvus/HNSW索引，合理设置ef/nprobe参数；批量嵌入与插入提升吞吐。
- 文档处理：PDF转Markdown、Parent-Child切分、嵌入生成与入库流水线异步化，减少前端等待。
- 并发与连接池：元数据存储PostgreSQL与向量存储Milvus均配置连接池，提高并发能力。
- CORS与中间件：生产环境限制allowed_origins，避免跨域风险。

**章节来源**
- [rag_service.py:51-74](file://src/rag/api/rag_service.py#L51-L74)
- [rag_service.py:333-382](file://src/rag/api/rag_service.py#L333-L382)
- [hybrid_retriever.py:56-124](file://src/rag/retriever/hybrid_retriever.py#L56-L124)
- [rag_config.yaml:61-119](file://config/rag_config.yaml#L61-L119)
- [rag_config.yaml:150-169](file://config/rag_config.yaml#L150-L169)
- [main.py:56-62](file://main.py#L56-L62)

## 故障排除指南
- 400错误（文件上传）
  - 检查文件扩展名与Content-Type是否为PDF
  - 检查文件大小是否超过50MB
- 403错误（权限）
  - 确认用户角色与知识库ACL设置
  - 未注册用户默认guest，仅可访问公开知识库
- 404错误（资源不存在）
  - 确认知识库ID、文档ID、用户ID有效
- 500错误（内部异常）
  - 查看服务日志定位异常点
  - 检查向量存储、元数据存储连通性
- 缓存问题
  - 清空缓存后重试，确认缓存键生成与TTL配置

**章节来源**
- [rag_router.py:193-200](file://route/rag_router.py#L193-L200)
- [rbac.py:256-341](file://src/rag/permission/rbac.py#L256-L341)
- [rag_service.py:371-382](file://src/rag/api/rag_service.py#L371-L382)

## 结论
本API参考文档系统性地梳理了RAG知识库服务的接口规范、权限控制、错误处理与性能优化策略。通过RBAC实现细粒度的访问控制，结合混合检索与缓存机制，能够满足企业级RAG场景对准确性与性能的需求。建议在生产环境中严格配置CORS、权限与缓存策略，并持续监控日志与指标以保障稳定性。

## 附录
- 健康检查：GET /rag/health
- 根路径：GET /（返回服务信息与文档地址）
- 配置项概览：文档处理、Embedding、向量存储、元数据存储、缓存、检索策略、权限控制、日志与服务器配置

**章节来源**
- [rag_router.py:315-319](file://route/rag_router.py#L315-L319)
- [main.py:69-76](file://main.py#L69-L76)
- [rag_config.yaml:8-271](file://config/rag_config.yaml#L8-L271)