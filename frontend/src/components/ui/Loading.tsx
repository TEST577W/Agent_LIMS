import React, { forwardRef, HTMLAttributes } from 'react'
import { Loader2 } from 'lucide-react'

export type LoadingSize = 'sm' | 'md' | 'lg'
export type LoadingVariant = 'spinner' | 'dots' | 'pulse'

export interface LoadingProps extends HTMLAttributes<HTMLDivElement> {
  size?: LoadingSize
  variant?: LoadingVariant
  color?: string
  text?: string
  fullScreen?: boolean
}

const sizeStyles: Record<LoadingSize, string> = {
  sm: 'w-4 h-4',
  md: 'w-6 h-6',
  lg: 'w-8 h-8',
}

const textSizeStyles: Record<LoadingSize, string> = {
  sm: 'text-xs',
  md: 'text-sm',
  lg: 'text-base',
}

export const Loading = forwardRef<HTMLDivElement, LoadingProps>(
  (
    {
      size = 'md',
      variant = 'spinner',
      color,
      text,
      fullScreen = false,
      className = '',
      ...props
    },
    ref
  ) => {
    const colorStyle = color ? { color } : {}
    
    const renderSpinner = () => (
      <Loader2
        className={`${sizeStyles[size]} animate-spin`}
        style={colorStyle}
      />
    )

    const renderDots = () => (
      <div className="flex gap-1" style={colorStyle}>
        {[0, 1, 2].map((i) => (
          <div
            key={i}
            className={`${sizeStyles[size]} rounded-full bg-current animate-pulse`}
            style={{
              animationDelay: `${i * 0.15}s`,
              animationDuration: '0.6s',
            }}
          />
        ))}
      </div>
    )

    const renderPulse = () => (
      <div
        className={`${sizeStyles[size]} rounded-full bg-current animate-pulse`}
        style={colorStyle}
      />
    )

    const renderVariant = () => {
      switch (variant) {
        case 'dots':
          return renderDots()
        case 'pulse':
          return renderPulse()
        default:
          return renderSpinner()
      }
    }

    const content = (
      <div
        ref={ref}
        className={`flex flex-col items-center justify-center gap-2 ${className}`}
        {...props}
      >
        {renderVariant()}
        {text && (
          <span
            className={`${textSizeStyles[size]} text-[var(--color-text-secondary)]`}
            style={colorStyle}
          >
            {text}
          </span>
        )}
      </div>
    )

    if (fullScreen) {
      return (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-[var(--color-bg-primary)]/80 backdrop-blur-sm">
          {content}
        </div>
      )
    }

    return content
  }
)

Loading.displayName = 'Loading'

export interface LoadingOverlayProps {
  isLoading: boolean
  children: React.ReactNode
  text?: string
}

export const LoadingOverlay: React.FC<LoadingOverlayProps> = ({
  isLoading,
  children,
  text,
}) => {
  return (
    <div className="relative">
      {children}
      {isLoading && (
        <div className="absolute inset-0 z-10 flex items-center justify-center bg-[var(--color-bg-primary)]/80 backdrop-blur-sm rounded-lg">
          <Loading text={text} />
        </div>
      )}
    </div>
  )
}
