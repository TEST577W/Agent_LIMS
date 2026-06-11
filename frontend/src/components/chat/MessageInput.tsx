import React, { useState, useRef, useEffect, useCallback } from 'react'
import { Send, Image, X } from 'lucide-react'
import { Button } from '../ui/Button'

export interface MessageInputProps {
  onSend: (message: string, attachments?: File[]) => void
  onCancel?: () => void
  placeholder?: string
  disabled?: boolean
  loading?: boolean
  maxLength?: number
  showCharCount?: boolean
  allowImages?: boolean
  className?: string
}

export const MessageInput: React.FC<MessageInputProps> = ({
  onSend,
  placeholder = '输入消息... (Shift+Enter 换行，Enter 发送)',
  disabled = false,
  loading = false,
  maxLength = 4000,
  showCharCount = true,
  allowImages = false,
  className = '',
}) => {
  const [message, setMessage] = useState('')
  const [attachments, setAttachments] = useState<File[]>([])
  const textareaRef = useRef<HTMLTextAreaElement>(null)
  const fileInputRef = useRef<HTMLInputElement>(null)

  // 自动调整 textarea 高度
  useEffect(() => {
    const textarea = textareaRef.current
    if (!textarea) return

    textarea.style.height = 'auto'
    const newHeight = Math.min(textarea.scrollHeight, 200)
    textarea.style.height = `${newHeight}px`
  }, [message])

  // 处理发送
  const handleSend = useCallback(() => {
    const trimmedMessage = message.trim()
    if (!trimmedMessage || disabled || loading) return

    onSend(trimmedMessage, attachments)
    setMessage('')
    setAttachments([])
    
    // 重置 textarea 高度
    if (textareaRef.current) {
      textareaRef.current.style.height = 'auto'
    }
  }, [message, attachments, disabled, loading, onSend])

  // 处理键盘事件
  const handleKeyDown = useCallback(
    (e: React.KeyboardEvent<HTMLTextAreaElement>) => {
      if (e.key === 'Enter' && !e.shiftKey) {
        e.preventDefault()
        handleSend()
      }
    },
    [handleSend]
  )

  // 处理粘贴图片
  const handlePaste = useCallback(
    (e: React.ClipboardEvent<HTMLTextAreaElement>) => {
      if (!allowImages) return

      const items = e.clipboardData.items
      const imageFiles: File[] = []

      for (let i = 0; i < items.length; i++) {
        const item = items[i]
        if (item.type.startsWith('image/')) {
          const file = item.getAsFile()
          if (file) {
            imageFiles.push(file)
          }
        }
      }

      if (imageFiles.length > 0) {
        e.preventDefault()
        setAttachments((prev) => [...prev, ...imageFiles])
      }
    },
    [allowImages]
  )

  // 处理文件选择
  const handleFileSelect = useCallback(
    (e: React.ChangeEvent<HTMLInputElement>) => {
      const files = e.target.files
      if (!files) return

      const imageFiles = Array.from(files).filter((file) =>
        file.type.startsWith('image/')
      )

      if (imageFiles.length > 0) {
        setAttachments((prev) => [...prev, ...imageFiles])
      }

      // 重置 input
      if (fileInputRef.current) {
        fileInputRef.current.value = ''
      }
    },
    []
  )

  // 移除附件
  const handleRemoveAttachment = useCallback((index: number) => {
    setAttachments((prev) => prev.filter((_, i) => i !== index))
  }, [])

  const charCount = message.length
  const isOverLimit = charCount > maxLength
  const canSend = message.trim().length > 0 && !disabled && !loading && !isOverLimit

  return (
    <div className={`flex flex-col gap-2 ${className}`}>
      {/* Attachments Preview */}
      {attachments.length > 0 && (
        <div className="flex flex-wrap gap-2 p-2 bg-[var(--color-bg-secondary)] rounded-lg">
          {attachments.map((file, index) => (
            <div
              key={index}
              className="relative group flex items-center gap-2 px-3 py-2 bg-[var(--color-bg-primary)] rounded border border-[var(--color-border-primary)]"
            >
              <Image className="w-4 h-4 text-[var(--color-text-secondary)]" />
              <span className="text-sm text-[var(--color-text-primary)] max-w-[150px] truncate">
                {file.name}
              </span>
              <button
                onClick={() => handleRemoveAttachment(index)}
                className="opacity-0 group-hover:opacity-100 transition-opacity p-1 rounded hover:bg-[var(--color-bg-hover)]"
                aria-label="移除附件"
              >
                <X className="w-3 h-3 text-[var(--color-text-secondary)]" />
              </button>
            </div>
          ))}
        </div>
      )}

      {/* Input Area */}
      <div className="flex items-end gap-2 p-2 bg-[var(--color-bg-secondary)] rounded-xl border border-[var(--color-border-primary)] focus-within:border-[var(--color-border-focus)] transition-colors">
        {/* Image Upload Button */}
        {allowImages && (
          <>
            <button
              onClick={() => fileInputRef.current?.click()}
              disabled={disabled || loading}
              className="flex-shrink-0 p-2 rounded-lg hover:bg-[var(--color-bg-hover)] disabled:opacity-50 disabled:cursor-not-allowed transition-colors"
              aria-label="上传图片"
            >
              <Image className="w-5 h-5 text-[var(--color-text-secondary)]" />
            </button>
            <input
              ref={fileInputRef}
              type="file"
              accept="image/*"
              multiple
              onChange={handleFileSelect}
              className="hidden"
            />
          </>
        )}

        {/* Textarea */}
        <textarea
          ref={textareaRef}
          value={message}
          onChange={(e) => setMessage(e.target.value)}
          onKeyDown={handleKeyDown}
          onPaste={handlePaste}
          placeholder={placeholder}
          disabled={disabled || loading}
          rows={1}
          className="flex-1 resize-none bg-transparent text-[var(--color-text-primary)] placeholder:text-[var(--color-text-tertiary)] focus:outline-none disabled:opacity-50 disabled:cursor-not-allowed min-h-[40px] max-h-[200px] py-2"
        />

        {/* Character Count */}
        {showCharCount && (
          <div
            className={`flex-shrink-0 text-xs px-2 ${
              isOverLimit
                ? 'text-[var(--color-error)]'
                : 'text-[var(--color-text-tertiary)]'
            }`}
          >
            {charCount}/{maxLength}
          </div>
        )}

        {/* Send Button */}
        <Button
          onClick={handleSend}
          disabled={!canSend}
          variant="primary"
          size="sm"
          loading={loading}
          className="flex-shrink-0"
          aria-label="发送消息"
        >
          {!loading && <Send className="w-4 h-4" />}
        </Button>
      </div>
    </div>
  )
}

MessageInput.displayName = 'MessageInput'
