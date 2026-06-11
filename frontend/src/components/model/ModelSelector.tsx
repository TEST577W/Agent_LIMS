import React, { useState, useRef, useEffect, useCallback } from 'react'
import { ChevronDown, Check, Sparkles } from 'lucide-react'
import { usePreferenceStore } from '../../stores/preferenceStore'
import {
  AVAILABLE_MODELS,
  getModelById,
  formatContextLength,
  getModelTypeName,
  type ModelInfo,
} from '../../config/models'

export interface ModelSelectorProps {
  className?: string
  disabled?: boolean
  placeholder?: string
}

/**
 * 模型选择组件
 * 提供下拉选择框形式的模型切换功能
 */
export const ModelSelector: React.FC<ModelSelectorProps> = ({
  className = '',
  disabled = false,
  placeholder = '选择模型',
}) => {
  const { selectedModel, setModel } = usePreferenceStore()
  const [isOpen, setIsOpen] = useState(false)
  const [highlightedIndex, setHighlightedIndex] = useState(0)
  const dropdownRef = useRef<HTMLDivElement>(null)
  const listRef = useRef<HTMLDivElement>(null)

  const currentModel = getModelById(selectedModel)
  const models = AVAILABLE_MODELS.filter((m) => !m.deprecated)

  // 关闭下拉菜单
  const closeDropdown = useCallback(() => {
    setIsOpen(false)
    setHighlightedIndex(0)
  }, [])

  // 处理点击外部关闭
  useEffect(() => {
    const handleClickOutside = (event: MouseEvent) => {
      if (dropdownRef.current && !dropdownRef.current.contains(event.target as Node)) {
        closeDropdown()
      }
    }

    if (isOpen) {
      document.addEventListener('mousedown', handleClickOutside)
    }

    return () => {
      document.removeEventListener('mousedown', handleClickOutside)
    }
  }, [isOpen, closeDropdown])

  // 键盘导航
  useEffect(() => {
    if (!isOpen) return

    const handleKeyDown = (e: KeyboardEvent) => {
      switch (e.key) {
        case 'ArrowDown':
          e.preventDefault()
          setHighlightedIndex((prev) => (prev < models.length - 1 ? prev + 1 : prev))
          break
        case 'ArrowUp':
          e.preventDefault()
          setHighlightedIndex((prev) => (prev > 0 ? prev - 1 : prev))
          break
        case 'Enter':
          e.preventDefault()
          if (models[highlightedIndex]) {
            setModel(models[highlightedIndex].id)
            closeDropdown()
          }
          break
        case 'Escape':
          e.preventDefault()
          closeDropdown()
          break
      }
    }

    document.addEventListener('keydown', handleKeyDown)
    return () => document.removeEventListener('keydown', handleKeyDown)
  }, [isOpen, highlightedIndex, models, setModel, closeDropdown])

  // 滚动到高亮项
  useEffect(() => {
    if (listRef.current && isOpen) {
      const highlightedItem = listRef.current.children[highlightedIndex] as HTMLElement
      if (highlightedItem) {
        highlightedItem.scrollIntoView({ block: 'nearest' })
      }
    }
  }, [highlightedIndex, isOpen])

  // 选择模型
  const handleSelectModel = (modelId: string) => {
    setModel(modelId)
    closeDropdown()
  }

  // 切换下拉菜单
  const toggleDropdown = () => {
    if (!disabled) {
      setIsOpen(!isOpen)
    }
  }

  return (
    <div ref={dropdownRef} className={`relative inline-block ${className}`}>
      {/* 选择器按钮 */}
      <button
        type="button"
        disabled={disabled}
        onClick={toggleDropdown}
        className={`
          w-full flex items-center justify-between gap-2
          px-4 py-2.5 rounded-lg border
          bg-[var(--color-bg-primary)]
          text-[var(--color-text-primary)]
          transition-all duration-200
          ${
            disabled
              ? 'opacity-50 cursor-not-allowed border-[var(--color-border-primary)]'
              : 'cursor-pointer hover:border-[var(--color-border-focus)] focus:outline-none focus:ring-2 focus:ring-[var(--color-primary)]/20'
          }
          ${isOpen ? 'border-[var(--color-primary)] ring-2 ring-[var(--color-primary)]/20' : 'border-[var(--color-border-primary)]'}
        `}
      >
        <div className="flex items-center gap-2 min-w-0">
          <Sparkles className="w-4 h-4 text-[var(--color-primary)] flex-shrink-0" />
          <div className="min-w-0 text-left">
            {currentModel ? (
              <div className="flex items-center gap-2">
                <span className="font-medium truncate">{currentModel.name}</span>
                <span className="text-xs text-[var(--color-text-secondary)] hidden sm:inline">
                  {getModelTypeName(currentModel.type)}
                </span>
              </div>
            ) : (
              <span className="text-[var(--color-text-secondary)]">{placeholder}</span>
            )}
          </div>
        </div>
        <ChevronDown
          className={`w-4 h-4 text-[var(--color-text-secondary)] flex-shrink-0 transition-transform duration-200 ${
            isOpen ? 'rotate-180' : ''
          }`}
        />
      </button>

      {/* 下拉菜单 */}
      <div
        className={`
          absolute top-full left-0 right-0 mt-1 z-50
          bg-[var(--color-bg-primary)]
          border border-[var(--color-border-primary)]
          rounded-lg shadow-lg
          overflow-hidden
          transition-all duration-200 origin-top
          ${isOpen ? 'opacity-100 scale-y-100' : 'opacity-0 scale-y-0 pointer-events-none'}
        `}
      >
        <div
          ref={listRef}
          className="max-h-80 overflow-y-auto py-1"
          role="listbox"
          aria-label="模型列表"
        >
          {models.map((model, index) => (
            <ModelOption
              key={model.id}
              model={model}
              isSelected={model.id === selectedModel}
              isHighlighted={index === highlightedIndex}
              onMouseEnter={() => setHighlightedIndex(index)}
              onClick={() => handleSelectModel(model.id)}
            />
          ))}
        </div>
      </div>
    </div>
  )
}

/**
 * 模型选项组件
 */
interface ModelOptionProps {
  model: ModelInfo
  isSelected: boolean
  isHighlighted: boolean
  onMouseEnter: () => void
  onClick: () => void
}

const ModelOption: React.FC<ModelOptionProps> = ({
  model,
  isSelected,
  isHighlighted,
  onMouseEnter,
  onClick,
}) => {
  return (
    <div
      role="option"
      aria-selected={isSelected}
      onMouseEnter={onMouseEnter}
      onClick={onClick}
      className={`
        px-4 py-3 cursor-pointer
        transition-colors duration-150
        ${
          isSelected
            ? 'bg-[var(--color-primary)]/10'
            : isHighlighted
            ? 'bg-[var(--color-bg-hover)]'
            : 'hover:bg-[var(--color-bg-hover)]'
        }
      `}
    >
      <div className="flex items-start gap-3">
        {/* 左侧：模型信息 */}
        <div className="flex-1 min-w-0">
          {/* 模型名称和类型 */}
          <div className="flex items-center gap-2 mb-1">
            <span className="font-medium text-[var(--color-text-primary)]">
              {model.name}
            </span>
            <span className="text-xs px-1.5 py-0.5 rounded bg-[var(--color-bg-tertiary)] text-[var(--color-text-secondary)]">
              {getModelTypeName(model.type)}
            </span>
            {model.beta && (
              <span className="text-xs px-1.5 py-0.5 rounded bg-[var(--color-warning)]/10 text-[var(--color-warning)]">
                Beta
              </span>
            )}
          </div>

          {/* 模型描述 */}
          <p className="text-sm text-[var(--color-text-secondary)] line-clamp-2 mb-1.5">
            {model.description}
          </p>

          {/* 上下文长度 */}
          <div className="flex items-center gap-3 text-xs text-[var(--color-text-tertiary)]">
            <span>上下文: {formatContextLength(model.contextLength)}</span>
            {model.maxTokens && <span>最大输出: {formatContextLength(model.maxTokens)}</span>}
          </div>
        </div>

        {/* 右侧：选中标记 */}
        <div className="flex-shrink-0 w-5 h-5 flex items-center justify-center">
          {isSelected && (
            <Check className="w-4 h-4 text-[var(--color-primary)]" />
          )}
        </div>
      </div>
    </div>
  )
}

export default ModelSelector
