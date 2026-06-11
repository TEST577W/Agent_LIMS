import React, { useState } from 'react'
import { RefreshCw, Trash2, Play, AlertCircle, Package } from 'lucide-react'
import { Plugin, PluginStatus } from '../../types/api'
import { Card, CardHeader, CardContent, CardFooter } from '../ui/Card'
import { Badge } from '../ui/Badge'
import { Button } from '../ui/Button'
import { Modal } from '../ui/Modal'

export interface PluginListProps {
  plugins: Plugin[]
  isLoading: boolean
  onReload: (pluginName: string) => Promise<boolean>
  onUnload: (pluginName: string) => Promise<boolean>
  onLoad: (pluginName: string) => Promise<boolean>
}

/**
 * 获取状态徽章配置
 */
const getStatusBadge = (status: PluginStatus) => {
  switch (status) {
    case 'loaded':
      return { variant: 'success' as const, text: '已加载' }
    case 'unloaded':
      return { variant: 'warning' as const, text: '已卸载' }
    case 'error':
      return { variant: 'error' as const, text: '错误' }
    default:
      return { variant: 'default' as const, text: '未知' }
  }
}

/**
 * 插件卡片组件
 */
const PluginCard: React.FC<{
  plugin: Plugin
  onReload: (pluginName: string) => Promise<boolean>
  onUnload: (pluginName: string) => Promise<boolean>
  onLoad: (pluginName: string) => Promise<boolean>
}> = ({ plugin, onReload, onUnload, onLoad }) => {
  const [isOperating, setIsOperating] = useState(false)
  const [showConfirmModal, setShowConfirmModal] = useState(false)
  const [confirmAction, setConfirmAction] = useState<'unload' | 'reload' | 'load' | null>(null)

  const statusBadge = getStatusBadge(plugin.status)
  const isLoaded = plugin.status === 'loaded'
  const isUnloaded = plugin.status === 'unloaded'
  const hasError = plugin.status === 'error'

  const handleAction = async () => {
    setIsOperating(true)
    try {
      let success = false
      if (confirmAction === 'reload') {
        success = await onReload(plugin.name)
      } else if (confirmAction === 'unload') {
        success = await onUnload(plugin.name)
      } else if (confirmAction === 'load') {
        success = await onLoad(plugin.name)
      }
      if (success) {
        setShowConfirmModal(false)
        setConfirmAction(null)
      }
    } finally {
      setIsOperating(false)
    }
  }

  const openConfirmModal = (action: 'unload' | 'reload' | 'load') => {
    setConfirmAction(action)
    setShowConfirmModal(true)
  }

  const getConfirmMessage = () => {
    switch (confirmAction) {
      case 'unload':
        return `确定要卸载插件 "${plugin.name}" 吗？`
      case 'reload':
        return `确定要重载插件 "${plugin.name}" 吗？`
      case 'load':
        return `确定要加载插件 "${plugin.name}" 吗？`
      default:
        return ''
    }
  }

  return (
    <>
      <Card variant="bordered" hoverable className="h-full flex flex-col">
        <CardHeader
          title={plugin.name}
          subtitle={`v${plugin.version}`}
          action={
            <Badge variant={statusBadge.variant} size="sm">
              {statusBadge.text}
            </Badge>
          }
        />
        <CardContent className="flex-1">
          <div className="space-y-3">
            {/* 描述 */}
            <p className="text-sm text-[var(--color-text-secondary)] line-clamp-2">
              {plugin.description || '暂无描述'}
            </p>

            {/* 作者信息 */}
            {plugin.config?.author && (
              <div className="flex items-center gap-2 text-sm text-[var(--color-text-secondary)]">
                <span>作者:</span>
                <span className="font-medium">{plugin.config.author}</span>
              </div>
            )}

            {/* 加载时间 */}
            {plugin.config?.loadedAt && (
              <div className="flex items-center gap-2 text-sm text-[var(--color-text-secondary)]">
                <span>加载时间:</span>
                <span>{new Date(plugin.config.loadedAt).toLocaleString('zh-CN')}</span>
              </div>
            )}

            {/* 工具数量 */}
            {plugin.tools && plugin.tools.length > 0 && (
              <div className="flex items-center gap-2 text-sm text-[var(--color-text-secondary)]">
                <Package className="w-4 h-4" />
                <span>提供 {plugin.tools.length} 个工具</span>
              </div>
            )}

            {/* 错误信息 */}
            {hasError && plugin.error && (
              <div className="flex items-start gap-2 p-2 rounded-md bg-[var(--color-error)]/10 text-[var(--color-error)]">
                <AlertCircle className="w-4 h-4 flex-shrink-0 mt-0.5" />
                <p className="text-sm flex-1">{plugin.error}</p>
              </div>
            )}
          </div>
        </CardContent>
        <CardFooter>
          <div className="flex items-center gap-2 w-full">
            {/* 重载按钮 */}
            {(isLoaded || hasError) && (
              <Button
                variant="outline"
                size="sm"
                leftIcon={<RefreshCw className="w-4 h-4" />}
                onClick={() => openConfirmModal('reload')}
                disabled={isOperating}
              >
                重载
              </Button>
            )}

            {/* 卸载按钮 */}
            {isLoaded && (
              <Button
                variant="outline"
                size="sm"
                leftIcon={<Trash2 className="w-4 h-4" />}
                onClick={() => openConfirmModal('unload')}
                disabled={isOperating}
              >
                卸载
              </Button>
            )}

            {/* 加载按钮 */}
            {isUnloaded && (
              <Button
                variant="primary"
                size="sm"
                leftIcon={<Play className="w-4 h-4" />}
                onClick={() => openConfirmModal('load')}
                disabled={isOperating}
              >
                加载
              </Button>
            )}
          </div>
        </CardFooter>
      </Card>

      {/* 确认对话框 */}
      <Modal
        isOpen={showConfirmModal}
        onClose={() => {
          setShowConfirmModal(false)
          setConfirmAction(null)
        }}
        title="确认操作"
        size="sm"
        footer={
          <>
            <Button
              variant="ghost"
              onClick={() => {
                setShowConfirmModal(false)
                setConfirmAction(null)
              }}
            >
              取消
            </Button>
            <Button
              variant="primary"
              loading={isOperating}
              onClick={handleAction}
            >
              确认
            </Button>
          </>
        }
      >
        <p className="text-[var(--color-text-primary)]">{getConfirmMessage()}</p>
      </Modal>
    </>
  )
}

/**
 * 插件列表组件
 */
export const PluginList: React.FC<PluginListProps> = ({
  plugins,
  isLoading,
  onReload,
  onUnload,
  onLoad,
}) => {
  if (isLoading) {
    return (
      <div className="flex items-center justify-center py-12">
        <div className="animate-spin rounded-full h-8 w-8 border-b-2 border-[var(--color-primary)]"></div>
      </div>
    )
  }

  if (plugins.length === 0) {
    return (
      <div className="flex flex-col items-center justify-center py-12 text-center">
        <Package className="w-16 h-16 text-[var(--color-text-tertiary)] mb-4" />
        <h3 className="text-lg font-medium text-[var(--color-text-primary)] mb-2">
          暂无插件
        </h3>
        <p className="text-sm text-[var(--color-text-secondary)]">
          当前没有安装任何插件
        </p>
      </div>
    )
  }

  return (
    <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
      {plugins.map((plugin) => (
        <PluginCard
          key={plugin.name}
          plugin={plugin}
          onReload={onReload}
          onUnload={onUnload}
          onLoad={onLoad}
        />
      ))}
    </div>
  )
}
