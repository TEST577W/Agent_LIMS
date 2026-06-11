import React, { useState } from 'react'
import { 
  Brain, 
  ChevronDown, 
  ChevronRight,
  Clock,
  CheckCircle,
  XCircle,
  Loader2
} from 'lucide-react'
import type { ReasoningProcess as ReasoningProcessType } from '../../types/reasoning'
import { ReasoningStep } from './ReasoningStep'

/**
 * 获取状态对应的图标和颜色
 */
const getStatusInfo = (status: 'running' | 'completed' | 'error') => {
  switch (status) {
    case 'running':
      return {
        icon: Loader2,
        color: 'text-blue-500',
        bg: 'bg-blue-100 dark:bg-blue-900/30',
        text: '执行中',
        animate: true,
      }
    case 'completed':
      return {
        icon: CheckCircle,
        color: 'text-green-500',
        bg: 'bg-green-100 dark:bg-green-900/30',
        text: '已完成',
      }
    case 'error':
      return {
        icon: XCircle,
        color: 'text-red-500',
        bg: 'bg-red-100 dark:bg-red-900/30',
        text: '出错',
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

export interface ReasoningProcessProps {
  process: ReasoningProcessType
  defaultExpanded?: boolean
  className?: string
}

export const ReasoningProcess: React.FC<ReasoningProcessProps> = ({
  process,
  defaultExpanded = false,
  className = '',
}) => {
  const [isExpanded, setIsExpanded] = useState(defaultExpanded)
  const [allStepsExpanded, setAllStepsExpanded] = useState(false)
  const statusInfo = getStatusInfo(process.status)
  const StatusIcon = statusInfo.icon

  return (
    <div className={`rounded-lg border border-[var(--color-border-primary)] bg-[var(--color-bg-secondary)] overflow-hidden ${className}`}>
      {/* 头部 */}
      <div 
        className="flex items-center justify-between p-3 bg-[var(--color-bg-tertiary)] cursor-pointer hover:bg-[var(--color-bg-hover)] transition-colors"
        onClick={() => setIsExpanded(!isExpanded)}
      >
        <div className="flex items-center gap-3">
          <button className="p-0.5 rounded hover:bg-[var(--color-bg-primary)] transition-colors">
            {isExpanded ? (
              <ChevronDown className="w-4 h-4 text-[var(--color-text-secondary)]" />
            ) : (
              <ChevronRight className="w-4 h-4 text-[var(--color-text-secondary)]" />
            )}
          </button>
          <Brain className="w-5 h-5 text-[var(--color-primary)]" />
          <span className="font-medium text-sm text-[var(--color-text-primary)]">
            推理过程
          </span>
          <span className="text-xs text-[var(--color-text-secondary)]">
            ({process.steps.length} 个步骤)
          </span>
        </div>

        <div className="flex items-center gap-3">
          {/* 状态 */}
          <div className={`flex items-center gap-1 px-2 py-0.5 rounded text-xs ${statusInfo.bg} ${statusInfo.color}`}>
            <StatusIcon className={`w-3 h-3 ${statusInfo.animate ? 'animate-spin' : ''}`} />
            <span>{statusInfo.text}</span>
          </div>
          
          {/* 执行时间 */}
          {process.totalDuration && (
            <div className="flex items-center gap-1 text-xs text-[var(--color-text-tertiary)]">
              <Clock className="w-3 h-3" />
              <span>{formatDuration(process.totalDuration)}</span>
            </div>
          )}
        </div>
      </div>

      {/* 展开内容 */}
      {isExpanded && (
        <div className="p-4 animate-slide-down">
          {/* 工具栏 */}
          <div className="flex items-center justify-between mb-4">
            <div className="text-xs text-[var(--color-text-tertiary)]">
              开始时间: {new Date(process.startTime).toLocaleString('zh-CN')}
              {process.endTime && (
                <span className="ml-3">
                  结束时间: {new Date(process.endTime).toLocaleString('zh-CN')}
                </span>
              )}
            </div>
            <button
              onClick={(e) => {
                e.stopPropagation()
                setAllStepsExpanded(!allStepsExpanded)
              }}
              className="text-xs text-[var(--color-primary)] hover:text-[var(--color-primary-hover)] transition-colors"
            >
              {allStepsExpanded ? '折叠所有步骤' : '展开所有步骤'}
            </button>
          </div>

          {/* 步骤列表 */}
          <div className="space-y-4">
            {process.steps.map((step, index) => (
              <ReasoningStep
                key={step.id}
                step={step}
                stepNumber={index + 1}
                isLast={index === process.steps.length - 1}
                defaultExpanded={allStepsExpanded}
              />
            ))}
          </div>

          {/* 空状态 */}
          {process.steps.length === 0 && (
            <div className="text-center py-8 text-[var(--color-text-tertiary)]">
              <Brain className="w-12 h-12 mx-auto mb-2 opacity-50" />
              <p className="text-sm">暂无推理步骤</p>
            </div>
          )}
        </div>
      )}
    </div>
  )
}

ReasoningProcess.displayName = 'ReasoningProcess'
