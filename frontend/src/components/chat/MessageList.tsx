import React, { useEffect, useRef, useCallback } from 'react'
import { Message } from './Message'
import { Loading } from '../ui/Loading'
import type { ChatMessage, ToolResult } from '../../types/api'

export interface MessageListProps {
  messages: Array<{
    message: ChatMessage
    toolCalls?: ToolResult[]
  }>
  isLoading?: boolean
  loadingText?: string
  showTimestamp?: boolean
  autoScroll?: boolean
  className?: string
  onScrollToTop?: () => void
}

export const MessageList: React.FC<MessageListProps> = ({
  messages,
  isLoading = false,
  loadingText = '正在思考...',
  showTimestamp = true,
  autoScroll = true,
  className = '',
  onScrollToTop,
}) => {
  const containerRef = useRef<HTMLDivElement>(null)
  const bottomRef = useRef<HTMLDivElement>(null)
  const shouldAutoScrollRef = useRef(autoScroll)
  const prevMessagesLengthRef = useRef(messages.length)

  // 检测用户是否手动滚动
  const handleScroll = useCallback(() => {
    if (!containerRef.current) return
    
    const { scrollTop, scrollHeight, clientHeight } = containerRef.current
    const isNearBottom = scrollHeight - scrollTop - clientHeight < 100
    
    shouldAutoScrollRef.current = isNearBottom
  }, [])

  // 自动滚动到底部
  useEffect(() => {
    if (!autoScroll || !shouldAutoScrollRef.current) return
    
    // 只在有新消息时自动滚动
    if (messages.length > prevMessagesLengthRef.current) {
      bottomRef.current?.scrollIntoView({ behavior: 'smooth' })
    }
    
    prevMessagesLengthRef.current = messages.length
  }, [messages, autoScroll])

  // 初始滚动到底部
  useEffect(() => {
    if (autoScroll && messages.length > 0) {
      setTimeout(() => {
        bottomRef.current?.scrollIntoView({ behavior: 'smooth' })
      }, 100)
    }
  }, [])

  // 滚动到顶部时触发回调
  useEffect(() => {
    const container = containerRef.current
    if (!container || !onScrollToTop) return

    const handleScrollEvent = () => {
      if (container.scrollTop === 0) {
        onScrollToTop()
      }
    }

    container.addEventListener('scroll', handleScrollEvent)
    return () => container.removeEventListener('scroll', handleScrollEvent)
  }, [onScrollToTop])

  if (messages.length === 0 && !isLoading) {
    return (
      <div className={`flex flex-col items-center justify-center h-full ${className}`}>
        <div className="text-center text-[var(--color-text-tertiary)]">
          <div className="text-6xl mb-4">💬</div>
          <p className="text-lg">开始新的对话</p>
          <p className="text-sm mt-2">发送消息开始与 AI 助手交流</p>
        </div>
      </div>
    )
  }

  return (
    <div
      ref={containerRef}
      onScroll={handleScroll}
      className={`flex flex-col gap-4 p-4 overflow-y-auto ${className}`}
    >
      {messages.map((item, index) => (
        <Message
          key={index}
          message={item.message}
          toolCalls={item.toolCalls}
          showTimestamp={showTimestamp}
        />
      ))}

      {/* Loading State */}
      {isLoading && (
        <div className="flex gap-3">
          <div className="flex-shrink-0 w-8 h-8 rounded-full flex items-center justify-center bg-[var(--color-bg-tertiary)]">
            <div className="w-5 h-5 rounded-full bg-gradient-to-r from-[var(--color-primary)] to-[var(--color-primary-hover)] animate-pulse" />
          </div>
          <div className="flex-1 flex items-center gap-3 px-4 py-3 rounded-2xl rounded-tl-sm bg-[var(--color-bg-secondary)]">
            <Loading size="sm" variant="dots" />
            <span className="text-sm text-[var(--color-text-secondary)]">
              {loadingText}
            </span>
          </div>
        </div>
      )}

      {/* Scroll anchor */}
      <div ref={bottomRef} />
    </div>
  )
}

MessageList.displayName = 'MessageList'

// 导出滚动方法供外部使用
export type MessageListRef = {
  scrollToBottom: () => void
}
