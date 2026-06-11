import React, { useState } from 'react'
import { 
  Brain, 
  Wrench, 
  BarChart3, 
  ChevronDown, 
  ChevronRight,
  Clock 
} from 'lucide-react'
import type { ReasoningStep as ReasoningStepType, ReasoningStepType as StepType } from '../../types/reasoning'
import { ToolCall } from './ToolCall'

/**
 * 获取步骤类型对应的图标
 */
const getStepIcon = (type: StepType) => {
  switch (type) {
    case 'thinking':
      return Brain
    case 'tool_call':
      return Wrench
    case 'result_analysis':
      return BarChart3
    default:
      return Brain
  }
}

/**
 * 获取步骤类型对应的颜色
 */
const getStepColor = (type: StepType) => {
  switch (type) {
    case 'thinking':
      return {
        bg: 'bg-blue-100 dark:bg-blue-900/30',
        text: 'text-blue-600 dark:text-blue-400',
        border: 'border-blue-200 dark:border-blue-800',
      }
    case 'tool_call':
      return {
        bg: 'bg-purple-100 dark:bg-purple-900/30',
        text: 'text-purple-600 dark:text-purple-400',
        border: 'border-purple-200 dark:border-purple-800',
      }
    case 'result_analysis':
      return {
        bg: 'bg-green-100 dark:bg-green-900/30',
        text: 'text-green-600 dark:text-green-400',
        border: 'border-green-200 dark:border-green-800',
      }
    default:
      return {
        bg: 'bg-gray-100 dark:bg-gray-900/30',
        text: 'text-gray-600 dark:text-gray-400',
        border: 'border-gray-200 dark:border-gray-800',
      }
  }
}

/**
 * 获取步骤类型对应的中文名称
 */
const getStepTypeName = (type: StepType) => {
  switch (type) {
    case 'thinking':
      return '思考'
    case 'tool_call':
      return '工具调用'
    case 'result_analysis':
      return '结果分析'
    default:
      return '未知'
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

export interface ReasoningStepProps {
  step: ReasoningStepType
  stepNumber: number
  isLast?: boolean
  defaultExpanded?: boolean
  className?: string
}

export const ReasoningStep: React.FC<ReasoningStepProps> = ({
  step,
  stepNumber,
  isLast = false,
  defaultExpanded = false,
  className = '',
}) => {
  const [isExpanded, setIsExpanded] = useState(defaultExpanded)
  const Icon = getStepIcon(step.type)
  const colors = getStepColor(step.type)

  return (
    <div className={`relative ${className}`}>
      {/* 连接线 */}
      {!isLast && (
        <div className="absolute left-[19px] top-[40px] w-0.5 h-[calc(100%-40px)] bg-[var(--color-border-primary)]" />
      )}

      {/* 步骤内容 */}
      <div className="flex gap-3">
        {/* 步骤序号和图标 */}
        <div className="flex-shrink-0 relative z-10">
          <div className={`w-10 h-10 rounded-full flex items-center justify-center ${colors.bg} ${colors.border} border-2`}>
            <Icon className={`w-5 h-5 ${colors.text}`} />
          </div>
        </div>

        {/* 步骤详情 */}
        <div className="flex-1 min-w-0">
          {/* 步骤头部 */}
          <div 
            className={`flex items-center gap-2 mb-2 cursor-pointer select-none`}
            onClick={() => setIsExpanded(!isExpanded)}
          >
            <button className="p-0.5 rounded hover:bg-[var(--color-bg-hover)] transition-colors">
              {isExpanded ? (
                <ChevronDown className="w-4 h-4 text-[var(--color-text-secondary)]" />
              ) : (
                <ChevronRight className="w-4 h-4 text-[var(--color-text-secondary)]" />
              )}
            </button>
            <span className={`text-sm font-medium ${colors.text}`}>
              步骤 {stepNumber}: {getStepTypeName(step.type)}
            </span>
            <span className="text-sm text-[var(--color-text-secondary)]">
              {step.title}
            </span>
            {step.duration && (
              <div className="flex items-center gap-1 text-xs text-[var(--color-text-tertiary)]">
                <Clock className="w-3 h-3" />
                <span>{formatDuration(step.duration)}</span>
              </div>
            )}
          </div>

          {/* 展开内容 */}
          {isExpanded && (
            <div className="pl-6 space-y-3 animate-slide-down">
              {/* 步骤内容 */}
              <div className="p-3 rounded-lg bg-[var(--color-bg-secondary)] border border-[var(--color-border-primary)]">
                <p className="text-sm text-[var(--color-text-primary)] whitespace-pre-wrap">
                  {step.content}
                </p>
              </div>

              {/* 工具调用信息 */}
              {step.toolCall && (
                <ToolCall toolCall={step.toolCall} />
              )}

              {/* 时间戳 */}
              <div className="text-xs text-[var(--color-text-tertiary)]">
                {new Date(step.timestamp).toLocaleString('zh-CN')}
              </div>
            </div>
          )}
        </div>
      </div>
    </div>
  )
}

ReasoningStep.displayName = 'ReasoningStep'
