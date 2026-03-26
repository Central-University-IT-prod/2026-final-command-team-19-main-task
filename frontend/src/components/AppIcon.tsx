import { icons, type IconName } from '#/lib/icons'

interface AppIconProps {
  name: IconName
  className?: string
  alt?: string
  'aria-hidden'?: boolean
}

export function AppIcon({ name, className, alt = '', 'aria-hidden': ariaHidden }: AppIconProps) {
  const src = icons[name]
  return (
    <img
      src={src}
      alt={alt}
      className={className}
      aria-hidden={ariaHidden ?? true}
    />
  )
}
