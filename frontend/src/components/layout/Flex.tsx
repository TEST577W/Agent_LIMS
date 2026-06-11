import { forwardRef, HTMLAttributes } from 'react'

export type FlexDirection = 'row' | 'col' | 'row-reverse' | 'col-reverse'
export type FlexWrap = 'wrap' | 'nowrap' | 'wrap-reverse'
export type FlexJustify = 'start' | 'end' | 'center' | 'between' | 'around' | 'evenly'
export type FlexAlign = 'start' | 'end' | 'center' | 'baseline' | 'stretch'
export type FlexGap = 'none' | 'xs' | 'sm' | 'md' | 'lg' | 'xl'

export interface FlexProps extends HTMLAttributes<HTMLDivElement> {
  direction?: FlexDirection
  wrap?: FlexWrap
  justify?: FlexJustify
  align?: FlexAlign
  gap?: FlexGap
  inline?: boolean
}

const directionStyles: Record<FlexDirection, string> = {
  row: 'flex-row',
  col: 'flex-col',
  'row-reverse': 'flex-row-reverse',
  'col-reverse': 'flex-col-reverse',
}

const wrapStyles: Record<FlexWrap, string> = {
  wrap: 'flex-wrap',
  nowrap: 'flex-nowrap',
  'wrap-reverse': 'flex-wrap-reverse',
}

const justifyStyles: Record<FlexJustify, string> = {
  start: 'justify-start',
  end: 'justify-end',
  center: 'justify-center',
  between: 'justify-between',
  around: 'justify-around',
  evenly: 'justify-evenly',
}

const alignStyles: Record<FlexAlign, string> = {
  start: 'items-start',
  end: 'items-end',
  center: 'items-center',
  baseline: 'items-baseline',
  stretch: 'items-stretch',
}

const gapStyles: Record<FlexGap, string> = {
  none: 'gap-0',
  xs: 'gap-1',
  sm: 'gap-2',
  md: 'gap-4',
  lg: 'gap-6',
  xl: 'gap-8',
}

export const Flex = forwardRef<HTMLDivElement, FlexProps>(
  (
    {
      direction = 'row',
      wrap = 'nowrap',
      justify = 'start',
      align = 'stretch',
      gap = 'none',
      inline = false,
      className = '',
      children,
      style,
      ...props
    },
    ref
  ) => {
    return (
      <div
        ref={ref}
        className={`
          ${inline ? 'inline-flex' : 'flex'}
          ${directionStyles[direction]}
          ${wrapStyles[wrap]}
          ${justifyStyles[justify]}
          ${alignStyles[align]}
          ${gapStyles[gap]}
          ${className}
        `}
        style={style}
        {...props}
      >
        {children}
      </div>
    )
  }
)

Flex.displayName = 'Flex'
