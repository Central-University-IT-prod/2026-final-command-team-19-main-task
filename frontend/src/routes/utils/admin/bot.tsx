import { useEffect, useState } from 'react'
import { createFileRoute } from '@tanstack/react-router'
import {
  adminGetBotConfig,
  adminUpdateBotConfig,
  type BotStatPoint,
  type BotStatsOut,
} from '#/lib/admin-api'
import { Bot, TrendingUp, TrendingDown, Minus, Loader2, AlertTriangle, CheckCircle2 } from 'lucide-react'

export const Route = createFileRoute('/utils/admin/bot')({
  component: AdminBotPage,
})

// ── SVG Winrate Chart ───────────────────────────────────────────────────────

function WinrateChart({ data }: { data: BotStatPoint[] }) {
  if (data.length === 0) {
    return (
      <div className="flex items-center justify-center h-48 text-white/30 text-sm">
        Нет данных за последние 30 дней
      </div>
    )
  }

  const W = 600
  const H = 180
  const PAD = { top: 16, right: 16, bottom: 36, left: 40 }
  const chartW = W - PAD.left - PAD.right
  const chartH = H - PAD.top - PAD.bottom

  const maxRate = 1.0
  const points = data.map((d, i) => ({
    x: PAD.left + (data.length === 1 ? chartW / 2 : (i / (data.length - 1)) * chartW),
    y: PAD.top + chartH - d.winrate * chartH,
    d,
  }))

  const linePath = points
    .map((p, i) => `${i === 0 ? 'M' : 'L'} ${p.x.toFixed(1)} ${p.y.toFixed(1)}`)
    .join(' ')

  // Fill area under the line
  const fillPath =
    linePath +
    ` L ${points[points.length - 1].x.toFixed(1)} ${(PAD.top + chartH).toFixed(1)}` +
    ` L ${points[0].x.toFixed(1)} ${(PAD.top + chartH).toFixed(1)} Z`

  // Y-axis gridlines at 0%, 25%, 50%, 75%, 100%
  const yTicks = [0, 0.25, 0.5, 0.75, 1.0]

  // X-axis labels: show at most 6 evenly spaced
  const xLabelIndices: number[] = []
  if (data.length <= 6) {
    data.forEach((_, i) => xLabelIndices.push(i))
  } else {
    const step = Math.floor(data.length / 5)
    for (let i = 0; i < data.length; i += step) xLabelIndices.push(i)
    if (!xLabelIndices.includes(data.length - 1)) xLabelIndices.push(data.length - 1)
  }

  return (
    <svg viewBox={`0 0 ${W} ${H}`} className="w-full" style={{ height: '180px' }}>
      {/* Gridlines */}
      {yTicks.map((t) => {
        const y = PAD.top + chartH - t * chartH
        return (
          <g key={t}>
            <line
              x1={PAD.left}
              y1={y}
              x2={PAD.left + chartW}
              y2={y}
              stroke="rgba(255,255,255,0.06)"
              strokeWidth={1}
            />
            <text
              x={PAD.left - 6}
              y={y + 4}
              textAnchor="end"
              fontSize={10}
              fill="rgba(255,255,255,0.3)"
            >
              {Math.round(t * 100)}%
            </text>
          </g>
        )
      })}

      {/* 50% reference line */}
      <line
        x1={PAD.left}
        y1={PAD.top + chartH * 0.5}
        x2={PAD.left + chartW}
        y2={PAD.top + chartH * 0.5}
        stroke="rgba(255,221,42,0.2)"
        strokeWidth={1}
        strokeDasharray="4 4"
      />

      {/* Fill area */}
      <defs>
        <linearGradient id="wrgrd" x1="0" y1="0" x2="0" y2="1">
          <stop offset="0%" stopColor="#4fb8b2" stopOpacity="0.25" />
          <stop offset="100%" stopColor="#4fb8b2" stopOpacity="0.02" />
        </linearGradient>
      </defs>
      <path d={fillPath} fill="url(#wrgrd)" />

      {/* Line */}
      <path d={linePath} fill="none" stroke="#4fb8b2" strokeWidth={2} strokeLinejoin="round" />

      {/* Dots */}
      {points.map((p) => (
        <circle
          key={p.d.date}
          cx={p.x}
          cy={p.y}
          r={3}
          fill="#4fb8b2"
          stroke="#0d1c24"
          strokeWidth={1.5}
        />
      ))}

      {/* X axis labels */}
      {xLabelIndices.map((i) => {
        const p = points[i]
        const label = p.d.date.slice(5) // "MM-DD"
        return (
          <text
            key={p.d.date}
            x={p.x}
            y={H - 4}
            textAnchor="middle"
            fontSize={9}
            fill="rgba(255,255,255,0.3)"
          >
            {label}
          </text>
        )
      })}
    </svg>
  )
}

// ── Toggle ──────────────────────────────────────────────────────────────────

function AlgorithmToggle({
  useML,
  onChange,
  loading,
}: {
  useML: boolean
  onChange: (v: boolean) => void
  loading: boolean
}) {
  return (
    <div className="flex gap-2">
      <button
        onClick={() => onChange(true)}
        disabled={loading}
        className={[
          'flex-1 py-3 px-4 rounded-xl text-sm font-semibold transition-all duration-200 border',
          useML
            ? 'bg-[#4fb8b2]/15 border-[#4fb8b2]/40 text-[#4fb8b2]'
            : 'bg-white/[0.04] border-white/[0.08] text-white/40 hover:text-white/60 hover:bg-white/[0.06]',
        ].join(' ')}
      >
        ML-модель
      </button>
      <button
        onClick={() => onChange(false)}
        disabled={loading}
        className={[
          'flex-1 py-3 px-4 rounded-xl text-sm font-semibold transition-all duration-200 border',
          !useML
            ? 'bg-[#FFDD2A]/15 border-[#FFDD2A]/40 text-[#FFDD2A]'
            : 'bg-white/[0.04] border-white/[0.08] text-white/40 hover:text-white/60 hover:bg-white/[0.06]',
        ].join(' ')}
      >
        Жадный алгоритм
      </button>
    </div>
  )
}

// ── Main page ───────────────────────────────────────────────────────────────

function AdminBotPage() {
  const [data, setData] = useState<BotStatsOut | null>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const [toggling, setToggling] = useState(false)
  const [toggleError, setToggleError] = useState<string | null>(null)
  const [toggleOk, setToggleOk] = useState(false)

  useEffect(() => {
    adminGetBotConfig()
      .then(setData)
      .catch((e) => setError(e instanceof Error ? e.message : 'Ошибка загрузки'))
      .finally(() => setLoading(false))
  }, [])

  async function handleToggle(useML: boolean) {
    if (!data || data.use_ml === useML) return
    setToggling(true)
    setToggleError(null)
    try {
      const updated = await adminUpdateBotConfig(useML)
      setData(updated)
      setToggleOk(true)
      setTimeout(() => setToggleOk(false), 3000)
    } catch (e) {
      setToggleError(e instanceof Error ? e.message : 'Ошибка переключения')
    } finally {
      setToggling(false)
    }
  }

  if (loading) {
    return (
      <div className="flex items-center gap-2 text-white/40 text-sm">
        <Loader2 className="w-4 h-4 animate-spin" />
        Загрузка...
      </div>
    )
  }

  if (error || !data) {
    return (
      <div className="flex items-center gap-2 text-red-400 text-sm">
        <AlertTriangle className="w-4 h-4" />
        {error ?? 'Нет данных'}
      </div>
    )
  }

  const winratePct = Math.round(data.overall_winrate * 100)
  const lastPoint = data.history.length > 0 ? data.history[data.history.length - 1] : null
  const prevPoint = data.history.length > 1 ? data.history[data.history.length - 2] : null
  const trend =
    lastPoint && prevPoint
      ? lastPoint.winrate > prevPoint.winrate
        ? 'up'
        : lastPoint.winrate < prevPoint.winrate
          ? 'down'
          : 'flat'
      : 'flat'

  return (
    <div className="space-y-6 max-w-3xl">
      {/* Header */}
      <div>
        <h1 className="text-2xl font-bold text-white/90 tracking-tight">Бот — мониторинг</h1>
        <p className="text-white/40 text-sm mt-1">
          Статистика побед/поражений и управление алгоритмом
        </p>
      </div>

      {/* Summary cards */}
      <div className="grid grid-cols-2 sm:grid-cols-4 gap-4">
        {[
          {
            label: 'Winrate',
            value: `${winratePct}%`,
            color: winratePct >= 50 ? '#4fb8b2' : '#f87171',
            glow: winratePct >= 50 ? 'rgba(79,184,178,0.15)' : 'rgba(248,113,113,0.15)',
          },
          { label: 'Победы', value: String(data.total_wins), color: '#6ec89a', glow: 'rgba(110,200,154,0.15)' },
          { label: 'Поражения', value: String(data.total_losses), color: '#f87171', glow: 'rgba(248,113,113,0.15)' },
          { label: 'Всего матчей', value: String(data.total_matches), color: '#a78bfa', glow: 'rgba(167,139,250,0.15)' },
        ].map(({ label, value, color, glow }) => (
          <div
            key={label}
            className="bg-[#0d1c24] rounded-2xl p-5 border border-white/[0.07] relative overflow-hidden"
            style={{ boxShadow: '0 0 0 1px rgba(255,255,255,0.04), 0 8px 32px rgba(0,0,0,0.4)' }}
          >
            <div
              className="absolute top-0 right-0 w-20 h-20 rounded-full -translate-y-1/2 translate-x-1/2 blur-2xl pointer-events-none"
              style={{ backgroundColor: glow }}
            />
            <p className="text-2xl font-bold text-white/90 tabular-nums" style={{ color }}>
              {value}
            </p>
            <p className="text-xs text-white/40 font-medium mt-0.5">{label}</p>
          </div>
        ))}
      </div>

      {/* Winrate chart */}
      <div
        className="bg-[#0d1c24] rounded-2xl p-6 border border-white/[0.07]"
        style={{ boxShadow: '0 8px 32px rgba(0,0,0,0.4)' }}
      >
        <div className="flex items-center justify-between mb-4">
          <div className="flex items-center gap-2">
            {trend === 'up' && <TrendingUp className="w-4 h-4 text-[#6ec89a]" />}
            {trend === 'down' && <TrendingDown className="w-4 h-4 text-[#f87171]" />}
            {trend === 'flat' && <Minus className="w-4 h-4 text-white/40" />}
            <h2 className="font-bold text-white/80 text-sm uppercase tracking-wide">
              Winrate — последние 30 дней
            </h2>
          </div>
          {lastPoint && (
            <span className="text-xs text-white/40">
              Последний день: {Math.round(lastPoint.winrate * 100)}% ({lastPoint.total} матч.)
            </span>
          )}
        </div>
        <WinrateChart data={data.history} />
      </div>

      {/* Algorithm toggle */}
      <div
        className="bg-[#0d1c24] rounded-2xl p-6 border border-white/[0.07]"
        style={{ boxShadow: '0 8px 32px rgba(0,0,0,0.4)' }}
      >
        <div className="flex items-center gap-2 mb-1">
          <Bot className="w-4 h-4 text-white/50" />
          <h2 className="font-bold text-white/80 text-sm uppercase tracking-wide">
            Алгоритм бота
          </h2>
          <span
            className={[
              'ml-auto text-xs font-semibold px-2 py-0.5 rounded-full',
              data.use_ml
                ? 'bg-[#4fb8b2]/15 text-[#4fb8b2]'
                : 'bg-[#FFDD2A]/15 text-[#FFDD2A]',
            ].join(' ')}
          >
            {data.use_ml ? 'ML активен' : 'Greedy активен'}
          </span>
        </div>
        <p className="text-white/35 text-xs mb-5">
          Переключение применяется мгновенно и влияет на все новые матчи с ботом.
        </p>
        <AlgorithmToggle useML={data.use_ml} onChange={handleToggle} loading={toggling} />

        {toggleError && (
          <div className="mt-3 flex items-center gap-2 text-red-400 text-sm">
            <AlertTriangle className="w-4 h-4 flex-shrink-0" />
            {toggleError}
          </div>
        )}
        {toggleOk && (
          <div className="mt-3 flex items-center gap-2 text-[#6ec89a] text-sm">
            <CheckCircle2 className="w-4 h-4 flex-shrink-0" />
            Алгоритм успешно переключён
          </div>
        )}
      </div>
    </div>
  )
}
