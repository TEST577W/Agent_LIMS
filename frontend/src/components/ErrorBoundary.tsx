import React, { Component, ErrorInfo, ReactNode } from 'react'
import { AlertCircle, RefreshCw, Home } from 'lucide-react'
import { Button } from './ui/Button'

interface ErrorBoundaryProps {
  children: ReactNode
  fallback?: ReactNode
  onError?: (error: Error, errorInfo: ErrorInfo) => void
}

interface ErrorBoundaryState {
  hasError: boolean
  error: Error | null
  errorInfo: ErrorInfo | null
}

/**
 * 错误边界组件
 * 用于捕获 React 组件树中的 JavaScript 错误
 */
export class ErrorBoundary extends Component<ErrorBoundaryProps, ErrorBoundaryState> {
  constructor(props: ErrorBoundaryProps) {
    super(props)
    this.state = {
      hasError: false,
      error: null,
      errorInfo: null,
    }
  }

  static getDerivedStateFromError(error: Error): Partial<ErrorBoundaryState> {
    return { hasError: true, error }
  }

  componentDidCatch(error: Error, errorInfo: ErrorInfo) {
    // 记录错误信息
    this.setState({ errorInfo })
    
    // 调用自定义错误处理函数
    if (this.props.onError) {
      this.props.onError(error, errorInfo)
    }

    // 记录错误到控制台
    console.error('ErrorBoundary caught an error:', error, errorInfo)

    // 在生产环境中，可以将错误发送到错误监控服务
    if (import.meta.env.MODE === 'production') {
      this.logErrorToService(error, errorInfo)
    }
  }

  /**
   * 记录错误到监控服务
   */
  logErrorToService(error: Error, errorInfo: ErrorInfo) {
    // 这里可以集成 Sentry、LogRocket 等错误监控服务
    // 示例：
    // Sentry.captureException(error, { extra: errorInfo })
    console.error('Error logged to service:', {
      error: error.toString(),
      componentStack: errorInfo.componentStack,
      timestamp: new Date().toISOString(),
      userAgent: navigator.userAgent,
      url: window.location.href,
    })
  }

  /**
   * 重新加载页面
   */
  handleReload = () => {
    window.location.reload()
  }

  /**
   * 返回首页
   */
  handleGoHome = () => {
    window.location.href = '/'
  }

  render() {
    const { hasError, error, errorInfo } = this.state
    const { children, fallback } = this.props

    if (hasError) {
      // 如果提供了自定义 fallback，则使用它
      if (fallback) {
        return fallback
      }

      // 默认的错误界面
      return (
        <div className="min-h-screen flex items-center justify-center bg-gray-50 dark:bg-gray-900 p-4">
          <div className="max-w-lg w-full bg-white dark:bg-gray-800 rounded-lg shadow-lg p-6">
            {/* 错误图标 */}
            <div className="flex items-center justify-center w-16 h-16 mx-auto mb-4 bg-red-100 dark:bg-red-900/20 rounded-full">
              <AlertCircle className="w-8 h-8 text-red-600 dark:text-red-400" />
            </div>

            {/* 错误标题 */}
            <h1 className="text-xl font-semibold text-center text-gray-900 dark:text-gray-100 mb-2">
              出错了
            </h1>

            {/* 错误描述 */}
            <p className="text-center text-gray-600 dark:text-gray-400 mb-6">
              应用程序遇到了一个错误。请尝试刷新页面或返回首页。
            </p>

            {/* 错误详情（开发环境） */}
            {import.meta.env.MODE !== 'production' && error && (
              <div className="mb-6 p-4 bg-gray-100 dark:bg-gray-900 rounded-lg overflow-auto max-h-48">
                <p className="text-sm font-mono text-red-600 dark:text-red-400 mb-2">
                  {error.toString()}
                </p>
                {errorInfo?.componentStack && (
                  <pre className="text-xs font-mono text-gray-600 dark:text-gray-400 whitespace-pre-wrap">
                    {errorInfo.componentStack}
                  </pre>
                )}
              </div>
            )}

            {/* 操作按钮 */}
            <div className="flex gap-3 justify-center">
              <Button
                onClick={this.handleReload}
                variant="primary"
                leftIcon={<RefreshCw className="w-4 h-4" />}
              >
                刷新页面
              </Button>
              <Button
                onClick={this.handleGoHome}
                variant="outline"
                leftIcon={<Home className="w-4 h-4" />}
              >
                返回首页
              </Button>
            </div>
          </div>
        </div>
      )
    }

    return children
  }
}

/**
 * 函数式组件的错误边界包装器
 */
export function withErrorBoundary<P extends object>(
  WrappedComponent: React.ComponentType<P>,
  errorBoundaryProps?: Omit<ErrorBoundaryProps, 'children'>
) {
  const WrappedWithBoundary = (props: P) => (
    <ErrorBoundary {...errorBoundaryProps}>
      <WrappedComponent {...props} />
    </ErrorBoundary>
  )

  WrappedWithBoundary.displayName = `withErrorBoundary(${
    WrappedComponent.displayName || WrappedComponent.name || 'Component'
  })`

  return WrappedWithBoundary
}
