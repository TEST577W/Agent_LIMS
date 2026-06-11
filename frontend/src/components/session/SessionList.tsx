import React from 'react'
import { useNavigate } from 'react-router-dom'
import { History, MessageSquare, Clock, Trash2, Eye } from 'lucide-react'
import { Session } from '../../types/api'
import { Card, Button } from '../ui'

/**
 * 格式化日期时间
 */
function formatDateTime(dateString: string): string {
  const date = new Date(dateString)
  const now = new Date()
  const diff = now.getTime() - date.getTime()
  
  // 小于1分钟
  if (diff < 60 * 1000) {
    return '刚刚'
  }
  
  // 小于1小时
  if (diff < 60 * 60 * 1000) {
    const minutes = Math.floor(diff / (60 * 1000))
    return `${minutes}分钟前`
  }
  
  // 小于24小时
  if (diff < 24 * 60 * 60 * 1000) {
    const hours = Math.floor(diff / (60 * 60 * 1000))
    return `${hours}小时前`
  }
  
  // 小于7天
  if (diff < 7 * 24 * 60 * 60 * 1000) {
    const days = Math.floor(diff / (24 * 60 * 60 * 1000))
    return `${days}天前`
  }
  
  // 其他情况显示具体日期
  return new Intl.DateTimeFormat('zh-CN', {
    year: 'numeric',
    month: '2-digit',
    day: '2-digit',
    hour: '2-digit',
    minute: '2-digit',
  }).format(date)
}

/**
 * 格式化完整日期时间
 */
function formatFullDateTime(dateString: string): string {
  const date = new Date(dateString)
  return new Intl.DateTimeFormat('zh-CN', {
    year: 'numeric',
    month: '2-digit',
    day: '2-digit',
    hour: '2-digit',
    minute: '2-digit',
    second: '2-digit',
  }).format(date)
}

export interface SessionListProps {
  sessions: Session[]
  isLoading: boolean
  onDeleteSession: (id: string) => Promise<void>
  searchQuery?: string
}

export const SessionList: React.FC<SessionListProps> = ({
  sessions,
  isLoading,
  onDeleteSession,
  searchQuery,
}) => {
  const navigate = useNavigate()
  
  // 过滤会话列表
  const filteredSessions = React.useMemo(() => {
    if (!searchQuery) return sessions
    
    const query = searchQuery.toLowerCase()
    return sessions.filter(session => {
      // 搜索会话 ID
      if (session.id.toLowerCase().includes(query)) return true
      
      // 搜索元数据中的标题或内容
      if (session.metadata) {
        const title = session.metadata.title?.toLowerCase()
        const firstMessage = session.metadata.firstMessage?.toLowerCase()
        if (title?.includes(query) || firstMessage?.includes(query)) {
          return true
        }
      }
      
      return false
    })
  }, [sessions, searchQuery])
  
  // 查看会话
  const handleViewSession = (sessionId: string) => {
    navigate(`/chat?sessionId=${sessionId}`)
  }
  
  // 删除会话
  const handleDeleteSession = async (sessionId: string, event: React.MouseEvent) => {
    event.stopPropagation()
    await onDeleteSession(sessionId)
  }
  
  // 获取会话标题
  const getSessionTitle = (session: Session): string => {
    if (session.metadata?.title) {
      return session.metadata.title
    }
    if (session.metadata?.firstMessage) {
      return session.metadata.firstMessage
    }
    return `会话 ${session.id.slice(0, 8)}`
  }
  
  // 空状态
  if (!isLoading && filteredSessions.length === 0) {
    return (
      <div className="flex flex-col items-center justify-center py-16 px-4">
        <History className="w-16 h-16 text-[var(--color-text-tertiary)] mb-4" />
        <h3 className="text-lg font-medium text-[var(--color-text-primary)] mb-2">
          {searchQuery ? '未找到匹配的会话' : '暂无会话记录'}
        </h3>
        <p className="text-sm text-[var(--color-text-secondary)] text-center max-w-md">
          {searchQuery 
            ? '尝试使用其他关键词搜索，或创建新的会话'
            : '开始一个新的对话，您的会话历史将显示在这里'
          }
        </p>
      </div>
    )
  }
  
  return (
    <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
      {filteredSessions.map((session) => (
        <Card
          key={session.id}
          variant="bordered"
          hoverable
          clickable
          className="group"
          onClick={() => handleViewSession(session.id)}
        >
          <div className="p-4">
            {/* 标题 */}
            <div className="flex items-start justify-between gap-2 mb-3">
              <h3 className="text-base font-medium text-[var(--color-text-primary)] line-clamp-2 flex-1">
                {getSessionTitle(session)}
              </h3>
              <span className={`text-xs px-2 py-1 rounded-full flex-shrink-0 ${
                session.status === 'active' 
                  ? 'bg-green-100 text-green-700'
                  : session.status === 'ended'
                  ? 'bg-gray-100 text-gray-700'
                  : 'bg-yellow-100 text-yellow-700'
              }`}>
                {session.status === 'active' ? '活跃' : session.status === 'ended' ? '已结束' : '已过期'}
              </span>
            </div>
            
            {/* 统计信息 */}
            <div className="flex items-center gap-4 text-sm text-[var(--color-text-secondary)] mb-3">
              <div className="flex items-center gap-1">
                <MessageSquare className="w-4 h-4" />
                <span>{session.messageCount || 0} 条消息</span>
              </div>
            </div>
            
            {/* 时间信息 */}
            <div className="flex items-center gap-4 text-xs text-[var(--color-text-tertiary)] mb-4">
              <div className="flex items-center gap-1" title={`创建时间: ${formatFullDateTime(session.createdAt)}`}>
                <Clock className="w-3.5 h-3.5" />
                <span>{formatDateTime(session.createdAt)}</span>
              </div>
              {session.updatedAt !== session.createdAt && (
                <div className="flex items-center gap-1" title={`更新时间: ${formatFullDateTime(session.updatedAt)}`}>
                  <span>更新于 {formatDateTime(session.updatedAt)}</span>
                </div>
              )}
            </div>
            
            {/* 操作按钮 */}
            <div className="flex items-center gap-2 opacity-0 group-hover:opacity-100 transition-opacity">
              <Button
                variant="ghost"
                size="sm"
                leftIcon={<Eye className="w-4 h-4" />}
                onClick={(e) => {
                  e.stopPropagation()
                  handleViewSession(session.id)
                }}
              >
                查看
              </Button>
              <Button
                variant="ghost"
                size="sm"
                leftIcon={<Trash2 className="w-4 h-4" />}
                onClick={(e) => handleDeleteSession(session.id, e)}
                className="text-[var(--color-error)] hover:bg-red-50"
              >
                删除
              </Button>
            </div>
          </div>
        </Card>
      ))}
    </div>
  )
}
