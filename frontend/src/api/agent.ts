import { post, get, del } from './client'
import { StreamHandler, createStream } from './stream'
import {
  ApiResponse,
  ChatRequest,
  ChatResponse,
  Session,
  SessionCreateRequest,
  SessionListParams,
  Tool,
  Plugin,
  PluginOperationResult,
} from '../types/api'

/**
 * Agent API 模块
 */

// ==================== Chat API ====================

/**
 * 发送聊天消息（非流式）
 */
export async function chat(request: ChatRequest): Promise<ApiResponse<ChatResponse>> {
  return post<ChatResponse>('/api/agent/chat', { ...request, stream: false })
}

/**
 * 发送聊天消息（流式）
 * @param request 聊天请求
 * @param onMessage 消息回调
 * @param onError 错误回调
 * @param onComplete 完成回调
 * @returns 流式处理器
 */
export function chatStream(
  request: ChatRequest,
  onMessage?: (data: string) => void,
  onError?: (error: string) => void,
  onComplete?: () => void
): StreamHandler {
  return createStream({
    url: '/api/agent/chat',
    method: 'POST',
    body: { ...request, stream: true },
    onMessage,
    onError,
    onComplete,
  })
}

// ==================== Session API ====================

/**
 * 创建会话
 */
export async function createSession(request: SessionCreateRequest): Promise<ApiResponse<Session>> {
  return post<Session>('/api/agent/sessions', request)
}

/**
 * 获取会话信息
 */
export async function getSession(sessionId: string): Promise<ApiResponse<Session>> {
  return get<Session>(`/api/agent/sessions/${sessionId}`)
}

/**
 * 结束会话
 */
export async function endSession(sessionId: string): Promise<ApiResponse<void>> {
  return del<void>(`/api/agent/sessions/${sessionId}`)
}

/**
 * 列出会话
 */
export async function listSessions(params?: SessionListParams): Promise<ApiResponse<Session[]>> {
  return get<Session[]>('/api/agent/sessions', params)
}

// ==================== Tool API ====================

/**
 * 列出所有工具
 */
export async function listTools(): Promise<ApiResponse<Tool[]>> {
  return get<Tool[]>('/api/agent/tools')
}

/**
 * 获取工具详情
 */
export async function getToolInfo(toolName: string): Promise<ApiResponse<Tool>> {
  return get<Tool>(`/api/agent/tools/${toolName}`)
}

// ==================== Plugin API ====================

/**
 * 列出所有插件
 */
export async function listPlugins(): Promise<ApiResponse<Plugin[]>> {
  return get<Plugin[]>('/api/agent/plugins')
}

/**
 * 重载插件
 */
export async function reloadPlugin(pluginName: string): Promise<ApiResponse<PluginOperationResult>> {
  return post<PluginOperationResult>(`/api/agent/plugins/${pluginName}/reload`)
}

/**
 * 加载插件
 */
export async function loadPlugin(pluginName: string): Promise<ApiResponse<PluginOperationResult>> {
  return post<PluginOperationResult>(`/api/agent/plugins/${pluginName}/load`)
}

/**
 * 卸载插件
 */
export async function unloadPlugin(pluginName: string): Promise<ApiResponse<PluginOperationResult>> {
  return post<PluginOperationResult>(`/api/agent/plugins/${pluginName}/unload`)
}

/**
 * Agent API 对象（便于统一调用）
 */
export const agentApi = {
  // Chat
  chat,
  chatStream,

  // Session
  createSession,
  getSession,
  endSession,
  listSessions,

  // Tool
  listTools,
  getToolInfo,

  // Plugin
  listPlugins,
  reloadPlugin,
  loadPlugin,
  unloadPlugin,
}

export default agentApi
