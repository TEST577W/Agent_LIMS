import React, { forwardRef, useState, useRef, useEffect, HTMLAttributes } from 'react'
import { createPortal } from 'react-dom'

export type TooltipPlacement = 'top' | 'bottom' | 'left' | 'right'

export interface TooltipProps extends Omit<HTMLAttributes<HTMLDivElement>, 'content' | 'children'> {
  content: React.ReactNode
  placement?: TooltipPlacement
  delay?: number
  disabled?: boolean
  children: React.ReactElement
}

const placementStyles: Record<TooltipPlacement, string> = {
  top: 'bottom-full left-1/2 -translate-x-1/2 mb-2',
  bottom: 'top-full left-1/2 -translate-x-1/2 mt-2',
  left: 'right-full top-1/2 -translate-y-1/2 mr-2',
  right: 'left-full top-1/2 -translate-y-1/2 ml-2',
}

const arrowStyles: Record<TooltipPlacement, string> = {
  top: 'top-full left-1/2 -translate-x-1/2 border-t-[var(--color-bg-tertiary)] border-l-transparent border-r-transparent border-b-transparent',
  bottom: 'bottom-full left-1/2 -translate-x-1/2 border-b-[var(--color-bg-tertiary)] border-l-transparent border-r-transparent border-t-transparent',
  left: 'left-full top-1/2 -translate-y-1/2 border-l-[var(--color-bg-tertiary)] border-t-transparent border-b-transparent border-r-transparent',
  right: 'right-full top-1/2 -translate-y-1/2 border-r-[var(--color-bg-tertiary)] border-t-transparent border-b-transparent border-l-transparent',
}

export const Tooltip = forwardRef<HTMLDivElement, TooltipProps>(
  (
    {
      content,
      placement = 'top',
      delay = 200,
      disabled = false,
      children,
      className = '',
      ...props
    },
    ref
  ) => {
    const [isVisible, setIsVisible] = useState(false)
    const [position, setPosition] = useState({ x: 0, y: 0 })
    const triggerRef = useRef<HTMLElement>(null)
    const timeoutRef = useRef<ReturnType<typeof setTimeout> | null>(null)

    const showTooltip = () => {
      if (disabled) return
      
      timeoutRef.current = setTimeout(() => {
        setIsVisible(true)
        updatePosition()
      }, delay)
    }

    const hideTooltip = () => {
      if (timeoutRef.current) {
        clearTimeout(timeoutRef.current)
      }
      setIsVisible(false)
    }

    const updatePosition = () => {
      if (!triggerRef.current) return
      
      const rect = triggerRef.current.getBoundingClientRect()
      const newPosition = { x: 0, y: 0 }

      switch (placement) {
        case 'top':
          newPosition.x = rect.left + rect.width / 2
          newPosition.y = rect.top
          break
        case 'bottom':
          newPosition.x = rect.left + rect.width / 2
          newPosition.y = rect.bottom
          break
        case 'left':
          newPosition.x = rect.left
          newPosition.y = rect.top + rect.height / 2
          break
        case 'right':
          newPosition.x = rect.right
          newPosition.y = rect.top + rect.height / 2
          break
      }

      setPosition(newPosition)
    }

    useEffect(() => {
      return () => {
        if (timeoutRef.current) {
          clearTimeout(timeoutRef.current)
        }
      }
    }, [])

    if (disabled) {
      return children
    }

    const trigger = React.cloneElement(children, {
      ref: triggerRef,
      onMouseEnter: (e: React.MouseEvent) => {
        showTooltip()
        children.props.onMouseEnter?.(e)
      },
      onMouseLeave: (e: React.MouseEvent) => {
        hideTooltip()
        children.props.onMouseLeave?.(e)
      },
      onFocus: (e: React.FocusEvent) => {
        showTooltip()
        children.props.onFocus?.(e)
      },
      onBlur: (e: React.FocusEvent) => {
        hideTooltip()
        children.props.onBlur?.(e)
      },
    })

    return (
      <>
        {trigger}
        {isVisible &&
          createPortal(
            <div
              ref={ref}
              className={`
                fixed z-50 px-3 py-1.5
                text-sm text-[var(--color-text-primary)]
                bg-[var(--color-bg-tertiary)]
                rounded-md shadow-[var(--shadow-md)]
                border border-[var(--color-border-primary)]
                animate-fade-in
                pointer-events-none
                whitespace-nowrap
                ${placementStyles[placement]}
                ${className}
              `}
              style={{
                left: position.x,
                top: position.y,
              }}
              {...props}
            >
              {content}
              <div
                className={`
                  absolute w-0 h-0
                  border-4 border-solid
                  ${arrowStyles[placement]}
                `}
              />
            </div>,
            document.body
          )}
      </>
    )
  }
)

Tooltip.displayName = 'Tooltip'
