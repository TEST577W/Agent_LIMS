import { useState, useEffect } from 'react'
import { useNavigate } from 'react-router-dom'
import { History, Plus, Search, AlertCircle } from 'lucide-react'
import { useSessionStore } from '../stores/sessionStore'
import { SessionList } from '../components/session'
import { Button, Input, Modal, Loading } from '../components/ui'

export function SessionsPage() {
  const navigate = useNavigate()
  const { sessions, isLoading, loadSessions, createSession, deleteSession } = useSessionStore()
  
  const [searchQuery, setSearchQuery] = useState('')
  const [showDeleteConfirm, setShowDeleteConfirm] = useState(false)
  const [sessionToDelete, setSessionToDelete] = useState<string | null>(null)
  const [isDeleting, setIsDeleting] = useState(false)
  const [error, setError] = useState<string | null>(null)
  
  // 加载会话列表
  useEffect(() => {
    loadSessions().catch((err) => {
      console.error('Failed to load sessions:', err)
      setError('加载会话列表失败，请稍后重试')
    })
  }, [loadSessions])
  
  // 创建新会话
  const handleCreateSession = async () => {
    try {
      setError(null)
      const newSession = await createSession()
      if (newSession) {
        navigate(`/chat?sessionId=${newSession.id}`)
      } else {
        setError('创建会话失败，请稍后重试')
      }
    } catch (err) {
      console.error('Failed to create session:', err)
      setError('创建会话失败，请稍后重试')
    }
  }
  
  // 打开删除确认对话框
  const handleDeleteClick = async (sessionId: string) => {
    setSessionToDelete(sessionId)
    setShowDeleteConfirm(true)
  }
  
  // 确认删除会话
  const handleConfirmDelete = async () => {
    if (!sessionToDelete) return
    
    setIsDeleting(true)
    try {
      await deleteSession(sessionToDelete)
      setShowDeleteConfirm(false)
      setSessionToDelete(null)
    } catch (err) {
      console.error('Failed to delete session:', err)
      setError('删除会话失败，请稍后重试')
    } finally {
      setIsDeleting(false)
    }
  }
  
  // 取消删除
  const handleCancelDelete = () => {
    setShowDeleteConfirm(false)
    setSessionToDelete(null)
  }
  
  return (
    <div className="flex flex-col h-full">
      {/* 页面头部 */}
      <div className="flex-shrink-0 border-b border-[var(--color-border-primary)] bg-[var(--color-bg-primary)]">
        <div className="px-6 py-4">
          <div className="flex items-center justify-between mb-4">
            <div className="flex items-center gap-3">
              <History className="w-6 h-6 text-[var(--color-primary)]" />
              <h1 className="text-2xl font-bold text-[var(--color-text-primary)]">会话管理</h1>
            </div>
            <Button
              variant="primary"
              leftIcon={<Plus className="w-4 h-4" />}
              onClick={handleCreateSession}
              loading={isLoading}
            >
              新建会话
            </Button>
          </div>
          
          {/* 搜索框 */}
          <div className="max-w-md">
            <Input
              placeholder="搜索会话..."
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
              leftIcon={<Search className="w-4 h-4" />}
              clearable
            />
          </div>
        </div>
      </div>
      
      {/* 错误提示 */}
      {error && (
        <div className="flex-shrink-0 px-6 py-3 bg-red-50 border-b border-red-100">
          <div className="flex items-center gap-2 text-red-700">
            <AlertCircle className="w-4 h-4" />
            <span className="text-sm">{error}</span>
            <button
              onClick={() => setError(null)}
              className="ml-auto text-red-700 hover:text-red-900"
            >
              ×
            </button>
          </div>
        </div>
      )}
      
      {/* 会话列表 */}
      <div className="flex-1 overflow-y-auto px-6 py-4">
        {isLoading && sessions.length === 0 ? (
          <div className="flex items-center justify-center h-full">
            <Loading text="加载会话列表..." />
          </div>
        ) : (
          <SessionList
            sessions={sessions}
            isLoading={isLoading}
            onDeleteSession={handleDeleteClick}
            searchQuery={searchQuery}
          />
        )}
      </div>
      
      {/* 删除确认对话框 */}
      <Modal
        isOpen={showDeleteConfirm}
        onClose={handleCancelDelete}
        title="确认删除"
        size="sm"
        footer={
          <>
            <Button variant="outline" onClick={handleCancelDelete}>
              取消
            </Button>
            <Button
              variant="primary"
              onClick={handleConfirmDelete}
              loading={isDeleting}
              className="bg-red-600 hover:bg-red-700"
            >
              确认删除
            </Button>
          </>
        }
      >
        <p className="text-[var(--color-text-primary)]">
          确定要删除这个会话吗？此操作无法撤销。
        </p>
      </Modal>
    </div>
  )
}
