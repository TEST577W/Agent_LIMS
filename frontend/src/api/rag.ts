import { post, get, del } from './client'
import {
  ApiResponse,
  RetrieveRequest,
  RetrieveResult,
  KnowledgeBase,
  KnowledgeBaseCreateRequest,
  KnowledgeBaseListParams,
  Document,
  DocumentListParams,
  DocumentUploadResult,
} from '../types/api'

function normalizeTimestamp(value: unknown): string {
  if (typeof value === 'number') {
    const timestamp = value < 1_000_000_000_000 ? value * 1000 : value
    return new Date(timestamp).toISOString()
  }

  if (typeof value === 'string' && value.trim()) {
    const asNumber = Number(value)
    if (!Number.isNaN(asNumber)) {
      const timestamp = asNumber < 1_000_000_000_000 ? asNumber * 1000 : asNumber
      return new Date(timestamp).toISOString()
    }

    const parsed = new Date(value)
    if (!Number.isNaN(parsed.getTime())) {
      return parsed.toISOString()
    }
  }

  return new Date().toISOString()
}

function inferFileType(filename: string | undefined): string {
  if (!filename || !filename.includes('.')) {
    return 'application/octet-stream'
  }

  const extension = filename.split('.').pop()?.toLowerCase()
  if (extension === 'pdf') {
    return 'application/pdf'
  }

  return extension ? `application/${extension}` : 'application/octet-stream'
}

function normalizeKnowledgeBase(raw: any): KnowledgeBase {
  return {
    id: raw?.id ?? raw?.kb_id ?? '',
    name: raw?.name ?? '',
    description: raw?.description ?? undefined,
    status: raw?.status ?? 'active',
    documentCount: raw?.documentCount ?? raw?.doc_count ?? 0,
    createdAt: normalizeTimestamp(raw?.createdAt ?? raw?.created_at),
    updatedAt: normalizeTimestamp(raw?.updatedAt ?? raw?.updated_at ?? raw?.createdAt ?? raw?.created_at),
    userId: raw?.userId ?? raw?.user_id ?? raw?.owner_user_id ?? undefined,
    metadata: raw?.metadata ?? undefined,
  }
}

function normalizeDocument(raw: any): Document {
  const filename = raw?.filename ?? raw?.name ?? ''

  return {
    id: raw?.id ?? raw?.doc_id ?? '',
    knowledgeBaseId: raw?.knowledgeBaseId ?? raw?.knowledge_base_id ?? raw?.kb_id ?? '',
    filename,
    fileType: raw?.fileType ?? raw?.file_type ?? inferFileType(filename),
    fileSize: raw?.fileSize ?? raw?.file_size ?? 0,
    status: raw?.status === 'completed' ? 'completed' : raw?.status ?? 'pending',
    chunkCount: raw?.chunkCount ?? raw?.chunk_count ?? undefined,
    createdAt: normalizeTimestamp(raw?.createdAt ?? raw?.created_at),
    updatedAt: normalizeTimestamp(raw?.updatedAt ?? raw?.updated_at ?? raw?.createdAt ?? raw?.created_at),
    error: raw?.error ?? undefined,
    metadata: raw?.metadata ?? undefined,
  }
}

function normalizeUploadResult(raw: any): DocumentUploadResult {
  return {
    documentId: raw?.documentId ?? raw?.doc_id ?? '',
    filename: raw?.filename ?? '',
    status: raw?.status ?? 'pending',
    message: raw?.message ?? undefined,
  }
}

/**
 * RAG API 模块
 */

// ==================== Retrieve API ====================

/**
 * 检索知识库
 */
export async function retrieve(request: RetrieveRequest): Promise<ApiResponse<RetrieveResult>> {
  return post<RetrieveResult>('/api/rag/retrieve', request)
}

// ==================== Knowledge Base API ====================

/**
 * 列出知识库
 */
export async function listKnowledgeBases(params?: KnowledgeBaseListParams): Promise<ApiResponse<KnowledgeBase[]>> {
  const response = await get<any[]>('/api/rag/knowledge-bases', params)
  return {
    ...response,
    data: Array.isArray(response.data) ? response.data.map(normalizeKnowledgeBase) : [],
  }
}

/**
 * 创建知识库
 */
export async function createKnowledgeBase(
  request: KnowledgeBaseCreateRequest
): Promise<ApiResponse<KnowledgeBase>> {
  const response = await post<any>('/api/rag/knowledge-bases', request)
  return {
    ...response,
    data: normalizeKnowledgeBase(response.data),
  }
}

/**
 * 删除知识库
 */
export async function deleteKnowledgeBase(kbId: string): Promise<ApiResponse<void>> {
  return del<void>(`/api/rag/knowledge-bases/${kbId}`)
}

/**
 * 获取知识库详情
 */
export async function getKnowledgeBase(kbId: string): Promise<ApiResponse<KnowledgeBase>> {
  const response = await get<any>(`/api/rag/knowledge-bases/${kbId}`)
  return {
    ...response,
    data: normalizeKnowledgeBase(response.data),
  }
}

// ==================== Document API ====================

/**
 * 列出文档
 */
export async function listDocuments(params: DocumentListParams): Promise<ApiResponse<Document[]>> {
  const { knowledgeBaseId, ...queryParams } = params
  const response = await get<any[]>(`/api/rag/knowledge-bases/${knowledgeBaseId}/documents`, queryParams)
  return {
    ...response,
    data: Array.isArray(response.data) ? response.data.map(normalizeDocument) : [],
  }
}

/**
 * 上传文档
 */
export async function uploadDocument(
  kbId: string,
  file: File,
  onProgress?: (progress: number) => void
): Promise<ApiResponse<DocumentUploadResult>> {
  const formData = new FormData()
  formData.append('file', file)

  const baseURL = import.meta.env.VITE_API_BASE_URL || 'http://localhost:8000'
  const apiKey = import.meta.env.VITE_API_KEY || ''

  return new Promise((resolve, reject) => {
    const xhr = new XMLHttpRequest()

    // 监听上传进度
    if (onProgress) {
      xhr.upload.addEventListener('progress', (event) => {
        if (event.lengthComputable) {
          const progress = Math.round((event.loaded / event.total) * 100)
          onProgress(progress)
        }
      })
    }

    // 监听完成事件
    xhr.addEventListener('load', () => {
      if (xhr.status >= 200 && xhr.status < 300) {
        try {
          const response = JSON.parse(xhr.responseText) as ApiResponse<any>
          resolve({
            ...response,
            data: normalizeUploadResult(response.data),
          })
        } catch (error) {
          reject(new Error('Invalid response format'))
        }
      } else {
        let message = `Upload failed: ${xhr.status} ${xhr.statusText}`
        try {
          const response = JSON.parse(xhr.responseText)
          message = response?.detail ?? response?.message ?? message
        } catch {
          // Ignore invalid error response bodies and keep the default message.
        }
        reject(new Error(message))
      }
    })

    // 监听错误事件
    xhr.addEventListener('error', () => {
      reject(new Error('Upload failed: Network error'))
    })

    // 监听中止事件
    xhr.addEventListener('abort', () => {
      reject(new Error('Upload aborted'))
    })

    // 发送请求
    xhr.open('POST', `${baseURL}/api/rag/knowledge-bases/${kbId}/documents`)
    xhr.setRequestHeader('Accept', 'application/json')
    if (apiKey) {
      xhr.setRequestHeader('X-API-Key', apiKey)
    }
    xhr.send(formData)
  })
}

/**
 * 删除文档
 */
export async function deleteDocument(kbId: string, docId: string): Promise<ApiResponse<void>> {
  return del<void>(`/api/rag/knowledge-bases/${kbId}/documents/${docId}`)
}

/**
 * 获取文档详情
 */
export async function getDocument(kbId: string, docId: string): Promise<ApiResponse<Document>> {
  const response = await get<any>(`/api/rag/knowledge-bases/${kbId}/documents/${docId}`)
  return {
    ...response,
    data: normalizeDocument(response.data),
  }
}

/**
 * 重新处理文档
 */
export async function reprocessDocument(kbId: string, docId: string): Promise<ApiResponse<Document>> {
  const response = await post<any>(`/api/rag/knowledge-bases/${kbId}/documents/${docId}/reprocess`)
  return {
    ...response,
    data: normalizeDocument(response.data),
  }
}

/**
 * RAG API 对象（便于统一调用）
 */
export const ragApi = {
  // Retrieve
  retrieve,

  // Knowledge Base
  listKnowledgeBases,
  createKnowledgeBase,
  deleteKnowledgeBase,
  getKnowledgeBase,

  // Document
  listDocuments,
  uploadDocument,
  deleteDocument,
  getDocument,
  reprocessDocument,
}

export default ragApi
