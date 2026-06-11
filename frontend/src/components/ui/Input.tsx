import React, { forwardRef, InputHTMLAttributes, useState, useId } from 'react'
import { X, Eye, EyeOff } from 'lucide-react'

export interface InputProps extends Omit<InputHTMLAttributes<HTMLInputElement>, 'size'> {
  label?: string
  error?: string
  helperText?: string
  leftIcon?: React.ReactNode
  rightIcon?: React.ReactNode
  clearable?: boolean
  size?: 'sm' | 'md' | 'lg'
  containerClassName?: string
}

const sizeStyles = {
  sm: 'px-3 py-1.5 text-sm',
  md: 'px-4 py-2 text-base',
  lg: 'px-5 py-3 text-lg',
}

export const Input = forwardRef<HTMLInputElement, InputProps>(
  (
    {
      label,
      error,
      helperText,
      leftIcon,
      rightIcon,
      clearable = false,
      size = 'md',
      containerClassName = '',
      className = '',
      type = 'text',
      disabled,
      value,
      onChange,
      'aria-label': ariaLabel,
      ...props
    },
    ref
  ) => {
    const [showPassword, setShowPassword] = useState(false)
    const [internalValue, setInternalValue] = useState(value?.toString() || '')
    
    const currentValue = value !== undefined ? value : internalValue
    const isPassword = type === 'password'
    const inputType = isPassword ? (showPassword ? 'text' : 'password') : type
    
    // 生成唯一 ID 用于无障碍
    const generatedId = useId()
    const inputId = props.id || generatedId
    const errorId = `${inputId}-error`
    const helperId = `${inputId}-helper`

    const handleClear = () => {
      if (disabled) return
      
      setInternalValue('')
      if (onChange) {
        const event = {
          target: { value: '' },
        } as React.ChangeEvent<HTMLInputElement>
        onChange(event)
      }
    }

    const handleChange = (e: React.ChangeEvent<HTMLInputElement>) => {
      setInternalValue(e.target.value)
      if (onChange) {
        onChange(e)
      }
    }

    return (
      <div className={`flex flex-col gap-1.5 ${containerClassName}`}>
        {label && (
          <label 
            htmlFor={inputId}
            className="text-sm font-medium text-[var(--color-text-primary)]"
          >
            {label}
          </label>
        )}
        <div className="relative">
          {leftIcon && (
            <div className="absolute left-3 top-1/2 -translate-y-1/2 text-[var(--color-text-secondary)]" aria-hidden="true">
              {leftIcon}
            </div>
          )}
          <input
            ref={ref}
            id={inputId}
            type={inputType}
            value={currentValue}
            onChange={handleChange}
            disabled={disabled}
            className={`
              w-full rounded-lg border transition-all duration-200
              ${sizeStyles[size]}
              ${leftIcon ? 'pl-10' : ''}
              ${(rightIcon || clearable || isPassword) ? 'pr-10' : ''}
              ${error
                ? 'border-[var(--color-error)] focus:border-[var(--color-error)]'
                : 'border-[var(--color-border-primary)] focus:border-[var(--color-border-focus)]'
              }
              bg-[var(--color-bg-primary)]
              text-[var(--color-text-primary)]
              placeholder:text-[var(--color-text-tertiary)]
              ${disabled ? 'opacity-50 cursor-not-allowed bg-[var(--color-bg-secondary)]' : ''}
              focus:outline-none focus:ring-2 focus:ring-[var(--color-primary)]/20
              ${className}
            `}
            aria-label={ariaLabel || label}
            aria-invalid={!!error}
            aria-describedby={error ? errorId : helperText ? helperId : undefined}
            aria-disabled={disabled}
            {...props}
          />
          <div className="absolute right-3 top-1/2 -translate-y-1/2 flex items-center gap-1">
            {isPassword && (
              <button
                type="button"
                onClick={() => setShowPassword(!showPassword)}
                className="text-[var(--color-text-secondary)] hover:text-[var(--color-text-primary)] transition-colors"
                tabIndex={-1}
                aria-label={showPassword ? '隐藏密码' : '显示密码'}
              >
                {showPassword ? <EyeOff className="w-4 h-4" /> : <Eye className="w-4 h-4" />}
              </button>
            )}
            {clearable && currentValue && !disabled && (
              <button
                type="button"
                onClick={handleClear}
                className="text-[var(--color-text-secondary)] hover:text-[var(--color-text-primary)] transition-colors"
                tabIndex={-1}
                aria-label="清除内容"
              >
                <X className="w-4 h-4" />
              </button>
            )}
            {rightIcon && (
              <div className="text-[var(--color-text-secondary)]" aria-hidden="true">
                {rightIcon}
              </div>
            )}
          </div>
        </div>
        {error && (
          <span id={errorId} className="text-sm text-[var(--color-error)]" role="alert">
            {error}
          </span>
        )}
        {helperText && !error && (
          <span id={helperId} className="text-sm text-[var(--color-text-secondary)]">
            {helperText}
          </span>
        )}
      </div>
    )
  }
)

Input.displayName = 'Input'
