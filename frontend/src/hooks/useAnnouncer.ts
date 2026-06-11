import { useCallback, useRef } from 'react'

/**
 * 屏幕阅读器通知 hook
 * 用于向屏幕阅读器发送通知消息
 */
export function useAnnouncer() {
  const announcerRef = useRef<HTMLDivElement | null>(null)

  // 初始化 announcer 元素
  const initAnnouncer = useCallback(() => {
    if (!announcerRef.current) {
      const announcer = document.createElement('div')
      announcer.setAttribute('aria-live', 'polite')
      announcer.setAttribute('aria-atomic', 'true')
      announcer.className = 'sr-only'
      announcer.style.cssText = `
        position: absolute;
        width: 1px;
        height: 1px;
        padding: 0;
        margin: -1px;
        overflow: hidden;
        clip: rect(0, 0, 0, 0);
        white-space: nowrap;
        border: 0;
      `
      document.body.appendChild(announcer)
      announcerRef.current = announcer
    }
    return announcerRef.current
  }, [])

  // 发送通知
  const announce = useCallback((message: string, priority: 'polite' | 'assertive' = 'polite') => {
    const announcer = initAnnouncer()
    if (announcer) {
      announcer.setAttribute('aria-live', priority)
      // 清空后重新设置，确保屏幕阅读器读取
      announcer.textContent = ''
      setTimeout(() => {
        announcer.textContent = message
      }, 100)
    }
  }, [initAnnouncer])

  // 清理
  const cleanup = useCallback(() => {
    if (announcerRef.current) {
      document.body.removeChild(announcerRef.current)
      announcerRef.current = null
    }
  }, [])

  return { announce, cleanup }
}
