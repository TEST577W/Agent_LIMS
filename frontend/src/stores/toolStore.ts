import { create } from 'zustand'
import { Tool, Plugin } from '../types/api'
import { listTools, listPlugins, reloadPlugin, loadPlugin, unloadPlugin } from '../api/agent'

/**
 * 工具状态管理接口
 */
interface ToolState {
  // 状态
  tools: Tool[]
  plugins: Plugin[]
  enabledTools: string[]
  isLoading: boolean

  // 方法
  loadTools: () => Promise<void>
  loadPlugins: () => Promise<void>
  toggleTool: (toolId: string) => void
  reloadPlugin: (pluginName: string) => Promise<boolean>
  loadPluginByName: (pluginName: string) => Promise<boolean>
  unloadPluginByName: (pluginName: string) => Promise<boolean>
  setEnabledTools: (toolIds: string[]) => void
}

/**
 * 工具状态管理 Store
 */
export const useToolStore = create<ToolState>((set, get) => ({
  // 初始状态
  tools: [],
  plugins: [],
  enabledTools: [],
  isLoading: false,

  // 加载工具列表
  loadTools: async () => {
    set({ isLoading: true })
    try {
      const response = await listTools()
      if (response.success) {
        const tools = response.data
        set({ tools })
        // 如果是首次加载，默认启用所有工具
        if (get().enabledTools.length === 0) {
          set({ enabledTools: tools.map((t) => t.name) })
        }
      }
    } catch (error) {
      console.error('Failed to load tools:', error)
    } finally {
      set({ isLoading: false })
    }
  },

  // 加载插件列表
  loadPlugins: async () => {
    set({ isLoading: true })
    try {
      const response = await listPlugins()
      if (response.success) {
        set({ plugins: response.data })
      }
    } catch (error) {
      console.error('Failed to load plugins:', error)
    } finally {
      set({ isLoading: false })
    }
  },

  // 切换工具启用状态
  toggleTool: (toolId) => {
    set((state) => {
      const isEnabled = state.enabledTools.includes(toolId)
      const newEnabledTools = isEnabled
        ? state.enabledTools.filter((id) => id !== toolId)
        : [...state.enabledTools, toolId]
      return { enabledTools: newEnabledTools }
    })
  },

  // 重载插件
  reloadPlugin: async (pluginName) => {
    set({ isLoading: true })
    try {
      const response = await reloadPlugin(pluginName)
      if (response.success) {
        // 重新加载插件列表
        await get().loadPlugins()
        return true
      }
      return false
    } catch (error) {
      console.error('Failed to reload plugin:', error)
      return false
    } finally {
      set({ isLoading: false })
    }
  },

  // 加载插件
  loadPluginByName: async (pluginName) => {
    set({ isLoading: true })
    try {
      const response = await loadPlugin(pluginName)
      if (response.success) {
        // 重新加载插件列表
        await get().loadPlugins()
        return true
      }
      return false
    } catch (error) {
      console.error('Failed to load plugin:', error)
      return false
    } finally {
      set({ isLoading: false })
    }
  },

  // 卸载插件
  unloadPluginByName: async (pluginName) => {
    set({ isLoading: true })
    try {
      const response = await unloadPlugin(pluginName)
      if (response.success) {
        // 重新加载插件列表
        await get().loadPlugins()
        return true
      }
      return false
    } catch (error) {
      console.error('Failed to unload plugin:', error)
      return false
    } finally {
      set({ isLoading: false })
    }
  },

  // 设置启用的工具列表
  setEnabledTools: (toolIds) => {
    set({ enabledTools: toolIds })
  },
}))

/**
 * 辅助函数：检查工具是否启用
 */
export function isToolEnabled(toolId: string): boolean {
  return useToolStore.getState().enabledTools.includes(toolId)
}

/**
 * 辅助函数：获取所有启用的工具
 */
export function getEnabledTools(): Tool[] {
  const { tools, enabledTools } = useToolStore.getState()
  return tools.filter((tool) => enabledTools.includes(tool.name))
}
