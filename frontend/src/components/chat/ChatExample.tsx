/**
 * 对话界面使用示例
 * 
 * 这个文件展示了如何使用 chat 组件构建完整的对话界面
 */

import React, { useState, useCallback } from 'react'
import {
  MessageList,
  MessageInput,
  StreamingMessage,
  StopButton,
} from '.'
import type { ChatMessage, ToolResult } from '../../types/api'

interface MessageItem {
  message: ChatMessage
  toolCalls?: ToolResult[]
}

export const ChatExample: React.FC = () => {
  const [messages, setMessages] = useState<MessageItem[]>([])
  const [isLoading, setIsLoading] = useState(false)
  const [isStreaming, setIsStreaming] = useState(false)
  const [streamingContent, setStreamingContent] = useState('')
  const [abortController, setAbortController] = useState<AbortController | null>(null)

  // 发送消息
  const handleSend = useCallback(async (content: string, _attachments?: File[]) => {
    // 添加用户消息
    const userMessage: MessageItem = {
      message: {
        role: 'user',
        content,
        timestamp: new Date().toISOString(),
      },
    }
    setMessages((prev) => [...prev, userMessage])
    setIsLoading(true)

    try {
      // 创建 AbortController 用于取消请求
      const controller = new AbortController()
      setAbortController(controller)

      // 模拟流式响应
      setIsStreaming(true)
      setIsLoading(false)

      // 这里应该调用实际的 API
      // const response = await fetch('/api/chat', {
      //   method: 'POST',
      //   body: JSON.stringify({ message: content }),
      //   signal: controller.signal,
      // })

      // 模拟流式内容
      const mockResponse = '这是一个模拟的 AI 响应。实际使用时，请替换为真实的 API 调用。'
      let accumulatedContent = ''

      for (let i = 0; i < mockResponse.length; i++) {
        if (controller.signal.aborted) break

        await new Promise((resolve) => setTimeout(resolve, 50))
        accumulatedContent += mockResponse[i]
        setStreamingContent(accumulatedContent)
      }

      // 添加 AI 消息
      const aiMessage: MessageItem = {
        message: {
          role: 'assistant',
          content: accumulatedContent,
          timestamp: new Date().toISOString(),
        },
      }
      setMessages((prev) => [...prev, aiMessage])
    } catch (error) {
      console.error('发送消息失败:', error)
    } finally {
      setIsLoading(false)
      setIsStreaming(false)
      setStreamingContent('')
      setAbortController(null)
    }
  }, [])

  // 停止生成
  const handleStop = useCallback(() => {
    if (abortController) {
      abortController.abort()
      setIsStreaming(false)
      setStreamingContent('')
      setAbortController(null)
    }
  }, [abortController])

  return (
    <div className="flex flex-col h-screen">
      {/* Header */}
      <div className="flex items-center justify-between px-4 py-3 border-b border-[var(--color-border-primary)]">
        <h1 className="text-lg font-semibold">AI 助手</h1>
        {isStreaming && <StopButton onStop={handleStop} />}
      </div>

      {/* Message List */}
      <div className="flex-1 overflow-hidden">
        <MessageList
          messages={messages}
          isLoading={isLoading}
          loadingText="正在思考..."
          showTimestamp={true}
          autoScroll={true}
          className="h-full"
        />

        {/* Streaming Message */}
        {isStreaming && streamingContent && (
          <div className="px-4 pb-4">
            <StreamingMessage
              content={streamingContent}
              isStreaming={isStreaming}
            />
          </div>
        )}
      </div>

      {/* Input Area */}
      <div className="px-4 py-3 border-t border-[var(--color-border-primary)]">
        <MessageInput
          onSend={handleSend}
          placeholder="输入消息... (Shift+Enter 换行，Enter 发送)"
          disabled={isLoading || isStreaming}
          loading={isLoading}
          maxLength={4000}
          showCharCount={true}
          allowImages={true}
        />
      </div>
    </div>
  )
}

/**
 * 使用说明：
 * 
 * 1. Message 组件 - 显示单条消息
 *    - 自动区分用户消息和 AI 消息样式
 *    - 支持 Markdown 渲染
 *    - 代码块支持语法高亮和复制
 *    - 显示工具调用信息
 * 
 * 2. MessageList 组件 - 显示消息列表
 *    - 自动滚动到底部
 *    - 显示加载状态
 *    - 支持虚拟滚动（大量消息时）
 * 
 * 3. MessageInput 组件 - 消息输入框
 *    - 多行文本输入
 *    - 自动扩展高度
 *    - Shift+Enter 换行，Enter 发送
 *    - 支持粘贴图片
 *    - 显示字符计数
 * 
 * 4. StreamingMessage 组件 - 流式响应显示
 *    - 实时显示生成的内容
 *    - 显示打字光标动画
 *    - 支持 Markdown 渲染
 * 
 * 5. StopButton 组件 - 停止生成按钮
 *    - 点击取消当前请求
 */
