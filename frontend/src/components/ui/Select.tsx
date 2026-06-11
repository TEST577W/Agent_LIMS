import { forwardRef, SelectHTMLAttributes } from 'react'
import { ChevronDown } from 'lucide-react'

export interface SelectOption {
  value: string
  label: string
  disabled?: boolean
}

export interface SelectProps extends Omit<SelectHTMLAttributes<HTMLSelectElement>, 'size'> {
  label?: string
  error?: string
  helperText?: string
  options: SelectOption[]
  size?: 'sm' | 'md' | 'lg'
  containerClassName?: string
  placeholder?: string
}

const sizeStyles = {
  sm: 'px-3 py-1.5 text-sm',
  md: 'px-4 py-2 text-base',
  lg: 'px-5 py-3 text-lg',
}

export const Select = forwardRef<HTMLSelectElement, SelectProps>(
  (
    {
      label,
      error,
      helperText,
      options,
      size = 'md',
      containerClassName = '',
      className = '',
      disabled,
      placeholder,
      ...props
    },
    ref
  ) => {
    return (
      <div className={`flex flex-col gap-1.5 ${containerClassName}`}>
        {label && (
          <label className="text-sm font-medium text-[var(--color-text-primary)]">
            {label}
          </label>
        )}
        <div className="relative">
          <select
            ref={ref}
            disabled={disabled}
            className={`
              w-full rounded-lg border transition-all duration-200 appearance-none cursor-pointer
              ${sizeStyles[size]}
              pr-10
              ${error
                ? 'border-[var(--color-error)] focus:border-[var(--color-error)]'
                : 'border-[var(--color-border-primary)] focus:border-[var(--color-border-focus)]'
              }
              bg-[var(--color-bg-primary)]
              text-[var(--color-text-primary)]
              ${disabled ? 'opacity-50 cursor-not-allowed bg-[var(--color-bg-secondary)]' : ''}
              focus:outline-none focus:ring-2 focus:ring-[var(--color-primary)]/20
              ${className}
            `}
            {...props}
          >
            {placeholder && (
              <option value="" disabled>
                {placeholder}
              </option>
            )}
            {options.map((option) => (
              <option
                key={option.value}
                value={option.value}
                disabled={option.disabled}
              >
                {option.label}
              </option>
            ))}
          </select>
          <div className="absolute right-3 top-1/2 -translate-y-1/2 pointer-events-none text-[var(--color-text-secondary)]">
            <ChevronDown className="w-4 h-4" />
          </div>
        </div>
        {error && (
          <span className="text-sm text-[var(--color-error)]">{error}</span>
        )}
        {helperText && !error && (
          <span className="text-sm text-[var(--color-text-secondary)]">{helperText}</span>
        )}
      </div>
    )
  }
)

Select.displayName = 'Select'
