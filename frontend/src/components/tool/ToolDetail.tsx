import React from 'react'
import { Wrench, Power, PowerOff } from 'lucide-react'
import { Modal } from '../ui/Modal'
import { Button } from '../ui/Button'
import { Badge } from '../ui/Badge'
import { Tool, ToolParameter } from '../../types/api'

export interface ToolDetailProps {
  tool: Tool | null
  isOpen: boolean
  onClose: () => void
  isEnabled: boolean
  onToggleTool: (toolName: string) => void
}

export const ToolDetail: React.FC<ToolDetailProps> = ({
  tool,
  isOpen,
  onClose,
  isEnabled,
  onToggleTool,
}) => {
  if (!tool) return null

  const parameters = Object.entries(tool.parameters || {}) as [string, ToolParameter][]

  return (
    <Modal
      isOpen={isOpen}
      onClose={onClose}
      title="工具详情"
      size="lg"
      footer={
        <Button
          variant={isEnabled ? 'secondary' : 'primary'}
          leftIcon={isEnabled ? <PowerOff className="w-4 h-4" /> : <Power className="w-4 h-4" />}
          onClick={() => {
            onToggleTool(tool.name)
            onClose()
          }}
        >
          {isEnabled ? '禁用工具' : '启用工具'}
        </Button>
      }
    >
      <div className="space-y-6">
        {/* 工具基本信息 */}
        <div>
          <div className="flex items-center gap-3 mb-2">
            <Wrench className="w-6 h-6 text-[var(--color-primary)]" />
            <h3 className="text-xl font-semibold text-[var(--color-text-primary)]">
              {tool.name}
            </h3>
            <Badge variant={isEnabled ? 'success' : 'default'}>
              {isEnabled ? '已启用' : '已禁用'}
            </Badge>
          </div>
          <p className="text-[var(--color-text-secondary)] leading-relaxed">
            {tool.description}
          </p>
        </div>

        {/* 工具参数列表 */}
        {parameters.length > 0 && (
          <div>
            <h4 className="text-lg font-semibold text-[var(--color-text-primary)] mb-3">
              参数列表
            </h4>
            <div className="space-y-3">
              {parameters.map(([paramName, paramDef]) => {
                const isRequired = tool.required?.includes(paramName)
                return (
                  <div
                    key={paramName}
                    className="p-3 rounded-lg bg-[var(--color-bg-secondary)] border border-[var(--color-border-primary)]"
                  >
                    <div className="flex items-start justify-between gap-2 mb-2">
                      <div className="flex items-center gap-2">
                        <span className="font-medium text-[var(--color-text-primary)]">
                          {paramName}
                        </span>
                        {isRequired && (
                          <Badge variant="warning" size="sm">
                            必需
                          </Badge>
                        )}
                      </div>
                      <Badge variant="info" size="sm">
                        {paramDef.type}
                      </Badge>
                    </div>
                    {paramDef.description && (
                      <p className="text-sm text-[var(--color-text-secondary)] mb-2">
                        {paramDef.description}
                      </p>
                    )}
                    {paramDef.enum && (
                      <div className="text-sm">
                        <span className="font-medium text-[var(--color-text-secondary)]">
                          可选值:
                        </span>
                        <div className="flex flex-wrap gap-1 mt-1">
                          {paramDef.enum.map((value) => (
                            <Badge key={value} variant="default" size="sm">
                              {value}
                            </Badge>
                          ))}
                        </div>
                      </div>
                    )}
                    {paramDef.default !== undefined && (
                      <div className="text-sm mt-2">
                        <span className="font-medium text-[var(--color-text-secondary)]">
                          默认值:
                        </span>
                        <span className="ml-2 text-[var(--color-text-primary)]">
                          {JSON.stringify(paramDef.default)}
                        </span>
                      </div>
                    )}
                  </div>
                )
              })}
            </div>
          </div>
        )}

        {/* 使用示例 */}
        <div>
          <h4 className="text-lg font-semibold text-[var(--color-text-primary)] mb-3">
            使用示例
          </h4>
          <div className="p-4 rounded-lg bg-[var(--color-bg-tertiary)] border border-[var(--color-border-primary)]">
            <pre className="text-sm text-[var(--color-text-primary)] overflow-x-auto">
              {JSON.stringify(
                {
                  tool: tool.name,
                  parameters: Object.keys(tool.parameters || {}).reduce(
                    (acc, key) => {
                      const param = tool.parameters[key]
                      acc[key] = param.default !== undefined ? param.default : `<${param.type}>`
                      return acc
                    },
                    {} as Record<string, any>
                  ),
                },
                null,
                2
              )}
            </pre>
          </div>
        </div>

        {/* 无参数提示 */}
        {parameters.length === 0 && (
          <div className="text-center py-4 text-[var(--color-text-secondary)]">
            该工具无需参数
          </div>
        )}
      </div>
    </Modal>
  )
}
