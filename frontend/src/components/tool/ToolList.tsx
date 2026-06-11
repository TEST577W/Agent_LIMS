import React from 'react'
import { Wrench, Eye, Power, PowerOff } from 'lucide-react'
import { Card, CardHeader, CardContent } from '../ui/Card'
import { Button } from '../ui/Button'
import { Badge } from '../ui/Badge'
import { Tool } from '../../types/api'

export interface ToolListProps {
  tools: Tool[]
  enabledTools: string[]
  onViewDetail: (tool: Tool) => void
  onToggleTool: (toolName: string) => void
  isLoading?: boolean
}

export const ToolList: React.FC<ToolListProps> = ({
  tools,
  enabledTools,
  onViewDetail,
  onToggleTool,
  isLoading = false,
}) => {
  if (isLoading) {
    return (
      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
        {[1, 2, 3, 4, 5, 6].map((i) => (
          <Card key={i} variant="bordered" className="animate-pulse">
            <div className="h-32 bg-[var(--color-bg-tertiary)] rounded" />
          </Card>
        ))}
      </div>
    )
  }

  if (tools.length === 0) {
    return (
      <div className="flex flex-col items-center justify-center py-12">
        <Wrench className="w-12 h-12 text-[var(--color-text-tertiary)] mb-4" />
        <p className="text-[var(--color-text-secondary)]">暂无可用工具</p>
      </div>
    )
  }

  return (
    <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
      {tools.map((tool) => {
        const isEnabled = enabledTools.includes(tool.name)
        const parameterCount = Object.keys(tool.parameters || {}).length

        return (
          <Card
            key={tool.name}
            variant="bordered"
            hoverable
            className="transition-all duration-200"
          >
            <CardHeader
              title={tool.name}
              subtitle={tool.description}
              action={
                <Badge variant={isEnabled ? 'success' : 'default'} size="sm">
                  {isEnabled ? '已启用' : '已禁用'}
                </Badge>
              }
            />
            <CardContent>
              <div className="mt-4 space-y-3">
                {/* 工具参数信息 */}
                <div className="flex items-center gap-2 text-sm text-[var(--color-text-secondary)]">
                  <span className="font-medium">参数数量:</span>
                  <span>{parameterCount}</span>
                </div>

                {/* 必需参数 */}
                {tool.required && tool.required.length > 0 && (
                  <div className="text-sm">
                    <span className="font-medium text-[var(--color-text-secondary)]">
                      必需参数:
                    </span>
                    <div className="flex flex-wrap gap-1 mt-1">
                      {tool.required.map((param) => (
                        <Badge key={param} variant="warning" size="sm">
                          {param}
                        </Badge>
                      ))}
                    </div>
                  </div>
                )}

                {/* 操作按钮 */}
                <div className="flex gap-2 pt-2">
                  <Button
                    variant="outline"
                    size="sm"
                    leftIcon={<Eye className="w-4 h-4" />}
                    onClick={() => onViewDetail(tool)}
                    className="flex-1"
                  >
                    查看详情
                  </Button>
                  <Button
                    variant={isEnabled ? 'secondary' : 'primary'}
                    size="sm"
                    leftIcon={
                      isEnabled ? (
                        <PowerOff className="w-4 h-4" />
                      ) : (
                        <Power className="w-4 h-4" />
                      )
                    }
                    onClick={() => onToggleTool(tool.name)}
                    className="flex-1"
                  >
                    {isEnabled ? '禁用' : '启用'}
                  </Button>
                </div>
              </div>
            </CardContent>
          </Card>
        )
      })}
    </div>
  )
}
