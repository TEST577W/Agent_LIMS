import { lazy, Suspense } from 'react'
import { createBrowserRouter, RouterProvider, Navigate } from 'react-router-dom'
import { MainLayout } from './components/layout'
import { Loading } from './components/ui/Loading'
import { ErrorBoundary } from './components/ErrorBoundary'

// 路由懒加载 - 按需加载页面组件
const ChatPage = lazy(() => import('./pages/ChatPage').then(m => ({ default: m.ChatPage })))
const SessionsPage = lazy(() => import('./pages/SessionsPage').then(m => ({ default: m.SessionsPage })))
const ToolsPage = lazy(() => import('./pages/ToolsPage').then(m => ({ default: m.ToolsPage })))
const KnowledgeBasesPage = lazy(() => import('./pages/KnowledgeBasesPage').then(m => ({ default: m.KnowledgeBasesPage })))
const PluginsPage = lazy(() => import('./pages/PluginsPage').then(m => ({ default: m.PluginsPage })))

// 页面加载时的 Loading 组件
function PageLoading() {
  return (
    <div className="flex items-center justify-center h-full">
      <Loading size="lg" />
    </div>
  )
}

// 配置路由
const router = createBrowserRouter([
  {
    path: '/',
    element: <MainLayout />,
    children: [
      {
        index: true,
        element: <Navigate to="/chat" replace />,
      },
      {
        path: 'chat',
        element: (
          <Suspense fallback={<PageLoading />}>
            <ChatPage />
          </Suspense>
        ),
      },
      {
        path: 'sessions',
        element: (
          <Suspense fallback={<PageLoading />}>
            <SessionsPage />
          </Suspense>
        ),
      },
      {
        path: 'tools',
        element: (
          <Suspense fallback={<PageLoading />}>
            <ToolsPage />
          </Suspense>
        ),
      },
      {
        path: 'knowledge-bases',
        element: (
          <Suspense fallback={<PageLoading />}>
            <KnowledgeBasesPage />
          </Suspense>
        ),
      },
      {
        path: 'plugins',
        element: (
          <Suspense fallback={<PageLoading />}>
            <PluginsPage />
          </Suspense>
        ),
      },
    ],
  },
])

function App() {
  return (
    <ErrorBoundary
      onError={(error, errorInfo) => {
        // 可以在这里添加错误上报逻辑
        console.error('Application error:', error, errorInfo)
      }}
    >
      <RouterProvider router={router} />
    </ErrorBoundary>
  )
}

export default App
