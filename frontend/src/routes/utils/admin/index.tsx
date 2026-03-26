import { useEffect, useState } from 'react'
import { createFileRoute, Link } from '@tanstack/react-router'
import {
  adminGetCards,
  adminGetSeasons,
  adminGetRatingConfig,
  type AdminSeasonOut,
  type RatingConfigOut,
} from '#/lib/admin-api'
import {
  Layers,
  ShoppingBag,
  BarChart2,
  Calendar,
  Trophy,
  TrendingUp,
  Clock,
  Star,
  Swords,
  Flame,
  Bot,
} from 'lucide-react'

export const Route = createFileRoute('/utils/admin/')({
  component: AdminDashboard,
})

function AdminDashboard() {
  const [cardCount, setCardCount] = useState<number | null>(null)
  const [activeSeason, setActiveSeason] = useState<AdminSeasonOut | null>(null)
  const [ratingConfig, setRatingConfig] = useState<RatingConfigOut | null>(null)
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    async function load() {
      try {
        const [cards, seasons, config] = await Promise.allSettled([
          adminGetCards({ limit: 200 }).then((c) => c.length),
          adminGetSeasons().then((s) => s.find((x) => x.is_active) ?? null),
          adminGetRatingConfig(),
        ])
        if (cards.status === 'fulfilled') setCardCount(cards.value)
        if (seasons.status === 'fulfilled') setActiveSeason(seasons.value)
        if (config.status === 'fulfilled') setRatingConfig(config.value)
      } finally {
        setLoading(false)
      }
    }
    load()
  }, [])

  const seasonEnd = activeSeason ? new Date(activeSeason.end_date) : null
  const daysLeft = seasonEnd
    ? Math.max(0, Math.ceil((seasonEnd.getTime() - Date.now()) / 86400000))
    : null

  const stats = [
    {
      label: 'Всего карточек',
      value: loading ? '...' : String(cardCount ?? '—'),
      icon: Layers,
      color: '#4fb8b2',
      glow: 'rgba(79,184,178,0.15)',
    },
    {
      label: 'Текущий сезон',
      value: activeSeason ? `Сезон ${activeSeason.number}` : '—',
      icon: Calendar,
      color: '#6ec89a',
      glow: 'rgba(110,200,154,0.15)',
    },
    {
      label: 'Дней до конца',
      value: daysLeft !== null ? String(daysLeft) : '—',
      icon: Clock,
      color: '#a78bfa',
      glow: 'rgba(167,139,250,0.15)',
    },
    {
      label: 'K-фактор',
      value: ratingConfig ? String(ratingConfig.k_factor) : '—',
      icon: TrendingUp,
      color: '#FFDD2A',
      glow: 'rgba(255,221,42,0.15)',
    },
  ]

  const quickLinks = [
    {
      to: '/utils/admin/cards',
      label: 'Карточки',
      desc: 'Создание, редактирование и удаление',
      icon: Layers,
      color: '#4fb8b2',
    },
    {
      to: '/utils/admin/shop',
      label: 'Магазин',
      desc: 'Наборы, цены и веса редкостей',
      icon: ShoppingBag,
      color: '#6ec89a',
    },
    {
      to: '/utils/admin/rating',
      label: 'Рейтинг',
      desc: 'Elo, лиги, валюта, растворение',
      icon: BarChart2,
      color: '#FFDD2A',
    },
    {
      to: '/utils/admin/seasons',
      label: 'Сезоны',
      desc: 'Управление игровыми сезонами',
      icon: Calendar,
      color: '#a78bfa',
    },
    {
      to: '/utils/admin/rewards',
      label: 'Путь воина',
      desc: 'Награды по кластерам и рейтингу',
      icon: Trophy,
      color: '#f87171',
    },
    {
      to: '/utils/admin/matchmaking',
      label: 'Матчмейкинг',
      desc: 'Алгоритм подбора игроков (hot-reload)',
      icon: Swords,
      color: '#4fb8b2',
    },
    {
      to: '/utils/admin/dissolve',
      label: 'Распыление',
      desc: 'Цены за растворение карточек по редкости',
      icon: Flame,
      color: '#f97316',
    },
    {
      to: '/utils/admin/bot',
      label: 'Бот',
      desc: 'Winrate бота и переключение ML / Greedy',
      icon: Bot,
      color: '#a78bfa',
    },
  ]

  return (
    <div className="space-y-8 max-w-5xl">
      {/* Header */}
      <div>
        <h1 className="text-2xl font-bold text-white/90 tracking-tight">Дашборд</h1>
        <p className="text-white/40 text-sm mt-1">Общая статистика и быстрые действия</p>
      </div>

      {/* Stats */}
      <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
        {stats.map(({ label, value, icon: Icon, color, glow }) => (
          <div
            key={label}
            className="bg-[#0d1c24] rounded-2xl p-5 border border-white/[0.07] relative overflow-hidden"
            style={{ boxShadow: `0 0 0 1px rgba(255,255,255,0.04), 0 8px 32px rgba(0,0,0,0.4)` }}
          >
            <div
              className="absolute top-0 right-0 w-24 h-24 rounded-full -translate-y-1/2 translate-x-1/2 blur-2xl pointer-events-none"
              style={{ backgroundColor: glow }}
            />
            <div
              className="w-9 h-9 rounded-xl flex items-center justify-center mb-3"
              style={{ backgroundColor: `${color}18` }}
            >
              <Icon className="w-4 h-4" style={{ color }} />
            </div>
            <p className="text-2xl font-bold text-white/90 tabular-nums">{value}</p>
            <p className="text-xs text-white/40 font-medium mt-0.5">{label}</p>
          </div>
        ))}
      </div>

      {/* Active season */}
      {activeSeason && (
        <div className="bg-[#0d1c24] rounded-2xl p-6 border border-white/[0.07] shadow-[0_8px_32px_rgba(0,0,0,0.4)]">
          <div className="flex items-center gap-2 mb-4">
            <Star className="w-4 h-4 text-[#FFDD2A]" />
            <h2 className="font-bold text-white/80 text-sm uppercase tracking-wide">Активный сезон</h2>
            <span className="ml-auto flex items-center gap-1.5 text-xs text-[#4fb8b2] font-semibold">
              <span className="w-1.5 h-1.5 rounded-full bg-[#4fb8b2] animate-pulse" />
              Live
            </span>
          </div>
          <div className="grid grid-cols-2 sm:grid-cols-4 gap-4 text-sm mb-4">
            {[
              ['Название', activeSeason.name],
              ['Номер', String(activeSeason.number)],
              ['Начало', new Date(activeSeason.start_date).toLocaleDateString('ru-RU')],
              ['Конец', new Date(activeSeason.end_date).toLocaleDateString('ru-RU')],
            ].map(([k, v]) => (
              <div key={k}>
                <p className="text-white/35 text-xs font-medium mb-1">{k}</p>
                <p className="font-bold text-white/85">{v}</p>
              </div>
            ))}
          </div>
          <div className="h-1.5 bg-white/[0.06] rounded-full overflow-hidden">
            {seasonEnd && (
              <div
                className="h-full bg-[#FFDD2A] rounded-full transition-all duration-500"
                style={{
                  width: `${Math.min(100, Math.max(0,
                    ((Date.now() - new Date(activeSeason.start_date).getTime()) /
                    (seasonEnd.getTime() - new Date(activeSeason.start_date).getTime())) * 100
                  ))}%`,
                }}
              />
            )}
          </div>
          <p className="text-xs text-white/35 mt-1.5">{daysLeft} дней осталось</p>
        </div>
      )}

      {/* Quick links */}
      <div>
        <h2 className="font-bold text-white/60 text-xs uppercase tracking-wide mb-4">Разделы</h2>
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-3">
          {quickLinks.map(({ to, label, desc, icon: Icon, color }) => (
            <Link
              key={to}
              to={to}
              className="group bg-[#0d1c24] rounded-2xl p-5 border border-white/[0.07] hover:border-white/[0.13] hover:-translate-y-0.5 transition-all duration-200 shadow-[0_4px_16px_rgba(0,0,0,0.3)]"
            >
              <div
                className="w-9 h-9 rounded-xl flex items-center justify-center mb-3"
                style={{ backgroundColor: `${color}18` }}
              >
                <Icon className="w-4 h-4" style={{ color }} />
              </div>
              <p className="font-bold text-white/85 mb-1">{label}</p>
              <p className="text-xs text-white/35">{desc}</p>
            </Link>
          ))}
        </div>
      </div>
    </div>
  )
}
