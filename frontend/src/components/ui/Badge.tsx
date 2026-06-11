import { forwardRef, HTMLAttributes } from 'react'

export type BadgeVariant = 'default' | 'primary' | 'success' | 'warning' | 'error' | 'info'
export type BadgeSize = 'sm' | 'md' | 'lg'

export interface BadgeProps extends HTMLAttributes<HTMLSpanElement> {
  variant?: BadgeVariant
  size?: BadgeSize
  dot?: boolean
  outline?: boolean
}

const variantStyles: Record<BadgeVariant, string> = {
  default: 'bg-[var(--color-bg-tertiary)] text-[var(--color-text-primary)]',
  primary: 'bg-[var(--color-primary)]/10 text-[var(--color-primary)]',
  success: 'bg-[var(--color-success)]/10 text-[var(--color-success)]',
  warning: 'bg-[var(--color-warning)]/10 text-[var(--color-warning)]',
  error: 'bg-[var(--color-error)]/10 text-[var(--color-error)]',
  info: 'bg-[var(--color-info)]/10 text-[var(--color-info)]',
}

const outlineVariantStyles: Record<BadgeVariant, string> = {
  default: 'border border-[var(--color-border-primary)] text-[var(--color-text-primary)]',
  primary: 'border border-[var(--color-primary)] text-[var(--color-primary)]',
  success: 'border border-[var(--color-success)] text-[var(--color-success)]',
  warning: 'border border-[var(--color-warning)] text-[var(--color-warning)]',
  error: 'border border-[var(--color-error)] text-[var(--color-error)]',
  info: 'border border-[var(--color-info)] text-[var(--color-info)]',
}

const dotVariantStyles: Record<BadgeVariant, string> = {
  default: 'bg-[var(--color-text-tertiary)]',
  primary: 'bg-[var(--color-primary)]',
  success: 'bg-[var(--color-success)]',
  warning: 'bg-[var(--color-warning)]',
  error: 'bg-[var(--color-error)]',
  info: 'bg-[var(--color-info)]',
}

const sizeStyles: Record<BadgeSize, string> = {
  sm: 'px-2 py-0.5 text-xs',
  md: 'px-2.5 py-1 text-sm',
  lg: 'px-3 py-1.5 text-base',
}

const dotSizeStyles: Record<BadgeSize, string> = {
  sm: 'w-1.5 h-1.5',
  md: 'w-2 h-2',
  lg: 'w-2.5 h-2.5',
}

export const Badge = forwardRef<HTMLSpanElement, BadgeProps>(
  (
    {
      variant = 'default',
      size = 'md',
      dot = false,
      outline = false,
      className = '',
      children,
      ...props
    },
    ref
  ) => {
    if (dot) {
      return (
        <span
          ref={ref}
          className={`
            inline-flex items-center gap-1.5
            ${sizeStyles[size]}
            text-[var(--color-text-primary)]
            ${className}
          `}
          {...props}
        >
          <span
            className={`${dotSizeStyles[size]} rounded-full ${dotVariantStyles[variant]}`}
          />
          {children}
        </span>
      )
    }

    return (
      <span
        ref={ref}
        className={`
          inline-flex items-center justify-center
          rounded-md font-medium
          ${outline ? outlineVariantStyles[variant] : variantStyles[variant]}
          ${sizeStyles[size]}
          ${className}
        `}
        {...props}
      >
        {children}
      </span>
    )
  }
)

Badge.displayName = 'Badge'
