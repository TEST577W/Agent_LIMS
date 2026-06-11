import React from 'react'
import { Sparkles, Zap, Globe, Code, Brain, Eye, MessageSquare, Terminal } from 'lucide-react'
import { Badge } from '../ui/Badge'
import { Card, CardHeader, CardContent } from '../ui/Card'
import {
  getModelById,
  formatContextLength,
  getModelTypeName,
  getFeatureName,
  type ModelInfo as ModelConfig,
  type ModelFeature,
} from '../../config/models'

export interface ModelInfoProps {
  modelId?: string
  className?: string
  showStats?: boolean
  compact?: boolean
}

/**
 * 模型信息组件
 * 显示当前模型的详细信息
 */
export const ModelInfo: React.FC<ModelInfoProps> = ({
  modelId,
  className = '',
  showStats = false,
  compact = false,
}) => {
  const model = modelId ? getModelById(modelId) : undefined

  if (!model) {
    return (
      <div className={`text-[var(--color-text-secondary)] ${className}`}>
        未选择模型
      </div>
    )
  }

  if (compact) {
    return <CompactModelInfo model={model} className={className} />
  }

  return (
    <Card className={className} variant="bordered">
      <CardHeader
        className="pb-3"
        title="模型信息"
        action={<Sparkles className="w-5 h-5 text-[var(--color-primary)]" />}
      />
      <CardContent className="space-y-4">
        {/* 基本信息 */}
        <div>
          <div className="flex items-center gap-2 mb-2">
            <span className="text-xl font-bold text-[var(--color-text-primary)]">
              {model.name}
            </span>
            <Badge variant="primary" size="sm">
              {getModelTypeName(model.type)}
            </Badge>
            {model.beta && (
              <Badge variant="warning" size="sm">
                Beta
              </Badge>
            )}
          </div>
          <p className="text-sm text-[var(--color-text-secondary)]">
            {model.description}
          </p>
        </div>

        {/* 提供商 */}
        <div className="flex items-center gap-2 text-sm">
          <Globe className="w-4 h-4 text-[var(--color-text-tertiary)]" />
          <span className="text-[var(--color-text-secondary)]">提供商:</span>
          <span className="font-medium text-[var(--color-text-primary)]">
            {model.provider}
          </span>
        </div>

        {/* 上下文长度 */}
        <div className="flex items-center gap-2 text-sm">
          <Zap className="w-4 h-4 text-[var(--color-text-tertiary)]" />
          <span className="text-[var(--color-text-secondary)]">上下文长度:</span>
          <span className="font-medium text-[var(--color-text-primary)]">
            {formatContextLength(model.contextLength)} tokens
          </span>
        </div>

        {/* 最大输出 */}
        {model.maxTokens && (
          <div className="flex items-center gap-2 text-sm">
            <Terminal className="w-4 h-4 text-[var(--color-text-tertiary)]" />
            <span className="text-[var(--color-text-secondary)]">最大输出:</span>
            <span className="font-medium text-[var(--color-text-primary)]">
              {formatContextLength(model.maxTokens)} tokens
            </span>
          </div>
        )}

        {/* 价格信息 */}
        {model.pricing && (
          <div className="pt-2 border-t border-[var(--color-border-primary)]">
            <p className="text-xs text-[var(--color-text-tertiary)] mb-2">价格 (每 1K tokens)</p>
            <div className="flex gap-4 text-sm">
              <div>
                <span className="text-[var(--color-text-secondary)]">输入:</span>
                <span className="font-medium text-[var(--color-text-primary)] ml-1">
                  ${model.pricing.input.toFixed(4)}
                </span>
              </div>
              <div>
                <span className="text-[var(--color-text-secondary)]">输出:</span>
                <span className="font-medium text-[var(--color-text-primary)] ml-1">
                  ${model.pricing.output.toFixed(4)}
                </span>
              </div>
            </div>
          </div>
        )}

        {/* 支持的功能 */}
        <div className="pt-2 border-t border-[var(--color-border-primary)]">
          <p className="text-xs text-[var(--color-text-tertiary)] mb-2">支持的功能</p>
          <div className="flex flex-wrap gap-2">
            {model.features.map((feature) => (
              <FeatureBadge key={feature} feature={feature} />
            ))}
          </div>
        </div>

        {/* 使用统计（可选） */}
        {showStats && <ModelStats model={model} />}
      </CardContent>
    </Card>
  )
}

/**
 * 紧凑模式的模型信息
 */
const CompactModelInfo: React.FC<{ model: ModelConfig; className?: string }> = ({
  model,
  className = '',
}) => {
  return (
    <div className={`flex items-center gap-3 ${className}`}>
      <Sparkles className="w-4 h-4 text-[var(--color-primary)]" />
      <div className="flex-1 min-w-0">
        <div className="flex items-center gap-2">
          <span className="font-medium text-[var(--color-text-primary)] truncate">
            {model.name}
          </span>
          <Badge variant="default" size="sm">
            {getModelTypeName(model.type)}
          </Badge>
        </div>
        <p className="text-xs text-[var(--color-text-secondary)] truncate">
          {model.description}
        </p>
      </div>
      <div className="text-xs text-[var(--color-text-tertiary)]">
        {formatContextLength(model.contextLength)}
      </div>
    </div>
  )
}

/**
 * 功能徽章组件
 */
const FeatureBadge: React.FC<{ feature: ModelFeature }> = ({ feature }) => {
  const iconMap: Record<ModelFeature, React.ReactNode> = {
    chat: <MessageSquare className="w-3 h-3" />,
    completion: <Terminal className="w-3 h-3" />,
    streaming: <Zap className="w-3 h-3" />,
    function_call: <Code className="w-3 h-3" />,
    vision: <Eye className="w-3 h-3" />,
    code: <Code className="w-3 h-3" />,
    reasoning: <Brain className="w-3 h-3" />,
  }

  return (
    <div className="inline-flex items-center gap-1 px-2 py-1 rounded-md bg-[var(--color-bg-tertiary)] text-xs text-[var(--color-text-secondary)]">
      {iconMap[feature]}
      <span>{getFeatureName(feature)}</span>
    </div>
  )
}

/**
 * 模型使用统计组件（可选）
 */
const ModelStats: React.FC<{ model: ModelConfig }> = ({ model: _model }) => {
  // 这里可以从实际的数据源获取统计信息
  // 目前使用占位数据
  const stats = {
    totalRequests: 1234,
    totalTokens: 567890,
    avgLatency: 1.2,
  }

  return (
    <div className="pt-2 border-t border-[var(--color-border-primary)]">
      <p className="text-xs text-[var(--color-text-tertiary)] mb-2">使用统计</p>
      <div className="grid grid-cols-3 gap-2 text-sm">
        <div className="text-center p-2 rounded bg-[var(--color-bg-secondary)]">
          <div className="font-bold text-[var(--color-text-primary)]">
            {stats.totalRequests.toLocaleString()}
          </div>
          <div className="text-xs text-[var(--color-text-tertiary)]">请求次数</div>
        </div>
        <div className="text-center p-2 rounded bg-[var(--color-bg-secondary)]">
          <div className="font-bold text-[var(--color-text-primary)]">
            {formatContextLength(stats.totalTokens)}
          </div>
          <div className="text-xs text-[var(--color-text-tertiary)]">总 Tokens</div>
        </div>
        <div className="text-center p-2 rounded bg-[var(--color-bg-secondary)]">
          <div className="font-bold text-[var(--color-text-primary)]">
            {stats.avgLatency.toFixed(1)}s
          </div>
          <div className="text-xs text-[var(--color-text-tertiary)]">平均延迟</div>
        </div>
      </div>
    </div>
  )
}

export default ModelInfo
