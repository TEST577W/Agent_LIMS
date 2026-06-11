import { useState, useEffect, useRef } from 'react'
import { AlertCircle, CheckCircle2, Database, FileText, Info, Plus, Trash2, Upload, X } from 'lucide-react'
import { useKnowledgeBaseStore } from '../stores/knowledgeBaseStore'
import { KnowledgeBaseList, DocumentList, UploadDocument } from '../components/knowledge-base'
import { Button } from '../components/ui/Button'
import { Modal } from '../components/ui/Modal'
import { Input } from '../components/ui/Input'
import { Loading } from '../components/ui/Loading'
import { createKnowledgeBase, reprocessDocument, uploadDocument as uploadKnowledgeBaseDocument } from '../api/rag'

const MAX_UPLOAD_FILE_SIZE = 50 * 1024 * 1024

type NoticeTone = 'success' | 'warning'

interface PageNotice {
  tone: NoticeTone
  message: string
}

export function KnowledgeBasesPage() {
  const {
    knowledgeBases,
    currentKB,
    documents,
    isLoading,
    uploadProgress,
    loadKnowledgeBases,
    setCurrentKB,
    loadDocuments,
    uploadDocument,
    deleteDocument,
    deleteKnowledgeBase,
  } = useKnowledgeBaseStore()

  const [showCreateModal, setShowCreateModal] = useState(false)
  const [showDeleteKBModal, setShowDeleteKBModal] = useState(false)
  const [showDeleteDocModal, setShowDeleteDocModal] = useState(false)
  const [selectedKBId, setSelectedKBId] = useState<string | null>(null)
  const [selectedDocId, setSelectedDocId] = useState<string | null>(null)
  const [newKBName, setNewKBName] = useState('')
  const [newKBDescription, setNewKBDescription] = useState('')
  const [newKBFile, setNewKBFile] = useState<File | null>(null)
  const [createError, setCreateError] = useState<string | null>(null)
  const [isCreating, setIsCreating] = useState(false)
  const [pageNotice, setPageNotice] = useState<PageNotice | null>(null)
  const createFileInputRef = useRef<HTMLInputElement>(null)

  // 加载知识库列表
  useEffect(() => {
    loadKnowledgeBases()
  }, [loadKnowledgeBases])

  const resetCreateForm = () => {
    setNewKBName('')
    setNewKBDescription('')
    setNewKBFile(null)
    setCreateError(null)
    if (createFileInputRef.current) {
      createFileInputRef.current.value = ''
    }
  }

  const closeCreateModal = () => {
    setShowCreateModal(false)
    resetCreateForm()
  }

  const dismissPageNotice = () => {
    setPageNotice(null)
  }

  const validateCreateFile = (file: File): string | null => {
    const isPdf = file.type === 'application/pdf' || file.name.toLowerCase().endsWith('.pdf')
    if (!isPdf) {
      return '仅支持上传 PDF 文件'
    }

    if (file.size > MAX_UPLOAD_FILE_SIZE) {
      return '文件大小不能超过 50MB'
    }

    return null
  }

  const handleCreateFileChange = (event: React.ChangeEvent<HTMLInputElement>) => {
    const file = event.target.files?.[0]
    if (!file) {
      return
    }

    const validationError = validateCreateFile(file)
    if (validationError) {
      setCreateError(validationError)
      event.target.value = ''
      return
    }

    setCreateError(null)
    setNewKBFile(file)
  }

  // 处理创建知识库
  const handleCreateKB = async () => {
    if (!newKBName.trim()) return

    setIsCreating(true)
    setCreateError(null)
    try {
      const response = await createKnowledgeBase({
        name: newKBName.trim(),
        description: newKBDescription.trim() || undefined,
      })

      if (!response.success) {
        setCreateError('知识库创建失败，请稍后重试')
        return
      }

      const createdKB = response.data
      let uploadWarning: string | null = null

      if (newKBFile) {
        try {
          const uploadResponse = await uploadKnowledgeBaseDocument(createdKB.id, newKBFile)
          if (!uploadResponse.success) {
            uploadWarning = '知识库已创建，但文件上传失败，请在右侧面板重试。'
          }
        } catch (error) {
          uploadWarning = error instanceof Error
            ? `知识库已创建，但文件上传失败：${error.message}`
            : '知识库已创建，但文件上传失败，请在右侧面板重试。'
        }
      }

      closeCreateModal()
      await loadKnowledgeBases()
      setCurrentKB(createdKB)

      if (uploadWarning) {
        setPageNotice({
          tone: 'warning',
          message: uploadWarning,
        })
      } else {
        setPageNotice({
          tone: 'success',
          message: newKBFile
            ? '知识库已创建，初始 PDF 文件已开始导入。'
            : '知识库已创建。',
        })
      }
    } catch (error) {
      setCreateError(error instanceof Error ? error.message : '知识库创建失败，请稍后重试')
      console.error('Failed to create knowledge base:', error)
    } finally {
      setIsCreating(false)
    }
  }

  // 处理删除知识库
  const handleDeleteKB = async () => {
    if (!selectedKBId) return

    try {
      await deleteKnowledgeBase(selectedKBId)
      setShowDeleteKBModal(false)
      setSelectedKBId(null)
    } catch (error) {
      console.error('Failed to delete knowledge base:', error)
    }
  }

  // 处理删除文档
  const handleDeleteDoc = async () => {
    if (!selectedDocId) return

    try {
      await deleteDocument(selectedDocId)
      setShowDeleteDocModal(false)
      setSelectedDocId(null)
    } catch (error) {
      console.error('Failed to delete document:', error)
    }
  }

  // 处理重新处理文档
  const handleReprocessDoc = async (docId: string) => {
    if (!currentKB) return

    try {
      await reprocessDocument(currentKB.id, docId)
      await loadDocuments(currentKB.id)
    } catch (error) {
      console.error('Failed to reprocess document:', error)
    }
  }

  // 处理上传文档
  const handleUpload = async (file: File): Promise<boolean> => {
    return await uploadDocument(file)
  }

  return (
    <div className="flex flex-col h-full">
      {/* 顶部标题栏 */}
      <div className="flex items-center justify-between px-6 py-4 border-b border-[var(--color-border-primary)]">
        <div className="flex items-center gap-3">
          <Database className="w-6 h-6 text-[var(--color-primary)]" />
          <h1 className="text-xl font-semibold text-[var(--color-text-primary)]">
            知识库管理
          </h1>
        </div>
        <Button
          variant="primary"
          leftIcon={<Plus className="w-4 h-4" />}
          onClick={() => setShowCreateModal(true)}
        >
          新建知识库
        </Button>
      </div>

      {/* 主内容区域 */}
      <div className="flex flex-1 overflow-hidden">
        {/* 左侧：知识库列表 */}
        <div className="w-1/3 border-r border-[var(--color-border-primary)] overflow-y-auto p-4">
          <h2 className="text-sm font-medium text-[var(--color-text-secondary)] mb-3">
            知识库列表 ({knowledgeBases.length})
          </h2>
          <KnowledgeBaseList
            knowledgeBases={knowledgeBases}
            currentKB={currentKB}
            isLoading={isLoading}
            onSelect={(kb) => setCurrentKB(kb)}
            onDelete={(kbId) => {
              setSelectedKBId(kbId)
              setShowDeleteKBModal(true)
            }}
          />
        </div>

        {/* 右侧：文档列表 */}
        <div className="flex-1 flex flex-col overflow-hidden">
          {pageNotice && (
            <div className="px-6 pt-4">
              <div
                className={[
                  'flex items-start justify-between gap-3 rounded-lg border px-4 py-3 text-sm',
                  pageNotice.tone === 'success'
                    ? 'border-emerald-200 bg-emerald-50 text-emerald-700'
                    : 'border-amber-200 bg-amber-50 text-amber-700',
                ].join(' ')}
              >
                <div className="flex items-start gap-2">
                  {pageNotice.tone === 'success' ? (
                    <CheckCircle2 className="mt-0.5 h-4 w-4 flex-shrink-0" />
                  ) : (
                    <Info className="mt-0.5 h-4 w-4 flex-shrink-0" />
                  )}
                  <span>{pageNotice.message}</span>
                </div>
                <button
                  type="button"
                  className="rounded p-1 transition-colors hover:bg-black/5"
                  onClick={dismissPageNotice}
                  aria-label="关闭通知"
                >
                  <X className="h-4 w-4" />
                </button>
              </div>
            </div>
          )}

          {currentKB ? (
            <>
              {/* 知识库信息 */}
              <div className="px-6 py-4 border-b border-[var(--color-border-primary)]">
                <h2 className="text-lg font-semibold text-[var(--color-text-primary)] mb-1">
                  {currentKB.name}
                </h2>
                {currentKB.description && (
                  <p className="text-sm text-[var(--color-text-secondary)]">
                    {currentKB.description}
                  </p>
                )}
              </div>

              {/* 上传区域 */}
              <div className="px-6 py-4 border-b border-[var(--color-border-primary)]">
                <h3 className="text-sm font-medium text-[var(--color-text-secondary)] mb-3">
                  上传文档
                </h3>
                <UploadDocument
                  onUpload={handleUpload}
                  uploadProgress={uploadProgress}
                  isUploading={isLoading && uploadProgress > 0}
                />
              </div>

              {/* 文档列表 */}
              <div className="flex-1 overflow-y-auto px-6 py-4">
                <h3 className="text-sm font-medium text-[var(--color-text-secondary)] mb-3">
                  文档列表 ({documents.length})
                </h3>
                <DocumentList
                  documents={documents}
                  isLoading={isLoading}
                  onDelete={(docId) => {
                    setSelectedDocId(docId)
                    setShowDeleteDocModal(true)
                  }}
                  onReprocess={handleReprocessDoc}
                />
              </div>
            </>
          ) : (
            <div className="flex flex-col items-center justify-center h-full text-center">
              <Database className="w-16 h-16 text-gray-400 mb-4" />
              <p className="text-gray-500 mb-2">请选择一个知识库</p>
              <p className="text-sm text-gray-400">
                从左侧列表中选择知识库以查看和管理文档
              </p>
            </div>
          )}
        </div>
      </div>

      {/* 创建知识库对话框 */}
      <Modal
        isOpen={showCreateModal}
        onClose={closeCreateModal}
        title="新建知识库"
        footer={
          <>
            <Button variant="secondary" onClick={closeCreateModal}>
              取消
            </Button>
            <Button
              variant="primary"
              loading={isCreating}
              onClick={handleCreateKB}
              disabled={!newKBName.trim() || isCreating}
            >
              创建
            </Button>
          </>
        }
      >
        <div className="space-y-4">
          <div>
            <label className="block text-sm font-medium text-[var(--color-text-primary)] mb-2">
              知识库名称 <span className="text-red-500">*</span>
            </label>
            <Input
              value={newKBName}
              onChange={(e) => setNewKBName(e.target.value)}
              placeholder="请输入知识库名称"
            />
          </div>
          <div>
            <label className="block text-sm font-medium text-[var(--color-text-primary)] mb-2">
              描述
            </label>
            <textarea
              value={newKBDescription}
              onChange={(e) => setNewKBDescription(e.target.value)}
              placeholder="请输入知识库描述（可选）"
              className="w-full px-3 py-2 rounded-lg border border-[var(--color-border-primary)] bg-[var(--color-bg-primary)] text-[var(--color-text-primary)] placeholder-[var(--color-text-secondary)] focus:outline-none focus:ring-2 focus:ring-[var(--color-primary)] resize-none"
              rows={3}
            />
          </div>
          <div>
            <label className="block text-sm font-medium text-[var(--color-text-primary)] mb-2">
              初始文件
            </label>
            <input
              ref={createFileInputRef}
              type="file"
              accept=".pdf,application/pdf"
              onChange={handleCreateFileChange}
              className="hidden"
              disabled={isCreating}
            />

            <div className="rounded-lg border border-[var(--color-border-primary)] bg-[var(--color-bg-secondary)] p-4">
              {newKBFile ? (
                <div className="flex items-center justify-between gap-3">
                  <div className="flex items-center gap-3 min-w-0">
                    <FileText className="w-5 h-5 text-[var(--color-primary)] flex-shrink-0" />
                    <div className="min-w-0">
                      <p className="text-sm font-medium text-[var(--color-text-primary)] truncate">
                        {newKBFile.name}
                      </p>
                      <p className="text-xs text-[var(--color-text-secondary)]">
                        {(newKBFile.size / 1024 / 1024).toFixed(2)} MB
                      </p>
                    </div>
                  </div>
                  <Button
                    variant="ghost"
                    size="sm"
                    onClick={() => {
                      setNewKBFile(null)
                      setCreateError(null)
                      if (createFileInputRef.current) {
                        createFileInputRef.current.value = ''
                      }
                    }}
                    disabled={isCreating}
                  >
                    <X className="w-4 h-4" />
                  </Button>
                </div>
              ) : (
                <button
                  type="button"
                  className="flex w-full items-center justify-center gap-2 rounded-lg border border-dashed border-[var(--color-border-primary)] px-4 py-6 text-sm text-[var(--color-text-secondary)] transition-colors hover:border-[var(--color-primary)] hover:text-[var(--color-primary)]"
                  onClick={() => createFileInputRef.current?.click()}
                  disabled={isCreating}
                >
                  <Upload className="w-4 h-4" />
                  创建后立即上传 PDF 文件（可选）
                </button>
              )}
            </div>
          </div>

          {createError && (
            <div className="flex items-start gap-2 rounded-lg border border-red-200 bg-red-50 px-3 py-2 text-sm text-red-600">
              <AlertCircle className="w-4 h-4 flex-shrink-0 mt-0.5" />
              <span>{createError}</span>
            </div>
          )}
        </div>
      </Modal>

      {/* 删除知识库确认对话框 */}
      <Modal
        isOpen={showDeleteKBModal}
        onClose={() => setShowDeleteKBModal(false)}
        title="删除知识库"
        footer={
          <>
            <Button variant="secondary" onClick={() => setShowDeleteKBModal(false)}>
              取消
            </Button>
            <Button variant="primary" onClick={handleDeleteKB}>
              确认删除
            </Button>
          </>
        }
      >
        <div className="flex items-start gap-3">
          <Trash2 className="w-5 h-5 text-red-500 flex-shrink-0 mt-0.5" />
          <div>
            <p className="text-[var(--color-text-primary)] mb-2">
              确定要删除该知识库吗？
            </p>
            <p className="text-sm text-[var(--color-text-secondary)]">
              此操作将删除知识库及其所有文档，且无法恢复。
            </p>
          </div>
        </div>
      </Modal>

      {/* 删除文档确认对话框 */}
      <Modal
        isOpen={showDeleteDocModal}
        onClose={() => setShowDeleteDocModal(false)}
        title="删除文档"
        footer={
          <>
            <Button variant="secondary" onClick={() => setShowDeleteDocModal(false)}>
              取消
            </Button>
            <Button variant="primary" onClick={handleDeleteDoc}>
              确认删除
            </Button>
          </>
        }
      >
        <div className="flex items-start gap-3">
          <Trash2 className="w-5 h-5 text-red-500 flex-shrink-0 mt-0.5" />
          <div>
            <p className="text-[var(--color-text-primary)] mb-2">
              确定要删除该文档吗？
            </p>
            <p className="text-sm text-[var(--color-text-secondary)]">
              此操作将删除文档及其向量数据，且无法恢复。
            </p>
          </div>
        </div>
      </Modal>

      {/* 全局加载状态 */}
      {isLoading && uploadProgress === 0 && (
        <Loading fullScreen text="加载中..." />
      )}
    </div>
  )
}
