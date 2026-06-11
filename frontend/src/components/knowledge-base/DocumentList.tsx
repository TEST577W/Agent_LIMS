import React from 'react'
import { FileText, Trash2, RefreshCw, Clock, CheckCircle, XCircle, Loader } from 'lucide-react'
import { Document, DocumentStatus } from '../../types/api'
import { Card } from '../ui/Card'
import { Button } from '../ui/Button'
import { Loading } from '../ui/Loading'
import { Badge } from '../ui/Badge'

interface DocumentListProps {
  documents: Document[]
  isLoading: boolean
  onDelete: (docId: string) => void
  onReprocess: (docId: string) => void
}

const getStatusConfig = (status: DocumentStatus) => {
  switch (status) {
    case 'pending':
      return {
        icon: Clock,
        text: '等待处理',
        variant: 'default' as const,
        color: 'text-gray-500',
      }
    case 'processing':
      return {
        icon: Loader,
        text: '处理中',
        variant: 'primary' as const,
        color: 'text-blue-500',
      }
    case 'completed':
      return {
        icon: CheckCircle,
        text: '已完成',
        variant: 'success' as const,
        color: 'text-green-500',
      }
    case 'error':
      return {
        icon: XCircle,
        text: '处理失败',
        variant: 'error' as const,
        color: 'text-red-500',
      }
    default:
      return {
        icon: Clock,
        text: status,
        variant: 'default' as const,
        color: 'text-gray-500',
      }
  }
}

export const DocumentList: React.FC<DocumentListProps> = ({
  documents,
  isLoading,
  onDelete,
  onReprocess,
}) => {
  const formatFileSize = (bytes: number) => {
    if (bytes === 0) return '0 B'
    const k = 1024
    const sizes = ['B', 'KB', 'MB', 'GB']
    const i = Math.floor(Math.log(bytes) / Math.log(k))
    return `${parseFloat((bytes / Math.pow(k, i)).toFixed(2))} ${sizes[i]}`
  }

  const formatDate = (dateString: string) => {
    const date = new Date(dateString)
    return date.toLocaleString('zh-CN', {
      year: 'numeric',
      month: '2-digit',
      day: '2-digit',
      hour: '2-digit',
      minute: '2-digit',
    })
  }

  if (isLoading && documents.length === 0) {
    return (
      <div className="flex items-center justify-center h-64">
        <Loading text="加载文档列表..." />
      </div>
    )
  }

  if (documents.length === 0) {
    return (
      <div className="flex flex-col items-center justify-center h-64 text-center">
        <FileText className="w-12 h-12 text-gray-400 mb-3" />
        <p className="text-gray-500 mb-1">暂无文档</p>
        <p className="text-sm text-gray-400">拖拽或点击上传区域添加文档</p>
      </div>
    )
  }

  return (
    <div className="space-y-2">
      {documents.map((doc) => {
        const statusConfig = getStatusConfig(doc.status)
        const StatusIcon = statusConfig.icon

        return (
          <Card key={doc.id} variant="bordered" padding="sm">
            <div className="flex items-center justify-between">
              <div className="flex items-center gap-3 flex-1 min-w-0">
                <FileText className="w-5 h-5 text-[var(--color-primary)] flex-shrink-0" />
                
                <div className="flex-1 min-w-0">
                  <div className="flex items-center gap-2 mb-1">
                    <h4 className="font-medium text-[var(--color-text-primary)] truncate">
                      {doc.filename}
                    </h4>
                    <Badge variant={statusConfig.variant} size="sm">
                      <StatusIcon className={`w-3 h-3 ${doc.status === 'processing' ? 'animate-spin' : ''}`} />
                      <span className="ml-1">{statusConfig.text}</span>
                    </Badge>
                  </div>
                  
                  <div className="flex items-center gap-3 text-xs text-[var(--color-text-secondary)]">
                    <span>{formatFileSize(doc.fileSize)}</span>
                    <span>•</span>
                    <span>{formatDate(doc.createdAt)}</span>
                    {doc.chunkCount !== undefined && (
                      <>
                        <span>•</span>
                        <span>{doc.chunkCount} 个分块</span>
                      </>
                    )}
                  </div>
                  
                  {doc.error && (
                    <p className="text-xs text-red-500 mt-1 truncate">{doc.error}</p>
                  )}
                </div>
              </div>
              
              <div className="flex items-center gap-1 ml-3 flex-shrink-0">
                {doc.status === 'error' && (
                  <Button
                    variant="ghost"
                    size="sm"
                    leftIcon={<RefreshCw className="w-4 h-4" />}
                    onClick={() => onReprocess(doc.id)}
                  >
                    重新处理
                  </Button>
                )}
                <Button
                  variant="ghost"
                  size="sm"
                  leftIcon={<Trash2 className="w-4 h-4" />}
                  onClick={() => onDelete(doc.id)}
                >
                  删除
                </Button>
              </div>
            </div>
          </Card>
        )
      })}
    </div>
  )
}
