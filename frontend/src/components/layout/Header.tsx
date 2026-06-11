import { useState } from 'react'
import { useLocation } from 'react-router-dom'
import { Sun, Moon, Settings, User } from 'lucide-react'

// 路由路径到标题的映射
const routeTitles: Record<string, string> = {
  '/chat': '智能对话',
  '/sessions': '会话管理',
  '/tools': '工具配置',
  '/knowledge-bases': '知识库管理',
  '/plugins': '插件管理',
}

export function Header() {
  const location = useLocation()
  const [isDarkMode, setIsDarkMode] = useState(false)

  // 获取当前页面标题
  const pageTitle = routeTitles[location.pathname] || 'LIMS 系统'

  // 切换主题
  const toggleTheme = () => {
    setIsDarkMode(!isDarkMode)
    // TODO: 实现实际的主题切换逻辑
  }

  return (
    <header className="h-16 bg-white border-b border-gray-200 flex items-center justify-between px-6">
      {/* 左侧：页面标题 */}
      <div className="flex items-center">
        <h2 className="text-xl font-semibold text-gray-800">{pageTitle}</h2>
      </div>

      {/* 右侧：操作按钮 */}
      <div className="flex items-center gap-4">
        {/* 主题切换 */}
        <button
          onClick={toggleTheme}
          className="p-2 rounded-lg hover:bg-gray-100 text-gray-600 transition-colors"
          aria-label={isDarkMode ? '切换到亮色模式' : '切换到暗色模式'}
        >
          {isDarkMode ? (
            <Sun className="w-5 h-5" />
          ) : (
            <Moon className="w-5 h-5" />
          )}
        </button>

        {/* 设置按钮 */}
        <button
          className="p-2 rounded-lg hover:bg-gray-100 text-gray-600 transition-colors"
          aria-label="设置"
        >
          <Settings className="w-5 h-5" />
        </button>

        {/* 用户信息 */}
        <div className="flex items-center gap-2 pl-4 border-l border-gray-200">
          <div className="w-8 h-8 rounded-full bg-primary-100 flex items-center justify-center">
            <User className="w-4 h-4 text-primary-600" />
          </div>
          <span className="text-sm font-medium text-gray-700">用户</span>
        </div>
      </div>
    </header>
  )
}
