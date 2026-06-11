# PostgreSQL元数据存储

<cite>
**本文引用的文件**
- [postgres_store.py](file://src/rag/metadata_store/postgres_store.py)
- [manager.py](file://src/rag/knowledge_base/manager.py)
- [chunker.py](file://src/rag/document_processor/chunker.py)
- [milvus_store.py](file://src/rag/vector_store/milvus_store.py)
- [rag_config.yaml](file://config/rag_config.yaml)
- [config.py](file://src/rag/config.py)
- [rbac.py](file://src/rag/permission/rbac.py)
- [embedder.py](file://src/rag/embedding/embedder.py)
- [pdf_converter.py](file://src/rag/document_processor/pdf_converter.py)
- [requirements.txt](file://requirements.txt)
- [hybrid_retriever.py](file://src/rag/retriever/hybrid_retriever.py)
- [reranker.py](file://src/rag/retriever/reranker.py)
- [main.py](file://main.py)
</cite>

## 目录
1. [简介](#简介)
2. [项目结构](#项目结构)
3. [核心组件](#核心组件)
4. [架构总览](#架构总览)
5. [详细组件分析](#详细组件分析)
6. [依赖关系分析](#依赖关系分析)
7. [性能考量](#性能考量)
8. [故障排查指南](#故障排查指南)
9. [结论](#结论)
10. [附录](#附录)

## 简介
本文件面向PostgreSQL元数据存储模块，系统性阐述其设计理念、架构实现与运维要点。该模块负责知识库与文档的元数据持久化，采用asyncpg连接池实现高并发访问；与向量存储（Milvus）协同，通过文档处理流水线实现“PDF→Markdown→切分→Embedding→入库”的闭环；同时提供权限控制与缓存策略，保障数据一致性与查询性能。

## 项目结构
围绕元数据存储的关键文件与职责如下：
- 元数据存储：PostgreSQL 元数据存储实现，负责知识库、文档、权限的CRUD与查询。
- 知识库管理：编排文档处理流水线，协调向量存储、权限与元数据同步。
- 文档处理：PDF→Markdown转换、文本切分（Parent-Child）、嵌入生成。
- 向量存储：Milvus集合管理、批量写入、检索与统计。
- 配置系统：YAML配置与环境变量覆盖，支持热更新。
- 权限控制：RBAC模型，支持知识库级ACL与用户角色权限。
- 检索与重排序：混合检索（向量+BM25）+ RRF融合 + 可选重排序。

```mermaid
graph TB
subgraph "元数据层"
PG["PostgreSQL 元数据存储<br/>知识库/文档/权限"]
end
subgraph "业务编排层"
KBM["知识库管理器<br/>文档处理流水线"]
RBAC["RBAC 权限控制"]
end
subgraph "文档处理层"
PDF["PDF 转换器"]
CK["文本切分器<br/>Parent-Child"]
EMB["Embedder"]
end
subgraph "向量存储层"
MILVUS["MilvusStore<br/>集合管理/批量写入/检索"]
end
subgraph "配置与路由"
CFG["RAG 配置"]
APP["FastAPI 应用"]
end
PDF --> CK --> EMB --> MILVUS
MILVUS --> KBM
KBM --> PG
KBM --> RBAC
CFG --> KBM
CFG --> MILVUS
CFG --> PG
APP --> KBM
```

图表来源
- [postgres_store.py:18-337](file://src/rag/metadata_store/postgres_store.py#L18-L337)
- [manager.py:76-521](file://src/rag/knowledge_base/manager.py#L76-L521)
- [milvus_store.py:23-399](file://src/rag/vector_store/milvus_store.py#L23-L399)
- [rag_config.yaml:120-149](file://config/rag_config.yaml#L120-L149)
- [config.py:16-185](file://src/rag/config.py#L16-L185)
- [rbac.py:79-342](file://src/rag/permission/rbac.py#L79-L342)
- [pdf_converter.py:32-233](file://src/rag/document_processor/pdf_converter.py#L32-L233)
- [chunker.py:51-314](file://src/rag/document_processor/chunker.py#L51-L314)
- [embedder.py:20-164](file://src/rag/embedding/embedder.py#L20-L164)
- [main.py:22-82](file://main.py#L22-L82)

章节来源
- [postgres_store.py:18-337](file://src/rag/metadata_store/postgres_store.py#L18-L337)
- [manager.py:76-521](file://src/rag/knowledge_base/manager.py#L76-L521)
- [rag_config.yaml:120-149](file://config/rag_config.yaml#L120-L149)
- [config.py:16-185](file://src/rag/config.py#L16-L185)
- [main.py:22-82](file://main.py#L22-L82)

## 核心组件
- PostgreSQL 元数据存储：提供连接池、表结构初始化、知识库/文档/权限的CRUD与查询。
- 知识库管理器：编排文档处理流水线，同步元数据与向量数据，维护内存缓存与BM25索引。
- 文档处理链：PDF转换、Parent-Child切分、嵌入生成、向量入库、BM25增量更新。
- 向量存储：Milvus集合管理、批量写入、检索与统计。
- 配置系统：YAML配置与环境变量覆盖，支持热更新。
- 权限控制：RBAC模型，支持知识库级ACL与用户角色权限。
- 检索与重排序：混合检索（向量+BM25）+ RRF融合 + 可选重排序。

章节来源
- [postgres_store.py:18-337](file://src/rag/metadata_store/postgres_store.py#L18-L337)
- [manager.py:76-521](file://src/rag/knowledge_base/manager.py#L76-L521)
- [milvus_store.py:23-399](file://src/rag/vector_store/milvus_store.py#L23-L399)
- [rag_config.yaml:120-149](file://config/rag_config.yaml#L120-L149)
- [config.py:16-185](file://src/rag/config.py#L16-L185)
- [rbac.py:79-342](file://src/rag/permission/rbac.py#L79-L342)
- [pdf_converter.py:32-233](file://src/rag/document_processor/pdf_converter.py#L32-L233)
- [chunker.py:51-314](file://src/rag/document_processor/chunker.py#L51-L314)
- [embedder.py:20-164](file://src/rag/embedding/embedder.py#L20-L164)
- [hybrid_retriever.py:31-394](file://src/rag/retriever/hybrid_retriever.py#L31-L394)
- [reranker.py:21-188](file://src/rag/retriever/reranker.py#L21-L188)

## 架构总览
PostgreSQL元数据存储作为RAG系统的核心数据中枢，承担以下职责：
- 知识库元数据：kb_id、名称、描述、状态、公开性、统计字段、创建/更新时间、JSON元数据。
- 文档元数据：doc_id、所属知识库、文件名、源路径、Markdown路径、状态、页数、切分数、文件哈希、创建/更新时间、JSON元数据。
- 权限元数据：kb_id、用户ID、角色、授权时间，复合主键确保唯一性。
- 并发与一致性：asyncpg连接池、锁保护连接池初始化、ON CONFLICT更新策略保证幂等。
- 与向量存储的同步：文档处理完成后，先写入Milvus，再同步更新PG中的文档与知识库统计字段。

```mermaid
sequenceDiagram
participant U as "用户"
participant API as "知识库管理器"
participant PDF as "PDF转换器"
participant CK as "切分器"
participant EMB as "Embedder"
participant MILVUS as "MilvusStore"
participant PG as "PostgreSQL 元数据存储"
U->>API : "添加文档"
API->>PDF : "转换PDF→Markdown"
PDF-->>API : "转换结果"
API->>CK : "Parent-Child切分"
CK-->>API : "切分结果"
API->>EMB : "生成Embedding"
EMB-->>API : "Embedding"
API->>MILVUS : "批量写入向量"
MILVUS-->>API : "写入完成"
API->>PG : "保存文档元数据"
API->>PG : "更新知识库统计"
API-->>U : "返回文档信息"
```

图表来源
- [manager.py:269-376](file://src/rag/knowledge_base/manager.py#L269-L376)
- [milvus_store.py:147-198](file://src/rag/vector_store/milvus_store.py#L147-L198)
- [postgres_store.py:193-214](file://src/rag/metadata_store/postgres_store.py#L193-L214)

章节来源
- [manager.py:269-376](file://src/rag/knowledge_base/manager.py#L269-L376)
- [milvus_store.py:147-198](file://src/rag/vector_store/milvus_store.py#L147-L198)
- [postgres_store.py:193-214](file://src/rag/metadata_store/postgres_store.py#L193-L214)

## 详细组件分析

### PostgreSQL 元数据存储（PostgresMetadataStore）
- 连接池管理
  - 初始化：通过配置读取主机、端口、用户名、密码、数据库名、最小/最大连接数、连接超时等参数，使用asyncpg创建连接池。
  - 并发控制：使用异步锁保护连接池初始化，避免重复创建；每个操作从池中获取连接并自动释放。
  - 生命周期：提供connect/disconnect方法，确保资源正确回收。
- 表结构与关系
  - knowledge_bases：主键kb_id，状态、公开性、统计字段、JSON元数据。
  - documents：主键doc_id，外键kb_id引用knowledge_bases，状态、页数、切分数、文件哈希、JSON元数据。
  - kb_permissions：复合主键(kb_id,user_id)，记录用户角色与授权时间。
- 核心操作
  - 知识库：save/get/delete/list，使用ON CONFLICT更新策略保证幂等。
  - 文档：save/get/delete/list/get_count，支持按知识库ID查询。
  - 权限：save/delete/get_user_kb_ids，支持用户可访问的知识库ID查询。
- 数据一致性与并发
  - 每次操作均在连接池内执行，避免跨连接的状态不一致。
  - ON CONFLICT策略确保重复写入不会破坏现有数据。
  - 与向量存储的顺序：先写Milvus，再写PG，保证查询侧的一致性。

```mermaid
classDiagram
class PostgresMetadataStore {
-config
-_pool
-_lock
+connect()
+disconnect()
+save_knowledge_base(kb)
+get_knowledge_base(kb_id)
+delete_knowledge_base(kb_id)
+list_knowledge_bases()
+save_document(doc)
+get_document(doc_id)
+delete_document(doc_id)
+list_documents(kb_id)
+get_document_count(kb_id)
+save_kb_permission(kb_id, user_id, role)
+delete_kb_permission(kb_id, user_id)
+get_kb_permissions(kb_id)
+get_user_kb_ids(user_id)
}
```

图表来源
- [postgres_store.py:18-337](file://src/rag/metadata_store/postgres_store.py#L18-L337)

章节来源
- [postgres_store.py:26-111](file://src/rag/metadata_store/postgres_store.py#L26-L111)
- [postgres_store.py:114-189](file://src/rag/metadata_store/postgres_store.py#L114-L189)
- [postgres_store.py:193-284](file://src/rag/metadata_store/postgres_store.py#L193-L284)
- [postgres_store.py:288-324](file://src/rag/metadata_store/postgres_store.py#L288-L324)

### 知识库管理器（KnowledgeBaseManager）
- 职责
  - 知识库CRUD：创建/删除/更新，状态机（building/active/error）。
  - 文档处理流水线：PDF→Markdown→切分→Embedding→Milvus→BM25索引→PG元数据。
  - 元数据缓存：从PG加载到内存，加速访问。
  - 权限集成：与RBAC协作，校验用户权限。
- 文档处理流程
  - 步骤1：PDF转换，失败则标记文档状态为FAILED。
  - 步骤2：Parent-Child切分，统计子块数量。
  - 步骤3：嵌入生成，批次处理。
  - 步骤4：Milvus批量写入，支持分批。
  - 步骤5：增量更新BM25索引（child chunks）。
  - 步骤6：更新PG文档与知识库统计，并持久化。
- 删除与更新
  - 删除：先删除向量数据，再删除PG元数据，最后更新缓存与统计。
  - 更新：删除旧文档，添加新文档，复用doc_id。

```mermaid
flowchart TD
Start(["开始"]) --> Convert["PDF 转换"]
Convert --> ConvOK{"转换成功?"}
ConvOK --> |否| Fail["标记文档为FAILED"]
ConvOK --> |是| Chunk["Parent-Child 切分"]
Chunk --> ChunkOK{"切分成功?"}
ChunkOK --> |否| Fail
ChunkOK --> |是| Embed["生成 Embedding"]
Embed --> Vector["写入 Milvus"]
Vector --> BM25["增量更新 BM25 索引"]
BM25 --> Meta["更新 PG 元数据与统计"]
Meta --> Done(["完成"])
Fail --> Done
```

图表来源
- [manager.py:269-376](file://src/rag/knowledge_base/manager.py#L269-L376)
- [chunker.py:87-147](file://src/rag/document_processor/chunker.py#L87-L147)
- [milvus_store.py:147-198](file://src/rag/vector_store/milvus_store.py#L147-L198)
- [postgres_store.py:193-214](file://src/rag/metadata_store/postgres_store.py#L193-L214)

章节来源
- [manager.py:109-128](file://src/rag/knowledge_base/manager.py#L109-L128)
- [manager.py:269-424](file://src/rag/knowledge_base/manager.py#L269-L424)
- [manager.py:440-484](file://src/rag/knowledge_base/manager.py#L440-L484)

### 文档处理链（PDF转换、切分、嵌入）
- PDF转换器：支持marker/pymupdf/docling，输出Markdown文本与页数，可选择保留表格/图片。
- 切分器：Parent-Child策略为主，支持语义/递归策略，估算token数，便于成本控制。
- Embedder：本地模型或OpenAI兼容接口，支持批次编码与向量归一化。

章节来源
- [pdf_converter.py:32-233](file://src/rag/document_processor/pdf_converter.py#L32-L233)
- [chunker.py:51-314](file://src/rag/document_processor/chunker.py#L51-L314)
- [embedder.py:20-164](file://src/rag/embedding/embedder.py#L20-L164)

### 向量存储（MilvusStore）
- 集合管理：按kb_id生成集合名，自动创建schema与索引（HNSW/IVF等），支持懒连接。
- 批量写入：分批插入，支持去重与幂等。
- 检索：支持单KB与跨KB检索，支持过滤表达式与输出字段定制。
- 统计：获取集合行数等统计信息。

章节来源
- [milvus_store.py:74-144](file://src/rag/vector_store/milvus_store.py#L74-L144)
- [milvus_store.py:147-198](file://src/rag/vector_store/milvus_store.py#L147-L198)
- [milvus_store.py:262-324](file://src/rag/vector_store/milvus_store.py#L262-L324)
- [milvus_store.py:355-367](file://src/rag/vector_store/milvus_store.py#L355-L367)

### 权限控制（RBAC）
- 角色与权限：预定义admin/editor/viewer/guest，支持自定义角色。
- 知识库ACL：支持公开/私有、角色白/黑名单、用户白/黑名单。
- 权限检查：支持用户级与知识库级ACL双重校验。

章节来源
- [rbac.py:79-342](file://src/rag/permission/rbac.py#L79-L342)
- [manager.py:181-186](file://src/rag/knowledge_base/manager.py#L181-L186)

### 配置系统（RAGConfig）
- YAML配置：集中管理文档处理、嵌入、向量存储、元数据存储、缓存、检索、权限、日志、服务器等配置。
- 环境变量覆盖：支持RAG_前缀的双下划线层级覆盖，便于容器化部署。
- 热更新：支持重新加载配置。

章节来源
- [config.py:16-185](file://src/rag/config.py#L16-L185)
- [rag_config.yaml:1-271](file://config/rag_config.yaml#L1-L271)

## 依赖关系分析
- 元数据存储依赖asyncpg与RAG配置。
- 知识库管理器依赖PDF转换器、切分器、Embedder、MilvusStore、RBAC、PostgreSQL元数据存储。
- 检索器依赖Embedder、MilvusStore、RBAC、知识库管理器。
- 应用层依赖路由与配置系统。

```mermaid
graph LR
PG["PostgresMetadataStore"] --> CFG["RAGConfig"]
KBM["KnowledgeBaseManager"] --> PDF["PDFConverter"]
KBM --> CK["Chunker"]
KBM --> EMB["Embedder"]
KBM --> MILVUS["MilvusStore"]
KBM --> RBAC["RBACManager"]
KBM --> PG
RET["HybridRetriever"] --> EMB
RET --> MILVUS
RET --> RBAC
RET --> KBM
APP["FastAPI"] --> KBM
```

图表来源
- [postgres_store.py:14-15](file://src/rag/metadata_store/postgres_store.py#L14-L15)
- [manager.py:27-94](file://src/rag/knowledge_base/manager.py#L27-L94)
- [hybrid_retriever.py:38-54](file://src/rag/retriever/hybrid_retriever.py#L38-L54)
- [main.py:26-66](file://main.py#L26-L66)

章节来源
- [postgres_store.py:14-15](file://src/rag/metadata_store/postgres_store.py#L14-L15)
- [manager.py:27-94](file://src/rag/knowledge_base/manager.py#L27-L94)
- [hybrid_retriever.py:38-54](file://src/rag/retriever/hybrid_retriever.py#L38-L54)
- [main.py:26-66](file://main.py#L26-L66)

## 性能考量
- 连接池与并发
  - asyncpg连接池：最小/最大连接数、连接超时、语句超时配置，适合高并发场景。
  - 每次操作从池中获取连接，避免跨连接状态不一致。
- 写入性能
  - 文档处理采用分批写入Milvus，batch_size可调，平衡吞吐与延迟。
  - PostgreSQL使用ON CONFLICT更新，减少重复写入开销。
- 查询性能
  - PostgreSQL表结构简洁，主键与外键约束明确；可按需增加索引（如kb_id、user_id等）。
  - 向量检索采用HNSW索引，ef/nprobe参数可调，兼顾召回与速度。
- 缓存与一致性
  - 内存缓存加速元数据访问，但注意与PG的同步时机（添加/删除文档后立即同步）。
  - BM25索引增量更新，重建时从Milvus拉取child chunks，确保与向量数据一致。

章节来源
- [rag_config.yaml:120-149](file://config/rag_config.yaml#L120-L149)
- [milvus_store.py:190-198](file://src/rag/vector_store/milvus_store.py#L190-L198)
- [manager.py:109-128](file://src/rag/knowledge_base/manager.py#L109-L128)
- [postgres_store.py:114-132](file://src/rag/metadata_store/postgres_store.py#L114-L132)

## 故障排查指南
- 连接池初始化失败
  - 检查数据库连接参数（主机、端口、用户名、密码、数据库名）与网络连通性。
  - 查看连接超时与语句超时配置，必要时增大。
- 文档处理失败
  - PDF转换失败：确认文件存在且为PDF，检查OCR语言配置。
  - 切分结果为空：检查文本内容与切分策略配置。
  - 向量写入失败：检查Milvus连接与集合是否存在。
- 权限问题
  - 用户无权访问：检查RBAC配置与知识库ACL设置。
- 元数据不一致
  - 确认文档处理流程顺序：先写Milvus，再写PG；删除时先删向量，再删PG。
  - 若出现异常中断，重启后通过PG加载元数据缓存，确保内存与PG一致。

章节来源
- [postgres_store.py:26-53](file://src/rag/metadata_store/postgres_store.py#L26-L53)
- [manager.py:307-361](file://src/rag/knowledge_base/manager.py#L307-L361)
- [rbac.py:256-313](file://src/rag/permission/rbac.py#L256-L313)

## 结论
PostgreSQL元数据存储模块通过asyncpg连接池、幂等写入策略与严格的处理流程，实现了知识库与文档元数据的高可靠持久化。结合Milvus向量存储与RBAC权限控制，形成完整的RAG数据闭环。建议在生产环境中合理配置连接池与索引参数，完善监控与备份策略，确保系统稳定与性能达标。

## 附录

### 数据库表结构与关系
```mermaid
erDiagram
KNOWLEDGE_BASES {
text kb_id PK
text name
text description
text status
boolean is_public
integer doc_count
integer chunk_count
bigint created_at
bigint updated_at
jsonb metadata
}
DOCUMENTS {
text doc_id PK
text kb_id FK
text filename
text source_path
text markdown_path
text status
integer page_count
integer chunk_count
text file_hash
bigint created_at
bigint updated_at
jsonb metadata
}
KB_PERMISSIONS {
text kb_id PK
text user_id PK
text role
bigint granted_at
}
KNOWLEDGE_BASES ||--o{ DOCUMENTS : "包含"
```

图表来源
- [postgres_store.py:64-97](file://src/rag/metadata_store/postgres_store.py#L64-L97)

章节来源
- [postgres_store.py:64-97](file://src/rag/metadata_store/postgres_store.py#L64-L97)

### 配置示例与环境变量
- PostgreSQL连接池配置
  - 主机、端口、用户名、密码、数据库名、最小/最大连接数、连接超时、语句超时。
- 环境变量覆盖
  - 使用RAG_METADATA_STORE__POSTGRESQL__HOST等双下划线层级覆盖。
- 其他关键配置
  - 文档处理策略、嵌入维度、向量存储索引类型、检索融合参数、权限模型等。

章节来源
- [rag_config.yaml:120-149](file://config/rag_config.yaml#L120-L149)
- [config.py:134-155](file://src/rag/config.py#L134-L155)

### 运维最佳实践
- 连接池与资源
  - 合理设置最小/最大连接数，避免连接不足或过度占用。
  - 定期检查连接池健康状态与超时配置。
- 数据一致性
  - 文档处理严格遵循“向量入库→元数据同步”顺序。
  - 删除文档时先删向量，再删PG，最后更新缓存与统计。
- 监控与告警
  - 监控PG连接池使用率、Milvus写入延迟、检索响应时间。
  - 关注权限检查失败与文档处理失败日志。
- 备份与恢复
  - 定期备份PG元数据表，制定恢复演练计划。
  - 向量数据独立备份，确保可快速恢复。

章节来源
- [postgres_store.py:26-59](file://src/rag/metadata_store/postgres_store.py#L26-L59)
- [manager.py:377-409](file://src/rag/knowledge_base/manager.py#L377-L409)
- [milvus_store.py:116-122](file://src/rag/vector_store/milvus_store.py#L116-L122)