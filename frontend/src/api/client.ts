import axios, { AxiosError, AxiosInstance, AxiosRequestConfig, InternalAxiosRequestConfig } from 'axios'
import axiosRetry from 'axios-retry'
import { ApiError, ApiResponse } from '../types/api'

/**
 * API 客户端配置
 */
export interface ApiClientConfig {
  baseURL?: string
  timeout?: number
  apiKey?: string
  maxRetries?: number
  retryDelay?: number
}

/**
 * 默认配置
 */
const DEFAULT_CONFIG: Required<ApiClientConfig> = {
  baseURL: import.meta.env.VITE_API_BASE_URL || 'http://localhost:8000',
  timeout: 30000, // 30秒
  apiKey: import.meta.env.VITE_API_KEY || '',
  maxRetries: 3,
  retryDelay: 1000,
}

/**
 * 创建 API 错误对象
 */
function createApiError(error: AxiosError): ApiError {
  const statusCode = error.response?.status || 0
  const errorData = error.response?.data as any

  return {
    code: errorData?.code || 'UNKNOWN_ERROR',
    message: errorData?.message || error.message || '请求失败',
    details: errorData?.details,
    statusCode,
  }
}

/**
 * 创建 Axios 客户端实例
 */
function createApiClient(config: Partial<ApiClientConfig> = {}): AxiosInstance {
  const finalConfig = { ...DEFAULT_CONFIG, ...config }

  // 创建 Axios 实例
  const client = axios.create({
    baseURL: finalConfig.baseURL,
    timeout: finalConfig.timeout,
    headers: {
      'Content-Type': 'application/json',
    },
  })

  // 配置重试机制
  axiosRetry(client, {
    retries: finalConfig.maxRetries,
    retryDelay: (retryCount) => {
      return retryCount * finalConfig.retryDelay
    },
    retryCondition: (error: AxiosError) => {
      // 网络错误或 5xx 错误时重试
      return !error.response || (error.response.status >= 500 && error.response.status < 600)
    },
    onRetry: (retryCount, error: AxiosError, requestConfig: AxiosRequestConfig) => {
      console.warn(`API 请求重试 (${retryCount}/${finalConfig.maxRetries}):`, {
        url: requestConfig.url,
        method: requestConfig.method,
        error: error.message,
      })
    },
  })

  // 请求拦截器：添加 API Key
  client.interceptors.request.use(
    (config: InternalAxiosRequestConfig) => {
      // 添加 API Key 到 header
      if (finalConfig.apiKey) {
        config.headers['X-API-Key'] = finalConfig.apiKey
      }

      // 添加时间戳防止缓存
      if (config.method === 'get') {
        config.params = {
          ...config.params,
          _t: Date.now(),
        }
      }

      // 日志记录（开发环境）
      if (import.meta.env.DEV) {
        console.log(`[API Request] ${config.method?.toUpperCase()} ${config.url}`, {
          params: config.params,
          data: config.data,
        })
      }

      return config
    },
    (error: AxiosError) => {
      console.error('[API Request Error]', error)
      return Promise.reject(error)
    }
  )

  // 响应拦截器：统一错误处理
  client.interceptors.response.use(
    (response) => {
      // 日志记录（开发环境）
      if (import.meta.env.DEV) {
        console.log(`[API Response] ${response.config.method?.toUpperCase()} ${response.config.url}`, response.data)
      }

      // 返回响应数据
      return response.data
    },
    (error: AxiosError) => {
      const apiError = createApiError(error)

      // 统一错误处理
      console.error('[API Error]', {
        url: error.config?.url,
        method: error.config?.method,
        status: apiError.statusCode,
        code: apiError.code,
        message: apiError.message,
      })

      // 根据状态码进行特殊处理
      if (apiError.statusCode === 401) {
        // 未授权，可以触发登录流程
        console.warn('API 认证失败，请检查 API Key')
      } else if (apiError.statusCode === 403) {
        // 禁止访问
        console.warn('API 访问被拒绝')
      } else if (apiError.statusCode === 404) {
        // 资源不存在
        console.warn('API 资源不存在')
      } else if ((apiError.statusCode ?? 0) >= 500) {
        // 服务器错误
        console.error('API 服务器错误')
      }

      // 返回标准化的错误对象
      return Promise.reject(apiError)
    }
  )

  return client
}

/**
 * API 客户端实例
 */
export const apiClient = createApiClient()

/**
 * 创建自定义 API 客户端
 */
export function createClient(config: Partial<ApiClientConfig>): AxiosInstance {
  return createApiClient(config)
}

/**
 * GET 请求
 */
export async function get<T = any>(
  url: string,
  params?: Record<string, any>,
  config?: AxiosRequestConfig
): Promise<ApiResponse<T>> {
  return apiClient.get(url, { params, ...config })
}

/**
 * POST 请求
 */
export async function post<T = any>(
  url: string,
  data?: any,
  config?: AxiosRequestConfig
): Promise<ApiResponse<T>> {
  return apiClient.post(url, data, config)
}

/**
 * PUT 请求
 */
export async function put<T = any>(
  url: string,
  data?: any,
  config?: AxiosRequestConfig
): Promise<ApiResponse<T>> {
  return apiClient.put(url, data, config)
}

/**
 * DELETE 请求
 */
export async function del<T = any>(
  url: string,
  config?: AxiosRequestConfig
): Promise<ApiResponse<T>> {
  return apiClient.delete(url, config)
}

/**
 * PATCH 请求
 */
export async function patch<T = any>(
  url: string,
  data?: any,
  config?: AxiosRequestConfig
): Promise<ApiResponse<T>> {
  return apiClient.patch(url, data, config)
}

export default apiClient
