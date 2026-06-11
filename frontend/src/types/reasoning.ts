/**
 * 推理过程类型定义
 */

/**
 * 推理步骤类型
 */
export type ReasoningStepType = 'thinking' | 'tool_call' | 'result_analysis'

/**
 * 工具调用状态
 */
export type ToolCallStatus = 'pending' | 'running' | 'success' | 'error'

/**
 * 推理步骤
 */
export interface ReasoningStep {
  id: string
  type: ReasoningStepType
  title: string
  content: string
  timestamp: string
  duration?: number // 执行时间（毫秒）
  toolCall?: ToolCallInfo
  metadata?: Record<string, any>
}

/**
 * 工具调用信息
 */
export interface ToolCallInfo {
  id: string
  name: string
  description?: string
  input: Record<string, any>
  output?: any
  status: ToolCallStatus
  error?: string
  startTime: string
  endTime?: string
  duration?: number // 执行时间（毫秒）
}

/**
 * 推理过程
 */
export interface ReasoningProcess {
  id: string
  steps: ReasoningStep[]
  startTime: string
  endTime?: string
  totalDuration?: number // 总执行时间（毫秒）
  status: 'running' | 'completed' | 'error'
  metadata?: Record<string, any>
}
