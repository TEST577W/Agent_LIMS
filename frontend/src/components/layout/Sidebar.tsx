import { NavLink } from 'react-router-dom'
import {
  MessageSquare,
  History,
  Wrench,
  Database,
  Puzzle,
  ChevronLeft,
  ChevronRight,
} from 'lucide-react'

interface NavItem {
  path: string
  label: string
  icon: React.ReactNode
}

const navItems: NavItem[] = [
  {
    path: '/chat',
    label: '对话',
    icon: <MessageSquare className="w-5 h-5" />,
  },
  {
    path: '/sessions',
    label: '会话',
    icon: <History className="w-5 h-5" />,
  },
  {
    path: '/tools',
    label: '工具',
    icon: <Wrench className="w-5 h-5" />,
  },
  {
    path: '/knowledge-bases',
    label: '知识库',
    icon: <Database className="w-5 h-5" />,
  },
  {
    path: '/plugins',
    label: '插件',
    icon: <Puzzle className="w-5 h-5" />,
  },
]

interface SidebarProps {
  isCollapsed: boolean
  onToggle: () => void
}

export function Sidebar({ isCollapsed, onToggle }: SidebarProps) {
  return (
    <aside
      className={`bg-white border-r border-gray-200 h-full flex flex-col transition-all duration-300 ${
        isCollapsed ? 'w-16' : 'w-64'
      }`}
    >
      {/* Logo区域 */}
      <div className="h-16 flex items-center justify-between px-4 border-b border-gray-200">
        {!isCollapsed && (
          <h1 className="text-xl font-bold text-primary-600">LIMS</h1>
        )}
        <button
          onClick={onToggle}
          className="p-2 rounded-lg hover:bg-gray-100 text-gray-600 transition-colors"
          aria-label={isCollapsed ? '展开侧边栏' : '折叠侧边栏'}
        >
          {isCollapsed ? (
            <ChevronRight className="w-5 h-5" />
          ) : (
            <ChevronLeft className="w-5 h-5" />
          )}
        </button>
      </div>

      {/* 导航菜单 */}
      <nav className="flex-1 py-4">
        <ul className="space-y-2 px-2">
          {navItems.map((item) => (
            <li key={item.path}>
              <NavLink
                to={item.path}
                className={({ isActive }) =>
                  `flex items-center px-3 py-2.5 rounded-lg transition-colors ${
                    isActive
                      ? 'bg-primary-50 text-primary-600 font-medium'
                      : 'text-gray-700 hover:bg-gray-100'
                  } ${isCollapsed ? 'justify-center' : 'gap-3'}`
                }
                title={isCollapsed ? item.label : undefined}
              >
                {item.icon}
                {!isCollapsed && <span>{item.label}</span>}
              </NavLink>
            </li>
          ))}
        </ul>
      </nav>

      {/* 底部区域 */}
      <div className="p-4 border-t border-gray-200">
        {!isCollapsed && (
          <p className="text-xs text-gray-500 text-center">
            © 2024 LIMS System
          </p>
        )}
      </div>
    </aside>
  )
}
