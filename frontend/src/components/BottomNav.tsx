import { motion } from 'motion/react'
import { Link, useRouterState } from '@tanstack/react-router'
import { AppIcon } from '#/components/AppIcon'
import type { IconName } from '#/lib/icons'

const NAV_ITEMS: { to: string; label: string; icon: IconName }[] = [
  { to: '/', label: 'Играть', icon: 'play' },
  { to: '/collection', label: 'Колода', icon: 'cards' },
  { to: '/store', label: 'Магазин', icon: 'coins' },
  { to: '/profile', label: 'Профиль', icon: 'player' },
]

export default function BottomNav() {
  const pathname = useRouterState({
    select: (state) => state.location.pathname,
  })

  if (pathname === '/game') {
    return null
  }

  return (
    <motion.nav
      className="bottom-nav"
      aria-label="Нижняя навигация"
      initial={{ y: '100%', opacity: 0 }}
      animate={{ y: 0, opacity: 1 }}
      exit={{ y: '100%', opacity: 0 }}
      transition={{ type: 'spring', duration: 0.4, bounce: 0 }}
    >
      <div className="bottom-nav__track">
        {NAV_ITEMS.map(({ to, label, icon }) => (
          <Link
            key={to}
            to={to}
            className="bottom-nav__link"
            activeOptions={{ exact: true }}
            activeProps={{ className: 'bottom-nav__link is-active' }}
          >
            <AppIcon name={icon} className="bottom-nav__icon size-[1.1rem] object-contain" aria-hidden />
            <span>{label}</span>
          </Link>
        ))}
      </div>
    </motion.nav>
  )
}
