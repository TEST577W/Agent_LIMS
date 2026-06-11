import React, { useEffect, useRef } from 'react'
import ReactMarkdown from 'react-markdown'
import { Prism as SyntaxHighlighter } from 'react-syntax-highlighter'
import { oneDark } from 'react-syntax-highlighter/dist/esm/styles/prism'
import { Bot } from 'lucide-react'

export interface StreamingMessageProps {
  content: string
  isStreaming?: boolean
  className?: string
}

// 打字光标动画组件
const TypingCursor: React.FC = () => {
  return (
    <span className="inline-block w-2 h-5 ml-1 bg-[var(--color-primary)] animate-pulse" />
  )
}

// 代码块组件
const CodeBlock: React.FC<{
  language: string
  code: string
  isStreaming?: boolean
}> = ({ language, code, isStreaming }) => {
  return (
    <div className="relative group my-3 rounded-lg overflow-hidden bg-[#282c34]">
      <div className="flex items-center justify-between px-4 py-2 bg-[#21252b] text-xs text-gray-400">
        <span>{language || 'text'}</span>
        {isStreaming && (
          <span className="flex items-center gap-1">
            <span className="w-1.5 h-1.5 rounded-full bg-green-500 animate-pulse" />
            <span>生成中...</span>
          </span>
        )}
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

export const StreamingMessage: React.FC<StreamingMessageProps> = ({
  content,
  isStreaming = true,
  className = '',
}) => {
  const containerRef = useRef<HTMLDivElement>(null)

  // 自动滚动到最新内容
  useEffect(() => {
    if (containerRef.current && isStreaming) {
      const container = containerRef.current
      container.scrollTop = container.scrollHeight
    }
  }, [content, isStreaming])

  return (
    <div className={`flex gap-3 ${className}`}>
      {/* Avatar */}
      <div className="flex-shrink-0 w-8 h-8 rounded-full flex items-center justify-center bg-[var(--color-bg-tertiary)]">
        <Bot className="w-5 h-5 text-[var(--color-text-primary)]" />
      </div>

      {/* Content */}
      <div className="flex-1 max-w-[80%]">
        <div className="rounded-2xl px-4 py-3 bg-[var(--color-bg-secondary)] text-[var(--color-text-primary)] rounded-tl-sm">
          {/* Markdown Content */}
          <div className="prose prose-sm max-w-none">
            <ReactMarkdown
              components={{
                code({ className: codeClassName, children, ...props }) {
                  const match = /language-(\w+)/.exec(codeClassName || '')
                  const codeString = String(children).replace(/\n$/, '')
                  const isBlockCode = !!match
                  
                  if (isBlockCode) {
                    return (
                      <CodeBlock
                        language={match![1]}
                        code={codeString}
                        isStreaming={isStreaming}
                      />
                    )
                  }
                  
                  return (
                    <code
                      className={`${codeClassName} px-1.5 py-0.5 rounded bg-[var(--color-bg-tertiary)]`}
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
                      className="underline text-[var(--color-primary)] hover:text-[var(--color-primary-hover)]"
                    >
                      {children}
                    </a>
                  )
                },
              }}
            >
              {content}
            </ReactMarkdown>
          </div>

          {/* Typing Cursor */}
          {isStreaming && <TypingCursor />}
        </div>

        {/* Streaming Indicator */}
        {isStreaming && (
          <div className="mt-1 text-xs text-[var(--color-text-tertiary)] flex items-center gap-1">
            <span className="w-1.5 h-1.5 rounded-full bg-[var(--color-primary)] animate-pulse" />
            <span>正在生成...</span>
          </div>
        )}
      </div>
    </div>
  )
}

StreamingMessage.displayName = 'StreamingMessage'
