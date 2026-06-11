import React, { useState } from 'react'
import { Prism as SyntaxHighlighter } from 'react-syntax-highlighter'
import { oneDark } from 'react-syntax-highlighter/dist/esm/styles/prism'
import { 
  Wrench, 
  ChevronDown, 
  ChevronRight,
  Clock,
  CheckCircle,
  XCircle,
  Loader2
} from 'lucide-react'
import type { ToolCallInfo, ToolCallStatus } from '../../types/reasoning'

/**
 * 获取状态对应的图标和颜色
 */
const getStatusInfo = (status: ToolCallStatus) => {
  switch (status) {
    case 'pending':
      return {
        icon: Clock,
        color: 'text-gray-500',
        bg: 'bg-gray-100 dark:bg-gray-800',
        text: '等待中',
      }
    case 'running':
      return {
        icon: Loader2,
        color: 'text-blue-500',
        bg: 'bg-blue-100 dark:bg-blue-900/30',
        text: '执行中',
        animate: true,
      }
    case 'success':
      return {
        icon: CheckCircle,
        color: 'text-green-500',
        bg: 'bg-green-100 dark:bg-green-900/30',
        text: '成功',
      }
    case 'error':
      return {
        icon: XCircle,
        color: 'text-red-500',
        bg: 'bg-red-100 dark:bg-red-900/30',
        text: '失败',
      }
    default:
      return {
        icon: Clock,
        color: 'text-gray-500',
        bg: 'bg-gray-100 dark:bg-gray-800',
        text: '未知',
      }
  }
}

/**
 * 格式化执行时间
 */
const formatDuration = (ms?: number) => {
  if (!ms) return ''
  if (ms < 1000) return `${ms}ms`
  if (ms < 60000) return `${(ms / 1000).toFixed(2)}s`
  return `${(ms / 60000).toFixed(2)}min`
}

export interface ToolCallProps {
  toolCall: ToolCallInfo
  className?: string
}

export const ToolCall: React.FC<ToolCallProps> = ({
  toolCall,
  className = '',
}) => {
  const [showInput, setShowInput] = useState(false)
  const [showOutput, setShowOutput] = useState(false)
  const statusInfo = getStatusInfo(toolCall.status)
  const StatusIcon = statusInfo.icon

  return (
    <div className={`p-3 rounded-lg bg-[var(--color-bg-secondary)] border border-[var(--color-border-primary)] ${className}`}>
      {/* 工具头部 */}
      <div className="flex items-center gap-2 mb-2">
        <Wrench className="w-4 h-4 text-[var(--color-primary)]" />
        <span className="font-medium text-sm text-[var(--color-text-primary)]">
          {toolCall.name}
        </span>
        {toolCall.description && (
          <span className="text-xs text-[var(--color-text-secondary)]">
            - {toolCall.description}
          </span>
        )}
        <div className={`flex items-center gap-1 px-2 py-0.5 rounded text-xs ${statusInfo.bg} ${statusInfo.color}`}>
          <StatusIcon className={`w-3 h-3 ${statusInfo.animate ? 'animate-spin' : ''}`} />
          <span>{statusInfo.text}</span>
        </div>
        {toolCall.duration && (
          <div className="flex items-center gap-1 text-xs text-[var(--color-text-tertiary)]">
            <Clock className="w-3 h-3" />
            <span>{formatDuration(toolCall.duration)}</span>
          </div>
        )}
      </div>

      {/* 输入参数 */}
      <div className="mb-2">
        <button
          onClick={() => setShowInput(!showInput)}
          className="flex items-center gap-1 text-xs text-[var(--color-text-secondary)] hover:text-[var(--color-text-primary)] transition-colors"
        >
          {showInput ? (
            <ChevronDown className="w-3 h-3" />
          ) : (
            <ChevronRight className="w-3 h-3" />
          )}
          <span>输入参数</span>
        </button>
        {showInput && (
          <div className="mt-2 rounded-lg overflow-hidden animate-slide-down">
            <SyntaxHighlighter
              language="json"
              style={oneDark}
              customStyle={{
                margin: 0,
                padding: '0.75rem',
                background: '#282c34',
                fontSize: '0.75rem',
              }}
            >
              {JSON.stringify(toolCall.input, null, 2)}
            </SyntaxHighlighter>
          </div>
        )}
      </div>

      {/* 输出结果 */}
      {toolCall.output !== undefined && (
        <div className="mb-2">
          <button
            onClick={() => setShowOutput(!showOutput)}
            className="flex items-center gap-1 text-xs text-[var(--color-text-secondary)] hover:text-[var(--color-text-primary)] transition-colors"
          >
            {showOutput ? (
              <ChevronDown className="w-3 h-3" />
            ) : (
              <ChevronRight className="w-3 h-3" />
            )}
            <span>输出结果</span>
          </button>
          {showOutput && (
            <div className="mt-2 rounded-lg overflow-hidden animate-slide-down">
              <SyntaxHighlighter
                language="json"
                style={oneDark}
                customStyle={{
                  margin: 0,
                  padding: '0.75rem',
                  background: '#282c34',
                  fontSize: '0.75rem',
                }}
              >
                {JSON.stringify(toolCall.output, null, 2)}
              </SyntaxHighlighter>
            </div>
          )}
        </div>
      )}

      {/* 错误信息 */}
      {toolCall.error && (
        <div className="mt-2 p-2 rounded bg-red-50 dark:bg-red-900/20 border border-red-200 dark:border-red-800">
          <p className="text-xs text-red-600 dark:text-red-400">
            {toolCall.error}
          </p>
        </div>
      )}

      {/* 时间信息 */}
      <div className="mt-2 flex items-center gap-4 text-xs text-[var(--color-text-tertiary)]">
        <span>开始: {new Date(toolCall.startTime).toLocaleTimeString('zh-CN')}</span>
        {toolCall.endTime && (
          <span>结束: {new Date(toolCall.endTime).toLocaleTimeString('zh-CN')}</span>
        )}
      </div>
    </div>
  )
}

ToolCall.displayName = 'ToolCall'
