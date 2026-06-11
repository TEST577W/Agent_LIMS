import { useCallback } from 'react'

/**
 * 键盘导航 hook
 * 用于处理键盘导航逻辑
 */
export function useKeyboardNavigation(
  items: any[],
  onSelect: (index: number) => void,
  options: {
    enabled?: boolean
    loop?: boolean
    onEscape?: () => void
  } = {}
) {
  const { enabled = true, loop = true, onEscape } = options

  const handleKeyDown = useCallback(
    (e: KeyboardEvent, currentIndex: number) => {
      if (!enabled) return

      let nextIndex = currentIndex

      switch (e.key) {
        case 'ArrowDown':
          e.preventDefault()
          nextIndex = currentIndex + 1
          if (nextIndex >= items.length) {
            nextIndex = loop ? 0 : items.length - 1
          }
          onSelect(nextIndex)
          break

        case 'ArrowUp':
          e.preventDefault()
          nextIndex = currentIndex - 1
          if (nextIndex < 0) {
            nextIndex = loop ? items.length - 1 : 0
          }
          onSelect(nextIndex)
          break

        case 'Home':
          e.preventDefault()
          onSelect(0)
          break

        case 'End':
          e.preventDefault()
          onSelect(items.length - 1)
          break

        case 'Escape':
          if (onEscape) {
            e.preventDefault()
            onEscape()
          }
          break

        case 'Enter':
        case ' ':
          e.preventDefault()
          onSelect(currentIndex)
          break
      }
    },
    [enabled, items.length, loop, onSelect, onEscape]
  )

  return { handleKeyDown }
}

/**
 * Skip to content hook
 * 用于实现跳转到主内容的无障碍功能
 */
export function useSkipToContent(contentId: string = 'main-content') {
  const skipToContent = useCallback(() => {
    const mainContent = document.getElementById(contentId)
    if (mainContent) {
      mainContent.focus()
      mainContent.scrollIntoView({ behavior: 'smooth' })
    }
  }, [contentId])

  return { skipToContent }
}
