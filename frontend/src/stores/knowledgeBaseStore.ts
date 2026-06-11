import { create } from 'zustand'
import { KnowledgeBase, Document } from '../types/api'
import {
  listKnowledgeBases,
  deleteKnowledgeBase,
  listDocuments,
  uploadDocument,
  deleteDocument,
} from '../api/rag'

/**
 * 知识库状态管理接口
 */
interface KnowledgeBaseState {
  // 状态
  knowledgeBases: KnowledgeBase[]
  currentKB: KnowledgeBase | null
  documents: Document[]
  isLoading: boolean
  uploadProgress: number

  // 方法
  loadKnowledgeBases: () => Promise<void>
  setCurrentKB: (kb: KnowledgeBase | null) => void
  loadDocuments: (kbId: string) => Promise<void>
  uploadDocument: (file: File) => Promise<boolean>
  deleteDocument: (docId: string) => Promise<void>
  deleteKnowledgeBase: (kbId: string) => Promise<void>
}

/**
 * 知识库状态管理 Store
 */
export const useKnowledgeBaseStore = create<KnowledgeBaseState>((set, get) => ({
  // 初始状态
  knowledgeBases: [],
  currentKB: null,
  documents: [],
  isLoading: false,
  uploadProgress: 0,

  // 加载知识库列表
  loadKnowledgeBases: async () => {
    set({ isLoading: true })
    try {
      const response = await listKnowledgeBases()
      if (response.success) {
        set({ knowledgeBases: response.data })
      }
    } catch (error) {
      console.error('Failed to load knowledge bases:', error)
    } finally {
      set({ isLoading: false })
    }
  },

  // 设置当前知识库
  setCurrentKB: (kb) => {
    set({ currentKB: kb, documents: [] })
    // 如果设置了知识库，自动加载其文档
    if (kb) {
      get().loadDocuments(kb.id)
    }
  },

  // 加载文档列表
  loadDocuments: async (kbId) => {
    set({ isLoading: true })
    try {
      const response = await listDocuments({ knowledgeBaseId: kbId })
      if (response.success) {
        set({ documents: response.data })
      }
    } catch (error) {
      console.error('Failed to load documents:', error)
    } finally {
      set({ isLoading: false })
    }
  },

  // 上传文档
  uploadDocument: async (file) => {
    const { currentKB } = get()
    if (!currentKB) {
      console.error('No knowledge base selected')
      return false
    }

    set({ isLoading: true, uploadProgress: 0 })
    try {
      const response = await uploadDocument(
        currentKB.id,
        file,
        (progress) => {
          set({ uploadProgress: progress })
        }
      )

      if (response.success) {
        // 重新加载文档列表
        await get().loadDocuments(currentKB.id)
        set({ uploadProgress: 100 })
        return true
      }
      return false
    } catch (error) {
      console.error('Failed to upload document:', error)
      return false
    } finally {
      set({ isLoading: false, uploadProgress: 0 })
    }
  },

  // 删除文档
  deleteDocument: async (docId) => {
    const { currentKB } = get()
    if (!currentKB) {
      console.error('No knowledge base selected')
      return
    }

    set({ isLoading: true })
    try {
      const response = await deleteDocument(currentKB.id, docId)
      if (response.success) {
        set((state) => ({
          documents: state.documents.filter((doc) => doc.id !== docId),
        }))
      }
    } catch (error) {
      console.error('Failed to delete document:', error)
    } finally {
      set({ isLoading: false })
    }
  },

  // 删除知识库
  deleteKnowledgeBase: async (kbId) => {
    set({ isLoading: true })
    try {
      const response = await deleteKnowledgeBase(kbId)
      if (response.success) {
        set((state) => {
          const newKnowledgeBases = state.knowledgeBases.filter(
            (kb) => kb.id !== kbId
          )
          const newCurrentKB =
            state.currentKB?.id === kbId ? null : state.currentKB
          return {
            knowledgeBases: newKnowledgeBases,
            currentKB: newCurrentKB,
            documents: newCurrentKB === null ? [] : state.documents,
          }
        })
      }
    } catch (error) {
      console.error('Failed to delete knowledge base:', error)
    } finally {
      set({ isLoading: false })
    }
  },
}))

/**
 * 辅助函数：获取当前知识库的文档数量
 */
export function getDocumentCount(): number {
  return useKnowledgeBaseStore.getState().documents.length
}

/**
 * 辅助函数：检查文档是否正在处理中
 */
export function hasProcessingDocuments(): boolean {
  const { documents } = useKnowledgeBaseStore.getState()
  return documents.some(
    (doc) => doc.status === 'pending' || doc.status === 'processing'
  )
}
