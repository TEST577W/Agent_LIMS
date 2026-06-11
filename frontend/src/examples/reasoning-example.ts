/**
 * 推理过程可视化使用示例
 * 
 * 本文件展示如何在消息中使用推理过程可视化功能
 */

import type { ReasoningProcess, ReasoningStep } from '../types/reasoning'

/**
 * 示例：创建一个完整的推理过程
 */
export const createExampleReasoningProcess = (): ReasoningProcess => {
  const startTime = new Date().toISOString()
  
  // 步骤1：思考
  const thinkingStep: ReasoningStep = {
    id: 'step-1',
    type: 'thinking',
    title: '分析用户问题',
    content: '用户询问如何实现用户认证功能。我需要考虑以下几个方面：\n1. 认证方式的选择（JWT、Session等）\n2. 安全性要求\n3. 性能考虑\n4. 用户体验',
    timestamp: startTime,
    duration: 500,
  }

  // 步骤2：工具调用
  const toolCallStep: ReasoningStep = {
    id: 'step-2',
    type: 'tool_call',
    title: '查询相关文档',
    content: '使用知识库检索工具查找认证相关的最佳实践文档',
    timestamp: new Date(Date.now() + 600).toISOString(),
    duration: 1200,
    toolCall: {
      id: 'tool-call-1',
      name: 'knowledge_base_search',
      description: '搜索知识库',
      input: {
        query: '用户认证最佳实践',
        knowledgeBaseIds: ['kb-001', 'kb-002'],
        topK: 5,
      },
      output: {
        results: [
          {
            content: 'JWT认证是一种无状态的认证方式...',
            score: 0.95,
            documentId: 'doc-001',
          },
          {
            content: 'Session认证需要服务器端存储...',
            score: 0.88,
            documentId: 'doc-002',
          },
        ],
        total: 2,
      },
      status: 'success',
      startTime: new Date(Date.now() + 600).toISOString(),
      endTime: new Date(Date.now() + 1800).toISOString(),
      duration: 1200,
    },
  }

  // 步骤3：结果分析
  const analysisStep: ReasoningStep = {
    id: 'step-3',
    type: 'result_analysis',
    title: '综合分析结果',
    content: '根据检索到的文档，我推荐使用JWT认证方式，原因如下：\n1. 无状态，易于扩展\n2. 跨域支持好\n3. 性能优秀\n4. 安全性可以通过配置加强',
    timestamp: new Date(Date.now() + 2000).toISOString(),
    duration: 300,
  }

  const endTime = new Date(Date.now() + 2500).toISOString()

  return {
    id: 'reasoning-001',
    steps: [thinkingStep, toolCallStep, analysisStep],
    startTime,
    endTime,
    totalDuration: 2500,
    status: 'completed',
  }
}

/**
 * 示例：创建一个正在执行的推理过程
 */
export const createRunningReasoningProcess = (): ReasoningProcess => {
  const startTime = new Date().toISOString()
  
  const thinkingStep: ReasoningStep = {
    id: 'step-1',
    type: 'thinking',
    title: '分析问题',
    content: '正在分析用户的问题...',
    timestamp: startTime,
    duration: 500,
  }

  const toolCallStep: ReasoningStep = {
    id: 'step-2',
    type: 'tool_call',
    title: '执行工具',
    content: '正在调用工具获取数据...',
    timestamp: new Date(Date.now() + 600).toISOString(),
    toolCall: {
      id: 'tool-call-1',
      name: 'database_query',
      description: '查询数据库',
      input: {
        query: 'SELECT * FROM users WHERE id = ?',
        params: [123],
      },
      status: 'running',
      startTime: new Date(Date.now() + 600).toISOString(),
    },
  }

  return {
    id: 'reasoning-002',
    steps: [thinkingStep, toolCallStep],
    startTime,
    status: 'running',
  }
}

/**
 * 示例：创建一个出错的推理过程
 */
export const createErrorReasoningProcess = (): ReasoningProcess => {
  const startTime = new Date().toISOString()
  
  const thinkingStep: ReasoningStep = {
    id: 'step-1',
    type: 'thinking',
    title: '分析问题',
    content: '尝试分析用户的问题',
    timestamp: startTime,
    duration: 500,
  }

  const toolCallStep: ReasoningStep = {
    id: 'step-2',
    type: 'tool_call',
    title: '执行工具',
    content: '工具调用失败',
    timestamp: new Date(Date.now() + 600).toISOString(),
    duration: 200,
    toolCall: {
      id: 'tool-call-1',
      name: 'external_api',
      description: '调用外部API',
      input: {
        url: 'https://api.example.com/data',
        method: 'GET',
      },
      status: 'error',
      error: '网络错误：连接超时',
      startTime: new Date(Date.now() + 600).toISOString(),
      endTime: new Date(Date.now() + 800).toISOString(),
      duration: 200,
    },
  }

  const endTime = new Date(Date.now() + 900).toISOString()

  return {
    id: 'reasoning-003',
    steps: [thinkingStep, toolCallStep],
    startTime,
    endTime,
    totalDuration: 900,
    status: 'error',
  }
}

/**
 * 在 Message 组件中使用推理过程的示例
 * 
 * ```tsx
 * import { Message } from './components/chat'
 * import { createExampleReasoningProcess } from './examples/reasoning-example'
 * 
 * const ExampleChat = () => {
 *   const message = {
 *     role: 'assistant',
 *     content: '根据分析，我推荐使用JWT认证方式...',
 *     timestamp: new Date().toISOString(),
 *   }
 *   
 *   const reasoningProcess = createExampleReasoningProcess()
 *   
 *   return (
 *     <Message 
 *       message={message}
 *       reasoningProcess={reasoningProcess}
 *       showTimestamp={true}
 *     />
 *   )
 * }
 * ```
 */
