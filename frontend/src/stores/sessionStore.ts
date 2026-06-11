import { create } from 'zustand'
import { Session, ChatMessage } from '../types/api'
import { createSession, listSessions, endSession } from '../api/agent'

/**
 * 扩展的消息类型，包含 id 字段
 */
export interface Message extends ChatMessage {
  id: string
}

/**
 * 会话状态管理接口
 */
interface SessionState {
  // 状态
  currentSession: Session | null
  sessions: Session[]
  messages: Message[]
  isLoading: boolean

  // 方法
  setCurrentSession: (session: Session | null) => void
  addMessage: (message: Message) => void
  updateMessage: (id: string, content: string) => void
  clearMessages: () => void
  loadSessions: () => Promise<void>
  createSession: (metadata?: Record<string, any>) => Promise<Session | null>
  deleteSession: (id: string) => Promise<void>
}

/**
 * 生成唯一 ID
 */
function generateId(): string {
  return `${Date.now()}-${Math.random().toString(36).substr(2, 9)}`
}

/**
 * 会话状态管理 Store
 */
export const useSessionStore = create<SessionState>((set) => ({
  // 初始状态
  currentSession: null,
  sessions: [],
  messages: [],
  isLoading: false,

  // 设置当前会话
  setCurrentSession: (session) => {
    set({ currentSession: session })
    // 切换会话时清空消息
    if (!session) {
      set({ messages: [] })
    }
  },

  // 添加消息
  addMessage: (message) => {
    set((state) => ({
      messages: [...state.messages, message],
    }))
  },

  // 更新消息内容
  updateMessage: (id, content) => {
    set((state) => ({
      messages: state.messages.map((msg) =>
        msg.id === id ? { ...msg, content } : msg
      ),
    }))
  },

  // 清空消息
  clearMessages: () => {
    set({ messages: [] })
  },

  // 加载会话列表
  loadSessions: async () => {
    set({ isLoading: true })
    try {
      const response = await listSessions()
      if (response.success) {
        set({ sessions: response.data })
      }
    } catch (error) {
      console.error('Failed to load sessions:', error)
    } finally {
      set({ isLoading: false })
    }
  },

  // 创建新会话
  createSession: async (metadata) => {
    set({ isLoading: true })
    try {
      const response = await createSession({ metadata })
      if (response.success) {
        const newSession = response.data
        set((state) => ({
          sessions: [newSession, ...state.sessions],
          currentSession: newSession,
          messages: [],
        }))
        return newSession
      }
      return null
    } catch (error) {
      console.error('Failed to create session:', error)
      return null
    } finally {
      set({ isLoading: false })
    }
  },

  // 删除会话
  deleteSession: async (id) => {
    set({ isLoading: true })
    try {
      const response = await endSession(id)
      if (response.success) {
        set((state) => {
          const newSessions = state.sessions.filter((s) => s.id !== id)
          const newCurrentSession =
            state.currentSession?.id === id ? null : state.currentSession
          return {
            sessions: newSessions,
            currentSession: newCurrentSession,
            messages: newCurrentSession === null ? [] : state.messages,
          }
        })
      }
    } catch (error) {
      console.error('Failed to delete session:', error)
    } finally {
      set({ isLoading: false })
    }
  },
}))

/**
 * 辅助函数：创建新消息
 */
export function createMessage(
  role: 'user' | 'assistant' | 'system',
  content: string,
  metadata?: Record<string, any>
): Message {
  return {
    id: generateId(),
    role,
    content,
    timestamp: new Date().toISOString(),
    metadata,
  }
}
