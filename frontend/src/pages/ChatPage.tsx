import React, { useState, useEffect, useRef, useCallback } from 'react'
import {
  MessageSquare,
  Plus,
  Trash2,
  Settings,
  ChevronLeft,
  ChevronRight,
  AlertCircle,
  RefreshCw,
} from 'lucide-react'
import { MessageList } from '../components/chat/MessageList'
import { MessageInput } from '../components/chat/MessageInput'
import { StreamingMessage } from '../components/chat/StreamingMessage'
import { StopButton } from '../components/chat/StopButton'
import { Button } from '../components/ui/Button'
import { Select } from '../components/ui/Select'
import { Loading } from '../components/ui/Loading'
import { useSessionStore, createMessage, Message } from '../stores/sessionStore'
import { usePreferenceStore } from '../stores/preferenceStore'
import { useToolStore } from '../stores/toolStore'
import { chatStream } from '../api/agent'
import { StreamHandler } from '../api/stream'
import type { ChatMessage } from '../types/api'

/**
 * 对话页面组件
 */
export function ChatPage() {
  // Store 状态
  const {
    currentSession,
    sessions,
    messages,
    isLoading: sessionsLoading,
    setCurrentSession,
    addMessage,
    clearMessages,
    loadSessions,
    createSession: createNewSession,
    deleteSession,
  } = useSessionStore()

  const { selectedModel, availableModels, setModel } = usePreferenceStore()
  const { enabledTools } = useToolStore()

  // 本地状态
  const [isStreaming, setIsStreaming] = useState(false)
  const [streamingContent, setStreamingContent] = useState('')
  const [streamingMessageId, setStreamingMessageId] = useState<string | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [sidebarCollapsed, setSidebarCollapsed] = useState(false)
  const [isCreatingSession, setIsCreatingSession] = useState(false)

  // Refs
  const streamHandlerRef = useRef<StreamHandler | null>(null)
  const streamingContentRef = useRef('')

  // 初始化加载会话列表
  useEffect(() => {
    loadSessions()
  }, [loadSessions])

  // 清理流式请求
  useEffect(() => {
    return () => {
      if (streamHandlerRef.current) {
        streamHandlerRef.current.cancel()
      }
    }
  }, [])

  /**
   * 发送消息
   */
  const handleSendMessage = useCallback(
    async (content: string) => {
      if (!content.trim()) return

      setError(null)

      // 如果没有当前会话，先创建一个
      let sessionId = currentSession?.id
      if (!sessionId) {
        setIsCreatingSession(true)
        try {
          const newSession = await createNewSession({
            metadata: { model: selectedModel },
          })
          if (!newSession) {
            setError('创建会话失败，请重试')
            setIsCreatingSession(false)
            return
          }
          sessionId = newSession.id
        } catch (err) {
          setError('创建会话失败，请重试')
          setIsCreatingSession(false)
          return
        }
        setIsCreatingSession(false)
      }

      // 添加用户消息
      const userMessage = createMessage('user', content)
      addMessage(userMessage)

      // 准备助手消息
      const assistantMessage = createMessage('assistant', '')
      setStreamingMessageId(assistantMessage.id)
      setStreamingContent('')
      streamingContentRef.current = ''
      setIsStreaming(true)

      try {
        // 构建历史消息
        const historyMessages: ChatMessage[] = messages.map((msg) => ({
          role: msg.role,
          content: msg.content,
        }))

        // 发送流式请求
        streamHandlerRef.current = chatStream(
          {
            sessionId: sessionId!,
            message: content,
            stream: true,
            context: {
              history: historyMessages,
              model: selectedModel,
            },
            tools: enabledTools,
          },
          // onMessage
          (data) => {
            try {
              const parsed = JSON.parse(data)
              if (parsed.content) {
                streamingContentRef.current += parsed.content
                setStreamingContent(streamingContentRef.current)
              } else if (parsed.delta) {
                streamingContentRef.current += parsed.delta
                setStreamingContent(streamingContentRef.current)
              } else if (typeof parsed === 'string') {
                streamingContentRef.current += parsed
                setStreamingContent(streamingContentRef.current)
              }
            } catch {
              // 如果不是 JSON，直接追加
              streamingContentRef.current += data
              setStreamingContent(streamingContentRef.current)
            }
          },
          // onError
          (errorMsg) => {
            setError(errorMsg)
            setIsStreaming(false)
            setStreamingMessageId(null)
            // 保留已生成的内容
            if (streamingContentRef.current) {
              assistantMessage.content = streamingContentRef.current
              addMessage(assistantMessage)
            }
          },
          // onComplete
          () => {
            setIsStreaming(false)
            setStreamingMessageId(null)
            // 添加完整的助手消息
            assistantMessage.content = streamingContentRef.current
            addMessage(assistantMessage)
          }
        )
      } catch (err: any) {
        setError(err.message || '发送消息失败，请重试')
        setIsStreaming(false)
        setStreamingMessageId(null)
      }
    },
    [
      currentSession,
      selectedModel,
      enabledTools,
      messages,
      addMessage,
      createNewSession,
    ]
  )

  /**
   * 停止生成
   */
  const handleStopGeneration = useCallback(() => {
    if (streamHandlerRef.current) {
      streamHandlerRef.current.cancel()
      setIsStreaming(false)
      // 保留已生成的内容
      if (streamingContent && streamingMessageId) {
        const assistantMessage: Message = {
          id: streamingMessageId,
          role: 'assistant',
          content: streamingContent,
          timestamp: new Date().toISOString(),
        }
        addMessage(assistantMessage)
      }
      setStreamingMessageId(null)
      setStreamingContent('')
    }
  }, [streamingContent, streamingMessageId, addMessage])

  /**
   * 创建新会话
   */
  const handleCreateSession = useCallback(async () => {
    setIsCreatingSession(true)
    setError(null)
    try {
      await createNewSession({
        metadata: { model: selectedModel },
      })
    } catch (err: any) {
      setError(err.message || '创建会话失败')
    } finally {
      setIsCreatingSession(false)
    }
  }, [createNewSession, selectedModel])

  /**
   * 删除会话
   */
  const handleDeleteSession = useCallback(
    async (sessionId: string, e: React.MouseEvent) => {
      e.stopPropagation()
      setError(null)
      try {
        await deleteSession(sessionId)
      } catch (err: any) {
        setError(err.message || '删除会话失败')
      }
    },
    [deleteSession]
  )

  /**
   * 切换会话
   */
  const handleSwitchSession = useCallback(
    (session: typeof currentSession) => {
      if (session && session.id !== currentSession?.id) {
        // 取消当前的流式请求
        if (streamHandlerRef.current) {
          streamHandlerRef.current.cancel()
          setIsStreaming(false)
          setStreamingMessageId(null)
          setStreamingContent('')
        }
        setCurrentSession(session)
        // TODO: 加载该会话的历史消息
        clearMessages()
      }
    },
    [currentSession, setCurrentSession, clearMessages]
  )

  /**
   * 重试
   */
  const handleRetry = useCallback(() => {
    setError(null)
    if (messages.length > 0) {
      const lastUserMessage = [...messages].reverse().find((m) => m.role === 'user')
      if (lastUserMessage) {
        handleSendMessage(lastUserMessage.content)
      }
    }
  }, [messages, handleSendMessage])

  // 准备消息列表数据
  const messageListData = messages.map((msg) => ({
    message: {
      role: msg.role,
      content: msg.content,
      timestamp: msg.timestamp,
      metadata: msg.metadata,
    },
  }))

  // 模型选择器选项
  const modelOptions = availableModels.map((model) => ({
    value: model.id,
    label: model.name,
  }))

  return (
    <div className="flex h-full bg-[var(--color-bg-primary)]">
      {/* 左侧会话列表 */}
      <div
        className={`flex flex-col border-r border-[var(--color-border-primary)] bg-[var(--color-bg-secondary)] transition-all duration-300 ${
          sidebarCollapsed ? 'w-0 overflow-hidden' : 'w-64'
        }`}
      >
        {/* 会话列表头部 */}
        <div className="flex items-center justify-between p-4 border-b border-[var(--color-border-primary)]">
          <h2 className="text-lg font-semibold text-[var(--color-text-primary)]">会话列表</h2>
          <Button
            onClick={handleCreateSession}
            variant="ghost"
            size="sm"
            disabled={isCreatingSession}
            aria-label="新建会话"
          >
            <Plus className="w-4 h-4" />
          </Button>
        </div>

        {/* 会话列表 */}
        <div className="flex-1 overflow-y-auto">
          {sessionsLoading ? (
            <div className="flex items-center justify-center h-32">
              <Loading size="md" />
            </div>
          ) : sessions.length === 0 ? (
            <div className="flex flex-col items-center justify-center h-32 text-[var(--color-text-tertiary)]">
              <MessageSquare className="w-8 h-8 mb-2" />
              <p className="text-sm">暂无会话</p>
            </div>
          ) : (
            <div className="p-2 space-y-1">
              {sessions.map((session) => (
                <div
                  key={session.id}
                  onClick={() => handleSwitchSession(session)}
                  className={`group flex items-center justify-between p-3 rounded-lg cursor-pointer transition-colors ${
                    currentSession?.id === session.id
                      ? 'bg-[var(--color-bg-tertiary)] text-[var(--color-text-primary)]'
                      : 'hover:bg-[var(--color-bg-hover)] text-[var(--color-text-secondary)]'
                  }`}
                >
                  <div className="flex-1 min-w-0">
                    <p className="text-sm font-medium truncate">
                      {session.metadata?.title || `会话 ${session.id.slice(0, 8)}`}
                    </p>
                    <p className="text-xs text-[var(--color-text-tertiary)] mt-1">
                      {new Date(session.updatedAt).toLocaleString('zh-CN', {
                        month: 'numeric',
                        day: 'numeric',
                        hour: '2-digit',
                        minute: '2-digit',
                      })}
                    </p>
                  </div>
                  <button
                    onClick={(e) => handleDeleteSession(session.id, e)}
                    className="opacity-0 group-hover:opacity-100 p-1 rounded hover:bg-[var(--color-bg-hover)] transition-opacity"
                    aria-label="删除会话"
                  >
                    <Trash2 className="w-4 h-4 text-[var(--color-error)]" />
                  </button>
                </div>
              ))}
            </div>
          )}
        </div>
      </div>

      {/* 折叠按钮 */}
      <button
        onClick={() => setSidebarCollapsed(!sidebarCollapsed)}
        className="absolute left-0 top-1/2 -translate-y-1/2 z-10 p-1 rounded-r-lg bg-[var(--color-bg-secondary)] border border-l-0 border-[var(--color-border-primary)] hover:bg-[var(--color-bg-hover)] transition-colors"
        style={{ left: sidebarCollapsed ? '0' : '16rem' }}
        aria-label={sidebarCollapsed ? '展开侧边栏' : '折叠侧边栏'}
      >
        {sidebarCollapsed ? (
          <ChevronRight className="w-4 h-4 text-[var(--color-text-secondary)]" />
        ) : (
          <ChevronLeft className="w-4 h-4 text-[var(--color-text-secondary)]" />
        )}
      </button>

      {/* 右侧对话区域 */}
      <div className="flex-1 flex flex-col min-w-0">
        {/* 顶部工具栏 */}
        <div className="flex items-center justify-between p-4 border-b border-[var(--color-border-primary)]">
          <div className="flex items-center gap-4">
            {/* 模型选择器 */}
            <div className="w-48">
              <Select
                value={selectedModel}
                onChange={(e) => setModel(e.target.value)}
                options={modelOptions}
                size="sm"
                placeholder="选择模型"
              />
            </div>
          </div>
          <div className="flex items-center gap-2">
            <Button variant="ghost" size="sm" aria-label="设置">
              <Settings className="w-4 h-4" />
            </Button>
          </div>
        </div>

        {/* 错误提示 */}
        {error && (
          <div className="flex items-center justify-between px-4 py-3 bg-red-50 dark:bg-red-900/20 border-b border-red-200 dark:border-red-800">
            <div className="flex items-center gap-2 text-red-600 dark:text-red-400">
              <AlertCircle className="w-4 h-4" />
              <span className="text-sm">{error}</span>
            </div>
            <Button onClick={handleRetry} variant="ghost" size="sm">
              <RefreshCw className="w-4 h-4" />
              <span className="ml-1">重试</span>
            </Button>
          </div>
        )}

        {/* 消息列表区域 */}
        <div className="flex-1 overflow-hidden">
          {messages.length === 0 && !isStreaming ? (
            <div className="flex flex-col items-center justify-center h-full text-[var(--color-text-tertiary)]">
              <MessageSquare className="w-16 h-16 mb-4" />
              <h3 className="text-xl font-semibold mb-2">开始新的对话</h3>
              <p className="text-sm">发送消息开始与 AI 助手交流</p>
            </div>
          ) : (
            <div className="h-full overflow-y-auto p-4 space-y-4">
              {/* 历史消息 */}
              {messageListData.map((item, index) => (
                <MessageList
                  key={index}
                  messages={[item]}
                  showTimestamp={true}
                  autoScroll={false}
                />
              ))}

              {/* 流式消息 */}
              {isStreaming && streamingContent && (
                <StreamingMessage
                  content={streamingContent}
                  isStreaming={true}
                />
              )}
            </div>
          )}
        </div>

        {/* 底部输入区域 */}
        <div className="flex flex-col gap-2 p-4 border-t border-[var(--color-border-primary)]">
          {/* 停止生成按钮 */}
          {isStreaming && (
            <div className="flex justify-center">
              <StopButton onStop={handleStopGeneration} />
            </div>
          )}

          {/* 消息输入框 */}
          <MessageInput
            onSend={handleSendMessage}
            disabled={isStreaming || isCreatingSession}
            loading={isCreatingSession}
            placeholder="输入消息... (Shift+Enter 换行，Enter 发送)"
          />
        </div>
      </div>
    </div>
  )
}
