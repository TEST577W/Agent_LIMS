import { useEffect } from 'react'
import { Puzzle, RefreshCw } from 'lucide-react'
import { PluginList } from '../components/plugin'
import { useToolStore } from '../stores/toolStore'
import { Button } from '../components/ui/Button'

export function PluginsPage() {
  const { plugins, isLoading, loadPlugins, reloadPlugin, loadPluginByName, unloadPluginByName } = useToolStore()

  // 初始加载插件列表
  useEffect(() => {
    loadPlugins()
  }, [loadPlugins])

  // 刷新插件列表
  const handleRefresh = () => {
    loadPlugins()
  }

  return (
    <div className="flex flex-col h-full">
      {/* 页面头部 */}
      <div className="flex items-center justify-between px-6 py-4 border-b border-[var(--color-border-primary)]">
        <div className="flex items-center gap-3">
          <Puzzle className="w-6 h-6 text-[var(--color-primary)]" />
          <div>
            <h1 className="text-xl font-semibold text-[var(--color-text-primary)]">
              插件管理
            </h1>
            <p className="text-sm text-[var(--color-text-secondary)]">
              管理系统插件，扩展功能能力
            </p>
          </div>
        </div>
        <Button
          variant="outline"
          size="sm"
          leftIcon={<RefreshCw className="w-4 h-4" />}
          onClick={handleRefresh}
          loading={isLoading}
        >
          刷新
        </Button>
      </div>

      {/* 插件列表 */}
      <div className="flex-1 overflow-y-auto p-6">
        <PluginList
          plugins={plugins}
          isLoading={isLoading}
          onReload={reloadPlugin}
          onUnload={unloadPluginByName}
          onLoad={loadPluginByName}
        />
      </div>
    </div>
  )
}
