/**
 * API 模块统一导出
 */

// 客户端
export { apiClient, createClient, get, post, put, del, patch } from './client'
export type { ApiClientConfig } from './client'

// 流式处理
export { StreamHandler, EventSourceHandler, createStream, createEventSource } from './stream'
export type { StreamConfig } from './stream'

// Agent API
export {
  chat,
  chatStream,
  createSession,
  getSession,
  endSession,
  listSessions,
  listTools,
  getToolInfo,
  listPlugins,
  reloadPlugin,
  loadPlugin,
  unloadPlugin,
  agentApi,
} from './agent'

// RAG API
export {
  retrieve,
  listKnowledgeBases,
  createKnowledgeBase,
  deleteKnowledgeBase,
  getKnowledgeBase,
  listDocuments,
  uploadDocument,
  deleteDocument,
  getDocument,
  reprocessDocument,
  ragApi,
} from './rag'

// 默认导出
export { default as api } from './client'
