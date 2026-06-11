import React, { useState, useCallback } from 'react'
import ReactMarkdown from 'react-markdown'
import { Prism as SyntaxHighlighter } from 'react-syntax-highlighter'
import { oneDark } from 'react-syntax-highlighter/dist/esm/styles/prism'
import { Copy, Check, User, Bot, Wrench } from 'lucide-react'
import type { ChatMessage, ToolResult } from '../../types/api'
import type { ReasoningProcess as ReasoningProcessType } from '../../types/reasoning'
import { ReasoningProcess } from '../reasoning'

export interface MessageProps {
  message: ChatMessage
  toolCalls?: ToolResult[]
  reasoningProcess?: ReasoningProcessType
  showTimestamp?: boolean
  className?: string
}

const CodeBlock: React.FC<{
  language: string
  code: string
}> = ({ language, code }) => {
  const [copied, setCopied] = useState(false)

  const handleCopy = useCallback(async () => {
    try {
      await navigator.clipboard.writeText(code)
      setCopied(true)
      setTimeout(() => setCopied(false), 2000)
    } catch (err) {
      console.error('Failed to copy code:', err)
    }
  }, [code])

  return (
    <div className="relative group my-3 rounded-lg overflow-hidden bg-[#282c34]">
      <div className="flex items-center justify-between px-4 py-2 bg-[#21252b] text-xs text-gray-400">
        <span>{language || 'text'}</span>
        <button
          onClick={handleCopy}
          className="flex items-center gap-1 px-2 py-1 rounded hover:bg-gray-700 transition-colors"
          aria-label="复制代码"
        >
          {copied ? (
            <>
              <Check className="w-3 h-3" />
              <span>已复制</span>
            </>
          ) : (
            <>
              <Copy className="w-3 h-3" />
              <span>复制</span>
            </>
          )}
        </button>
      </div>
      <SyntaxHighlighter
        language={language || 'text'}
        style={oneDark}
        customStyle={{
          margin: 0,
          padding: '1rem',
          background: '#282c34',
          fontSize: '0.875rem',
        }}
        showLineNumbers={code.split('\n').length > 5}
      >
        {code}
      </SyntaxHighlighter>
    </div>
  )
}

const ToolCallDisplay: React.FC<{
  toolCall: ToolResult
}> = ({ toolCall }) => {
  return (
    <div className="my-2 p-3 rounded-lg bg-[var(--color-bg-tertiary)] border border-[var(--color-border-primary)]">
      <div className="flex items-center gap-2 mb-2">
        <Wrench className="w-4 h-4 text-[var(--color-primary)]" />
        <span className="font-medium text-sm">{toolCall.toolName}</span>
        <span
          className={`px-2 py-0.5 rounded text-xs ${
            toolCall.success
              ? 'bg-green-100 text-green-700 dark:bg-green-900 dark:text-green-300'
              : 'bg-red-100 text-red-700 dark:bg-red-900 dark:text-red-300'
          }`}
        >
          {toolCall.success ? '成功' : '失败'}
        </span>
      </div>
      {toolCall.result && (
        <pre className="text-xs text-[var(--color-text-secondary)] overflow-x-auto whitespace-pre-wrap">
          {typeof toolCall.result === 'string'
            ? toolCall.result
            : JSON.stringify(toolCall.result, null, 2)}
        </pre>
      )}
      {toolCall.error && (
        <p className="text-xs text-[var(--color-error)] mt-1">{toolCall.error}</p>
      )}
    </div>
  )
}

const formatTimestamp = (timestamp?: string): string => {
  if (!timestamp) return ''
  const date = new Date(timestamp)
  return date.toLocaleTimeString('zh-CN', {
    hour: '2-digit',
    minute: '2-digit',
  })
}

export const Message: React.FC<MessageProps> = ({
  message,
  toolCalls,
  reasoningProcess,
  showTimestamp = true,
  className = '',
}) => {
  const [copied, setCopied] = useState(false)
  const isUser = message.role === 'user'
  const isAssistant = message.role === 'assistant'

  const handleCopyMessage = useCallback(async () => {
    try {
      await navigator.clipboard.writeText(message.content)
      setCopied(true)
      setTimeout(() => setCopied(false), 2000)
    } catch (err) {
      console.error('Failed to copy message:', err)
    }
  }, [message.content])

  return (
    <div
      className={`flex gap-3 ${isUser ? 'flex-row-reverse' : 'flex-row'} ${className}`}
    >
      {/* Avatar */}
      <div
        className={`flex-shrink-0 w-8 h-8 rounded-full flex items-center justify-center ${
          isUser
            ? 'bg-[var(--color-primary)]'
            : 'bg-[var(--color-bg-tertiary)]'
        }`}
      >
        {isUser ? (
          <User className="w-5 h-5 text-white" />
        ) : (
          <Bot className="w-5 h-5 text-[var(--color-text-primary)]" />
        )}
      </div>

      {/* Message Content */}
      <div
        className={`flex-1 max-w-[80%] ${isUser ? 'items-end' : 'items-start'}`}
      >
        <div
          className={`relative group rounded-2xl px-4 py-3 ${
            isUser
              ? 'bg-[var(--color-primary)] text-white rounded-tr-sm'
              : 'bg-[var(--color-bg-secondary)] text-[var(--color-text-primary)] rounded-tl-sm'
          }`}
        >
          {/* Markdown Content */}
          <div className={`prose prose-sm max-w-none ${isUser ? 'prose-invert' : ''}`}>
            <ReactMarkdown
              components={{
                code({ className: codeClassName, children, ...props }) {
                  const match = /language-(\w+)/.exec(codeClassName || '')
                  const codeString = String(children).replace(/\n$/, '')
                  const isBlockCode = !!match
                  
                  if (isBlockCode) {
                    return (
                      <CodeBlock language={match![1]} code={codeString} />
                    )
                  }
                  
                  return (
                    <code
                      className={`${codeClassName} px-1.5 py-0.5 rounded ${
                        isUser
                          ? 'bg-white/20'
                          : 'bg-[var(--color-bg-tertiary)]'
                      }`}
                      {...props}
                    >
                      {children}
                    </code>
                  )
                },
                p({ children }) {
                  return <p className="mb-2 last:mb-0">{children}</p>
                },
                a({ href, children }) {
                  return (
                    <a
                      href={href}
                      target="_blank"
                      rel="noopener noreferrer"
                      className={`underline ${
                        isUser
                          ? 'text-white hover:text-gray-200'
                          : 'text-[var(--color-primary)] hover:text-[var(--color-primary-hover)]'
                      }`}
                    >
                      {children}
                    </a>
                  )
                },
              }}
            >
              {message.content}
            </ReactMarkdown>
          </div>

          {/* Copy Button */}
          <button
            onClick={handleCopyMessage}
            className={`absolute ${isUser ? 'left-2' : 'right-2'} top-2 p-1.5 rounded-lg opacity-0 group-hover:opacity-100 transition-opacity ${
              isUser
                ? 'bg-white/20 hover:bg-white/30'
                : 'bg-[var(--color-bg-tertiary)] hover:bg-[var(--color-bg-hover)]'
            }`}
            aria-label="复制消息"
          >
            {copied ? (
              <Check className={`w-3.5 h-3.5 ${isUser ? 'text-white' : 'text-[var(--color-text-primary)]'}`} />
            ) : (
              <Copy className={`w-3.5 h-3.5 ${isUser ? 'text-white' : 'text-[var(--color-text-primary)]'}`} />
            )}
          </button>
        </div>

        {/* Tool Calls */}
        {isAssistant && toolCalls && toolCalls.length > 0 && (
          <div className="mt-2 space-y-2">
            {toolCalls.map((toolCall, index) => (
              <ToolCallDisplay key={index} toolCall={toolCall} />
            ))}
          </div>
        )}

        {/* Reasoning Process */}
        {isAssistant && reasoningProcess && (
          <div className="mt-3">
            <ReasoningProcess process={reasoningProcess} />
          </div>
        )}

        {/* Timestamp */}
        {showTimestamp && message.timestamp && (
          <div
            className={`mt-1 text-xs text-[var(--color-text-tertiary)] ${
              isUser ? 'text-right' : 'text-left'
            }`}
          >
            {formatTimestamp(message.timestamp)}
          </div>
        )}
      </div>
    </div>
  )
}

Message.displayName = 'Message'
