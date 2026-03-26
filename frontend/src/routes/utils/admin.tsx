import { useEffect, useState } from 'react'
import { Outlet, createFileRoute, useNavigate, useRouterState, Link } from '@tanstack/react-router'
import { getAdminToken, clearAdminToken } from '#/lib/admin-api'
import {
  LayoutDashboard,
  Layers,
  ShoppingBag,
  BarChart2,
  Calendar,
  Trophy,
  LogOut,
  Menu,
  Settings,
  ShieldCheck,
  Swords,
  Flame,
  Bot,
} from 'lucide-react'

export const Route = createFileRoute('/utils/admin')({
  component: AdminLayout,
})

const NAV_ITEMS = [
  { to: '/utils/admin/', label: 'Дашборд', icon: LayoutDashboard, exact: true },
  { to: '/utils/admin/cards', label: 'Карточки', icon: Layers },
  { to: '/utils/admin/shop', label: 'Магазин', icon: ShoppingBag },
  { to: '/utils/admin/rating', label: 'Рейтинг', icon: BarChart2 },
  { to: '/utils/admin/seasons', label: 'Сезоны', icon: Calendar },
  { to: '/utils/admin/rewards', label: 'Путь воина', icon: Trophy },
  { to: '/utils/admin/matchmaking', label: 'Матчмейкинг', icon: Swords },
  { to: '/utils/admin/dissolve', label: 'Распыление', icon: Flame },
  { to: '/utils/admin/admins', label: 'Администраторы', icon: ShieldCheck },
  { to: '/utils/admin/bot', label: 'Бот', icon: Bot },
] as const

function AdminLayout() {
  const navigate = useNavigate()
  const pathname = useRouterState({ select: (s) => s.location.pathname })
  const [sidebarOpen, setSidebarOpen] = useState(false)
  const [authChecked, setAuthChecked] = useState(false)

  const isLoginPage = pathname === '/utils/admin/login'

  useEffect(() => {
    if (!isLoginPage && !getAdminToken()) {
      navigate({ to: '/utils/admin/login' })
    } else {
      setAuthChecked(true)
    }
  }, [isLoginPage, navigate])

  if (!authChecked && !isLoginPage) return null
  if (isLoginPage) return <Outlet />

  function handleLogout() {
    clearAdminToken()
    navigate({ to: '/utils/admin/login' })
  }

  return (
    <div className="flex min-h-screen bg-[#070d12]">
      {/* Mobile overlay */}
      {sidebarOpen && (
        <div
          className="fixed inset-0 bg-black/60 z-30 lg:hidden backdrop-blur-sm"
          onClick={() => setSidebarOpen(false)}
        />
      )}

      {/* Sidebar */}
      <aside
        className={[
          'fixed top-0 left-0 h-full z-40 flex flex-col transition-transform duration-300 ease-in-out',
          'w-64 bg-[#050b0f] border-r border-white/[0.06]',
          sidebarOpen ? 'translate-x-0' : '-translate-x-full lg:translate-x-0',
        ].join(' ')}
      >
        {/* Logo */}
        <div className="flex items-center gap-3 px-5 py-5 border-b border-white/[0.06]">
          <div className="w-8 h-8 rounded-lg bg-[#FFDD2A] flex items-center justify-center flex-shrink-0 shadow-[0_0_16px_rgba(255,221,42,0.35)]">
            <Settings className="w-4 h-4 text-black" />
          </div>
          <div>
            <p className="font-bold text-sm text-white/90 leading-tight">Администрирование</p>
            <p className="text-white/35 text-xs">Панель управления</p>
          </div>
        </div>

        {/* Nav */}
        <nav className="flex-1 px-3 py-4 space-y-0.5 overflow-y-auto">
          {NAV_ITEMS.map(({ to, label, icon: Icon, exact }) => {
            const isActive = exact
              ? pathname === to || pathname === '/utils/admin'
              : pathname.startsWith(to)
            return (
              <Link
                key={to}
                to={to}
                onClick={() => setSidebarOpen(false)}
                className={[
                  'flex items-center gap-3 px-3 py-2.5 rounded-xl text-sm font-bold transition-all duration-150',
                  isActive
                    ? 'bg-[#FFDD2A] text-black shadow-[0_4px_16px_rgba(255,221,42,0.3)]'
                    : 'text-white/50 hover:text-white/90 hover:bg-white/[0.05]',
                ].join(' ')}
              >
                <Icon className="w-4 h-4 flex-shrink-0" />
                {label}
              </Link>
            )
          })}
        </nav>

        {/* Logout */}
        <div className="px-3 py-4 border-t border-white/[0.06]">
          <button
            onClick={handleLogout}
            className="flex items-center gap-3 w-full px-3 py-2.5 rounded-xl text-sm font-bold text-white/40 hover:text-white/80 hover:bg-white/[0.05] transition-all duration-150"
          >
            <LogOut className="w-4 h-4 flex-shrink-0" />
            Выйти
          </button>
        </div>
      </aside>

      {/* Main */}
      <div className="flex-1 flex flex-col min-w-0 lg:ml-64">
        {/* Mobile header */}
        <header className="sticky top-0 z-20 flex items-center gap-3 px-4 h-14 bg-[#050b0f] border-b border-white/[0.06] lg:hidden">
          <button
            onClick={() => setSidebarOpen(true)}
            className="p-2 rounded-lg hover:bg-white/[0.05] transition-colors"
          >
            <Menu className="w-5 h-5 text-white/60" />
          </button>
          <span className="font-bold text-white/80">Администрирование</span>
        </header>

        {/* Content */}
        <main className="flex-1 p-4 lg:p-8">
          <Outlet />
        </main>
      </div>
    </div>
  )
}
