import React from 'react'
import { Square } from 'lucide-react'
import { Button } from '../ui/Button'

export interface StopButtonProps {
  onStop: () => void
  disabled?: boolean
  className?: string
}

export const StopButton: React.FC<StopButtonProps> = ({
  onStop,
  disabled = false,
  className = '',
}) => {
  return (
    <Button
      onClick={onStop}
      disabled={disabled}
      variant="secondary"
      size="sm"
      className={`gap-2 ${className}`}
      aria-label="停止生成"
    >
      <Square className="w-4 h-4" />
      <span>停止生成</span>
    </Button>
  )
}

StopButton.displayName = 'StopButton'
