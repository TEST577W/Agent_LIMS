import { create } from 'zustand'
import { persist } from 'zustand/middleware'
import {
  AVAILABLE_MODELS,
  DEFAULT_MODEL,
  type ModelInfo,
} from '../config/models'

function resolveSelectedModel(modelId: string, models: ModelInfo[]): string {
  return models.some((model) => model.id === modelId) ? modelId : DEFAULT_MODEL
}

/**
 * 模型信息（保持向后兼容）
 */
export interface Model {
  id: string
  name: string
  provider: string
  description?: string
}

/**
 * 主题类型
 */
export type Theme = 'light' | 'dark'

/**
 * 用户偏好状态管理接口
 */
interface PreferenceState {
  // 状态
  selectedModel: string
  theme: Theme
  availableModels: ModelInfo[]

  // 方法
  setModel: (modelId: string) => void
  setTheme: (theme: Theme) => void
  toggleTheme: () => void
  setAvailableModels: (models: ModelInfo[]) => void
  getSelectedModelInfo: () => ModelInfo | undefined
}

/**
 * 用户偏好状态管理 Store
 * 使用 persist 中间件持久化到 localStorage
 */
export const usePreferenceStore = create<PreferenceState>()(
  persist(
    (set, get) => ({
      // 初始状态
      selectedModel: DEFAULT_MODEL,
      theme: 'light',
      availableModels: AVAILABLE_MODELS,

      // 设置选中的模型
      setModel: (modelId) => {
        const availableModels = get().availableModels
        set({ selectedModel: resolveSelectedModel(modelId, availableModels) })
      },

      // 设置主题
      setTheme: (theme) => {
        set({ theme })
        applyTheme(theme)
      },

      // 切换主题
      toggleTheme: () => {
        const newTheme = get().theme === 'light' ? 'dark' : 'light'
        set({ theme: newTheme })
        applyTheme(newTheme)
      },

      // 设置可用模型列表
      setAvailableModels: (models) => {
        const selectedModel = resolveSelectedModel(get().selectedModel, models)
        set({ availableModels: models, selectedModel })
      },

      // 获取当前选中模型的详细信息
      getSelectedModelInfo: () => {
        const { selectedModel, availableModels } = get()
        return availableModels.find((m) => m.id === selectedModel)
      },
    }),
    {
      name: 'preference-storage', // localStorage key
      partialize: (state) => ({
        // 只持久化这些字段
        selectedModel: state.selectedModel,
        theme: state.theme,
      }),
      onRehydrateStorage: () => (state) => {
        // 从 localStorage 恢复后应用主题
        if (state?.theme) {
          applyTheme(state.theme)
        }
        if (state) {
          state.setModel(state.selectedModel)
        }
      },
    }
  )
)

/**
 * 应用主题到 DOM
 */
function applyTheme(theme: Theme) {
  const root = window.document.documentElement
  root.classList.remove('light', 'dark')
  root.classList.add(theme)
  
  // 更新 CSS 变量
  if (theme === 'dark') {
    root.style.setProperty('--color-bg-primary', '#1a1a1a')
    root.style.setProperty('--color-bg-secondary', '#2d2d2d')
    root.style.setProperty('--color-text-primary', '#ffffff')
    root.style.setProperty('--color-text-secondary', '#a0a0a0')
  } else {
    root.style.setProperty('--color-bg-primary', '#ffffff')
    root.style.setProperty('--color-bg-secondary', '#f5f5f5')
    root.style.setProperty('--color-text-primary', '#000000')
    root.style.setProperty('--color-text-secondary', '#666666')
  }
}

/**
 * 初始化主题（在应用启动时调用）
 */
export function initializePreference() {
  const stored = localStorage.getItem('preference-storage')
  if (stored) {
    try {
      const data = JSON.parse(stored)
      if (data.state?.theme) {
        applyTheme(data.state.theme)
        return
      }
    } catch (e) {
      console.error('Failed to parse stored preference:', e)
    }
  }

  // 使用系统偏好
  if (window.matchMedia('(prefers-color-scheme: dark)').matches) {
    applyTheme('dark')
  } else {
    applyTheme('light')
  }
}
