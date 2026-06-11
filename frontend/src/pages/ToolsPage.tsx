import { useState, useEffect } from 'react'
import { Wrench, RefreshCw } from 'lucide-react'
import { ToolList, ToolDetail } from '../components/tool'
import { Button } from '../components/ui/Button'
import { Loading } from '../components/ui/Loading'
import { useToolStore } from '../stores/toolStore'
import { Tool } from '../types/api'

export function ToolsPage() {
  const { tools, enabledTools, isLoading, loadTools, toggleTool } = useToolStore()
  const [selectedTool, setSelectedTool] = useState<Tool | null>(null)
  const [isDetailOpen, setIsDetailOpen] = useState(false)
  const [isRefreshing, setIsRefreshing] = useState(false)

  // 加载工具列表
  useEffect(() => {
    loadTools()
  }, [loadTools])

  // 查看工具详情
  const handleViewDetail = (tool: Tool) => {
    setSelectedTool(tool)
    setIsDetailOpen(true)
  }

  // 切换工具状态
  const handleToggleTool = (toolName: string) => {
    toggleTool(toolName)
  }

  // 刷新工具列表
  const handleRefresh = async () => {
    setIsRefreshing(true)
    await loadTools()
    setIsRefreshing(false)
  }

  // 检查工具是否启用
  const isToolEnabled = (toolName: string) => {
    return enabledTools.includes(toolName)
  }

  return (
    <div className="flex flex-col h-full">
      {/* 页面头部 */}
      <div className="flex items-center justify-between px-6 py-4 border-b border-[var(--color-border-primary)]">
        <div className="flex items-center gap-3">
          <Wrench className="w-6 h-6 text-[var(--color-primary)]" />
          <h1 className="text-2xl font-bold text-[var(--color-text-primary)]">工具配置</h1>
        </div>
        <Button
          variant="outline"
          size="sm"
          leftIcon={<RefreshCw className={`w-4 h-4 ${isRefreshing ? 'animate-spin' : ''}`} />}
          onClick={handleRefresh}
          disabled={isRefreshing || isLoading}
        >
          刷新
        </Button>
      </div>

      {/* 页面内容 */}
      <div className="flex-1 overflow-auto p-6">
        {isLoading && tools.length === 0 ? (
          <div className="flex items-center justify-center h-full">
            <Loading text="加载工具列表中..." />
          </div>
        ) : (
          <ToolList
            tools={tools}
            enabledTools={enabledTools}
            onViewDetail={handleViewDetail}
            onToggleTool={handleToggleTool}
            isLoading={isLoading}
          />
        )}
      </div>

      {/* 工具详情模态框 */}
      <ToolDetail
        tool={selectedTool}
        isOpen={isDetailOpen}
        onClose={() => setIsDetailOpen(false)}
        isEnabled={selectedTool ? isToolEnabled(selectedTool.name) : false}
        onToggleTool={handleToggleTool}
      />
    </div>
  )
}
