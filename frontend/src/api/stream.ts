import { StreamEvent } from '../types/api'

/**
 * 流式响应配置
 */
export interface StreamConfig {
  url: string
  method?: 'GET' | 'POST'
  body?: any
  headers?: Record<string, string>
  onMessage?: (data: string) => void
  onError?: (error: string) => void
  onComplete?: () => void
  onEvent?: (event: StreamEvent) => void
}

/**
 * 流式响应处理器
 */
export class StreamHandler {
  private abortController: AbortController | null = null
  private reader: ReadableStreamDefaultReader<Uint8Array> | null = null
  private isActive = false
  private hasCompleted = false

  /**
   * 开始流式请求
   */
  async start(config: StreamConfig): Promise<void> {
    if (this.isActive) {
      throw new Error('Stream is already active')
    }

    this.isActive = true
    this.hasCompleted = false
    this.abortController = new AbortController()

    const baseURL = import.meta.env.VITE_API_BASE_URL || 'http://localhost:8000'
    const apiKey = import.meta.env.VITE_API_KEY || ''

    try {
      const response = await fetch(`${baseURL}${config.url}`, {
        method: config.method || 'POST',
        headers: {
          'Content-Type': 'application/json',
          Accept: 'text/event-stream',
          ...(apiKey && { 'X-API-Key': apiKey }),
          ...config.headers,
        },
        body: config.body ? JSON.stringify(config.body) : undefined,
        signal: this.abortController.signal,
      })

      if (!response.ok) {
        const errorText = await response.text()
        throw new Error(`HTTP ${response.status}: ${errorText}`)
      }

      if (!response.body) {
        throw new Error('Response body is null')
      }

      this.reader = response.body.getReader()
      const decoder = new TextDecoder()
      let buffer = ''

      while (this.isActive) {
        const { done, value } = await this.reader.read()

        if (done) {
          // 处理剩余的 buffer
          if (buffer.trim()) {
            this.processBuffer(buffer, config)
          }
          break
        }

        buffer += decoder.decode(value, { stream: true })
        buffer = this.processBuffer(buffer, config)
      }

      if (!this.hasCompleted) {
        this.notifyComplete(config)
      }
    } catch (error: any) {
      if (error.name === 'AbortError') {
        // 请求被取消，不触发错误回调
        console.log('Stream aborted')
      } else {
        const errorMessage = error.message || 'Stream error'
        config.onError?.(errorMessage)
        config.onEvent?.({ type: 'error', error: errorMessage })
      }
    } finally {
      this.cleanup()
    }
  }

  /**
   * 处理 buffer 中的 SSE 数据
   * 返回未处理的剩余 buffer
   */
  private processBuffer(buffer: string, config: StreamConfig): string {
    const lines = buffer.split('\n')
    let remaining = ''

    for (let i = 0; i < lines.length; i++) {
      const line = lines[i].trim()

      // 最后一行可能不完整，保存到 remaining
      if (i === lines.length - 1 && !buffer.endsWith('\n')) {
        remaining = lines[i]
        continue
      }

      if (!line) {
        continue
      }

      // SSE 格式：data: {...}
      if (line.startsWith('data: ')) {
        const data = line.slice(6)

        // 检查是否是结束标记
        if (data === '[DONE]') {
          this.notifyComplete(config)
          continue
        }

        try {
          // 尝试解析 JSON
          const parsed = JSON.parse(data)
          const messageData = typeof parsed === 'string' ? parsed : JSON.stringify(parsed)

          config.onMessage?.(messageData)
          config.onEvent?.({ type: 'message', data: messageData })
        } catch {
          // 不是 JSON，直接传递原始数据
          config.onMessage?.(data)
          config.onEvent?.({ type: 'message', data })
        }
      } else if (line.startsWith('event: ')) {
        // SSE event 类型，暂时忽略
        continue
      } else if (line.startsWith('id: ')) {
        // SSE id，暂时忽略
        continue
      } else if (line.startsWith('retry: ')) {
        // SSE retry，暂时忽略
        continue
      } else {
        // 非 SSE 格式，可能是普通文本流
        try {
          const parsed = JSON.parse(line)
          const messageData = typeof parsed === 'string' ? parsed : JSON.stringify(parsed)

          config.onMessage?.(messageData)
          config.onEvent?.({ type: 'message', data: messageData })
        } catch {
          // 不是 JSON，直接传递原始数据
          config.onMessage?.(line)
          config.onEvent?.({ type: 'message', data: line })
        }
      }
    }

    return remaining
  }

  /**
   * 取消流式请求
   */
  cancel(): void {
    if (!this.isActive) {
      return
    }

    this.isActive = false
    this.abortController?.abort()
    this.cleanup()
  }

  /**
   * 清理资源
   */
  private cleanup(): void {
    if (this.reader) {
      this.reader.cancel()
      this.reader = null
    }
    this.abortController = null
    this.isActive = false
  }

  private notifyComplete(config: StreamConfig): void {
    if (this.hasCompleted) {
      return
    }

    this.hasCompleted = true
    config.onComplete?.()
    config.onEvent?.({ type: 'done' })
  }

  /**
   * 检查是否活跃
   */
  get active(): boolean {
    return this.isActive
  }
}

/**
 * 创建流式请求
 */
export function createStream(config: StreamConfig): StreamHandler {
  const handler = new StreamHandler()
  handler.start(config)
  return handler
}

/**
 * 使用 EventSource 的流式请求（用于 GET 请求）
 */
export class EventSourceHandler {
  private eventSource: EventSource | null = null
  private isActive = false

  /**
   * 开始 EventSource 连接
   */
  start(config: StreamConfig): void {
    if (this.isActive) {
      throw new Error('EventSource is already active')
    }

    this.isActive = true

    const baseURL = import.meta.env.VITE_API_BASE_URL || 'http://localhost:8000'
    const apiKey = import.meta.env.VITE_API_KEY || ''

    // EventSource 只支持 GET 请求
    const url = new URL(`${baseURL}${config.url}`)
    if (apiKey) {
      url.searchParams.append('api_key', apiKey)
    }

    this.eventSource = new EventSource(url.toString())

    this.eventSource.onmessage = (event) => {
      config.onMessage?.(event.data)
      config.onEvent?.({ type: 'message', data: event.data })
    }

    this.eventSource.onerror = (error: any) => {
      const errorMessage = error.message || 'EventSource error'
      config.onError?.(errorMessage)
      config.onEvent?.({ type: 'error', error: errorMessage })
      this.cleanup()
    }

    // 监听自定义事件
    if (config.body?.events) {
      for (const eventType of config.body.events) {
        this.eventSource.addEventListener(eventType, (event: any) => {
          config.onMessage?.(event.data)
          config.onEvent?.({ type: 'message', data: event.data })
        })
      }
    }
  }

  /**
   * 关闭 EventSource 连接
   */
  close(): void {
    this.cleanup()
  }

  /**
   * 清理资源
   */
  private cleanup(): void {
    if (this.eventSource) {
      this.eventSource.close()
      this.eventSource = null
    }
    this.isActive = false
  }

  /**
   * 检查是否活跃
   */
  get active(): boolean {
    return this.isActive
  }
}

/**
 * 创建 EventSource 连接
 */
export function createEventSource(config: StreamConfig): EventSourceHandler {
  const handler = new EventSourceHandler()
  handler.start(config)
  return handler
}
