/**
 * 模型类型定义
 */
export type ModelType = 'gpt' | 'claude' | 'qwen' | 'llama' | 'other'

/**
 * 模型功能特性
 */
export type ModelFeature = 
  | 'chat'           // 对话能力
  | 'completion'     // 文本补全
  | 'streaming'      // 流式输出
  | 'function_call'  // 函数调用
  | 'vision'         // 视觉理解
  | 'code'           // 代码生成
  | 'reasoning'      // 推理能力

/**
 * 模型信息接口
 */
export interface ModelInfo {
  id: string                    // 模型唯一标识
  name: string                  // 显示名称
  description: string           // 模型描述
  provider: string              // 提供商
  type: ModelType               // 模型类型
  contextLength: number         // 上下文长度
  features: ModelFeature[]      // 支持的功能
  maxTokens?: number            // 最大输出 token 数
  pricing?: {                   // 价格信息（可选）
    input: number               // 输入价格（每 1K tokens）
    output: number              // 输出价格（每 1K tokens）
  }
  deprecated?: boolean          // 是否已弃用
  beta?: boolean                // 是否为测试版
}

/**
 * 可用模型列表
 */
export const AVAILABLE_MODELS: ModelInfo[] = [
  {
    id: 'qwen3.7-max',
    name: 'Qwen3.7 Max',
    description: 'rag_config.yaml 中配置的默认模型，适合复杂推理与高质量对话。',
    provider: 'Alibaba Cloud DashScope',
    type: 'qwen',
    contextLength: 32000,
    maxTokens: 4096,
    features: ['chat', 'completion', 'streaming', 'function_call', 'reasoning', 'code'],
  },
  {
    id: 'qwen3.7-plus',
    name: 'Qwen3.7 Plus',
    description: 'rag_config.yaml 中配置的高性价比模型，适合通用对话和长输出。',
    provider: 'Alibaba Cloud DashScope',
    type: 'qwen',
    contextLength: 32000,
    maxTokens: 8192,
    features: ['chat', 'completion', 'streaming', 'function_call'],
  },
  {
    id: 'kimi-k2.6',
    name: 'Kimi K2.6',
    description: 'rag_config.yaml 中配置的 Kimi 模型，适合长文本理解与通用问答。',
    provider: 'Moonshot via DashScope',
    type: 'other',
    contextLength: 128000,
    maxTokens: 16384,
    features: ['chat', 'completion', 'streaming', 'reasoning'],
  },
]

/**
 * 默认选中的模型
 */
export const DEFAULT_MODEL = 'qwen3.7-max'

/**
 * 根据模型 ID 获取模型信息
 */
export function getModelById(modelId: string): ModelInfo | undefined {
  return AVAILABLE_MODELS.find((model) => model.id === modelId)
}

/**
 * 获取指定类型的模型列表
 */
export function getModelsByType(type: ModelType): ModelInfo[] {
  return AVAILABLE_MODELS.filter((model) => model.type === type)
}

/**
 * 获取支持指定功能的模型列表
 */
export function getModelsByFeature(feature: ModelFeature): ModelInfo[] {
  return AVAILABLE_MODELS.filter((model) => model.features.includes(feature))
}

/**
 * 格式化上下文长度显示
 */
export function formatContextLength(length: number): string {
  if (length >= 1000000) {
    return `${(length / 1000000).toFixed(1)}M`
  }
  if (length >= 1000) {
    return `${(length / 1000).toFixed(0)}K`
  }
  return length.toString()
}

/**
 * 获取模型类型显示名称
 */
export function getModelTypeName(type: ModelType): string {
  const typeNames: Record<ModelType, string> = {
    gpt: 'GPT',
    claude: 'Claude',
    qwen: 'Qwen',
    llama: 'Llama',
    other: '其他',
  }
  return typeNames[type]
}

/**
 * 获取功能显示名称
 */
export function getFeatureName(feature: ModelFeature): string {
  const featureNames: Record<ModelFeature, string> = {
    chat: '对话',
    completion: '文本补全',
    streaming: '流式输出',
    function_call: '函数调用',
    vision: '视觉理解',
    code: '代码生成',
    reasoning: '推理',
  }
  return featureNames[feature]
}
