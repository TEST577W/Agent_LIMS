import React from 'react'
import { Database, FileText, Calendar, Trash2, Eye } from 'lucide-react'
import { KnowledgeBase } from '../../types/api'
import { Card } from '../ui/Card'
import { Button } from '../ui/Button'
import { Loading } from '../ui/Loading'

interface KnowledgeBaseListProps {
  knowledgeBases: KnowledgeBase[]
  currentKB: KnowledgeBase | null
  isLoading: boolean
  onSelect: (kb: KnowledgeBase) => void
  onDelete: (kbId: string) => void
}

export const KnowledgeBaseList: React.FC<KnowledgeBaseListProps> = ({
  knowledgeBases,
  currentKB,
  isLoading,
  onSelect,
  onDelete,
}) => {
  const formatDate = (dateString: string) => {
    const date = new Date(dateString)
    return date.toLocaleDateString('zh-CN', {
      year: 'numeric',
      month: '2-digit',
      day: '2-digit',
    })
  }

  if (isLoading && knowledgeBases.length === 0) {
    return (
      <div className="flex items-center justify-center h-64">
        <Loading text="加载知识库列表..." />
      </div>
    )
  }

  if (knowledgeBases.length === 0) {
    return (
      <div className="flex flex-col items-center justify-center h-64 text-center">
        <Database className="w-12 h-12 text-gray-400 mb-3" />
        <p className="text-gray-500 mb-1">暂无知识库</p>
        <p className="text-sm text-gray-400">点击右上角"新建知识库"按钮创建</p>
      </div>
    )
  }

  return (
    <div className="space-y-3">
      {knowledgeBases.map((kb) => (
        <Card
          key={kb.id}
          variant="bordered"
          padding="md"
          hoverable
          clickable
          className={`cursor-pointer transition-all ${
            currentKB?.id === kb.id
              ? 'border-[var(--color-primary)] bg-[var(--color-primary)]/5'
              : ''
          }`}
          onClick={() => onSelect(kb)}
        >
          <div className="flex items-start justify-between">
            <div className="flex-1 min-w-0">
              <div className="flex items-center gap-2 mb-2">
                <Database className="w-5 h-5 text-[var(--color-primary)] flex-shrink-0" />
                <h3 className="font-semibold text-[var(--color-text-primary)] truncate">
                  {kb.name}
                </h3>
              </div>
              
              {kb.description && (
                <p className="text-sm text-[var(--color-text-secondary)] mb-3 line-clamp-2">
                  {kb.description}
                </p>
              )}
              
              <div className="flex items-center gap-4 text-xs text-[var(--color-text-secondary)]">
                <div className="flex items-center gap-1">
                  <FileText className="w-3.5 h-3.5" />
                  <span>{kb.documentCount} 个文档</span>
                </div>
                <div className="flex items-center gap-1">
                  <Calendar className="w-3.5 h-3.5" />
                  <span>{formatDate(kb.createdAt)}</span>
                </div>
              </div>
            </div>
            
            <div className="flex items-center gap-1 ml-3 flex-shrink-0">
              <Button
                variant="ghost"
                size="sm"
                leftIcon={<Eye className="w-4 h-4" />}
                onClick={(e) => {
                  e.stopPropagation()
                  onSelect(kb)
                }}
              >
                查看
              </Button>
              <Button
                variant="ghost"
                size="sm"
                leftIcon={<Trash2 className="w-4 h-4" />}
                onClick={(e) => {
                  e.stopPropagation()
                  onDelete(kb.id)
                }}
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
