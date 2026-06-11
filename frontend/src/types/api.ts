/**
 * API 类型定义
 * 定义所有 API 请求和响应的 TypeScript 类型
 */

// ==================== 通用类型 ====================

/**
 * API 统一响应格式
 */
export interface ApiResponse<T = any> {
  success: boolean
  data: T
  count?: number
  message?: string
}

/**
 * 分页请求参数
 */
export interface PaginationParams {
  page?: number
  pageSize?: number
  sortBy?: string
  sortOrder?: 'asc' | 'desc'
}

/**
 * 分页响应
 */
export interface PaginatedResponse<T> {
  items: T[]
  total: number
  page: number
  pageSize: number
}

// ==================== Chat 相关类型 ====================

/**
 * 聊天消息
 */
export interface ChatMessage {
  role: 'user' | 'assistant' | 'system'
  content: string
  timestamp?: string
  metadata?: Record<string, any>
}

/**
 * 聊天请求
 */
export interface ChatRequest {
  sessionId: string
  message: string
  stream?: boolean
  context?: Record<string, any>
  tools?: string[]
}

/**
 * 聊天响应
 */
export interface ChatResponse {
  sessionId: string
  message: ChatMessage
  usage?: {
    promptTokens: number
    completionTokens: number
    totalTokens: number
  }
}

/**
 * 流式响应事件
 */
export interface StreamEvent {
  type: 'message' | 'error' | 'done'
  data?: string
  error?: string
}

// ==================== Session 相关类型 ====================

/**
 * 会话状态
 */
export type SessionStatus = 'active' | 'ended' | 'expired'

/**
 * 会话信息
 */
export interface Session {
  id: string
  userId?: string
  status: SessionStatus
  createdAt: string
  updatedAt: string
  metadata?: Record<string, any>
  messageCount?: number
}

/**
 * 创建会话请求
 */
export interface SessionCreateRequest {
  userId?: string
  metadata?: Record<string, any>
  tools?: string[]
  systemPrompt?: string
}

/**
 * 会话列表查询参数
 */
export interface SessionListParams extends PaginationParams {
  userId?: string
  status?: SessionStatus
}

// ==================== Tool 相关类型 ====================

/**
 * 工具参数定义
 */
export interface ToolParameter {
  type: string
  description?: string
  enum?: string[]
  default?: any
}

/**
 * 工具定义
 */
export interface Tool {
  name: string
  description: string
  parameters: Record<string, ToolParameter>
  required?: string[]
  enabled?: boolean
}

/**
 * 工具执行结果
 */
export interface ToolResult {
  toolName: string
  success: boolean
  result?: any
  error?: string
}

// ==================== Plugin 相关类型 ====================

/**
 * 插件状态
 */
export type PluginStatus = 'loaded' | 'unloaded' | 'error'

/**
 * 插件信息
 */
export interface Plugin {
  name: string
  version: string
  description: string
  status: PluginStatus
  tools?: Tool[]
  config?: Record<string, any>
  error?: string
}

/**
 * 插件操作结果
 */
export interface PluginOperationResult {
  pluginName: string
  success: boolean
  message?: string
  error?: string
}

// ==================== RAG 相关类型 ====================

/**
 * 检索请求
 */
export interface RetrieveRequest {
  query: string
  knowledgeBaseIds?: string[]
  topK?: number
  threshold?: number
  filters?: Record<string, any>
  userId?: string
}

/**
 * 检索结果项
 */
export interface RetrieveResultItem {
  content: string
  score: number
  metadata: {
    documentId: string
    knowledgeBaseId: string
    chunkIndex?: number
    [key: string]: any
  }
}

/**
 * 检索结果
 */
export interface RetrieveResult {
  items: RetrieveResultItem[]
  total: number
  query: string
}

// ==================== Knowledge Base 相关类型 ====================

/**
 * 知识库状态
 */
export type KnowledgeBaseStatus = 'active' | 'processing' | 'error'

/**
 * 知识库信息
 */
export interface KnowledgeBase {
  id: string
  name: string
  description?: string
  status: KnowledgeBaseStatus
  documentCount: number
  createdAt: string
  updatedAt: string
  userId?: string
  metadata?: Record<string, any>
}

/**
 * 创建知识库请求
 */
export interface KnowledgeBaseCreateRequest {
  name: string
  description?: string
  userId?: string
  metadata?: Record<string, any>
}

/**
 * 知识库列表查询参数
 */
export interface KnowledgeBaseListParams extends PaginationParams {
  userId?: string
  status?: KnowledgeBaseStatus
}

// ==================== Document 相关类型 ====================

/**
 * 文档状态
 */
export type DocumentStatus = 'pending' | 'processing' | 'completed' | 'error'

/**
 * 文档信息
 */
export interface Document {
  id: string
  knowledgeBaseId: string
  filename: string
  fileType: string
  fileSize: number
  status: DocumentStatus
  chunkCount?: number
  createdAt: string
  updatedAt: string
  error?: string
  metadata?: Record<string, any>
}

/**
 * 文档列表查询参数
 */
export interface DocumentListParams extends PaginationParams {
  knowledgeBaseId: string
  status?: DocumentStatus
}

/**
 * 文档上传结果
 */
export interface DocumentUploadResult {
  documentId: string
  filename: string
  status: DocumentStatus
  message?: string
}

// ==================== Error 相关类型 ====================

/**
 * API 错误类型
 */
export interface ApiError {
  code: string
  message: string
  details?: Record<string, any>
  statusCode?: number
}

/**
 * API 错误响应
 */
export interface ApiErrorResponse {
  success: false
  error: ApiError
}
