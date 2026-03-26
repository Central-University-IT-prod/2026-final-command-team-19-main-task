import { useEffect, useMemo, useState } from 'react'
import { createFileRoute, useNavigate } from '@tanstack/react-router'
import { cn } from '#/lib/utils'
import { clearToken, getMe, getMyMatchHistory, getMyStats, getPathOfGlory, getToken, patchStoredPlayer } from '#/lib/api'
import { HoldToLogout } from '#/components/HoldToLogout'
import type { MatchHistoryEntry, PathOfGlory, Player, PlayerStats } from '#/types/api'

export const Route = createFileRoute('/profile')({
  component: ProfilePage,
})

function ProfilePage() {
  const navigate = useNavigate()
  const [player, setPlayer] = useState<Player | null>(null)
  const [stats, setStats] = useState<PlayerStats | null>(null)
  const [glory, setGlory] = useState<PathOfGlory | null>(null)
  const [history, setHistory] = useState<MatchHistoryEntry[]>([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    if (!getToken()) {
      navigate({ to: '/' })
      return
    }

    let cancelled = false

    Promise.all([getMe(), getMyStats(), getMyMatchHistory(6), getPathOfGlory().catch(() => null)])
      .then(([profile, profileStats, matches, gloryData]) => {
        if (cancelled) return
        setPlayer(profile)
        setStats(profileStats)
        setHistory(matches)
        setGlory(gloryData)
        patchStoredPlayer(profile)
      })
      .catch((err) => {
        if (cancelled) return
        if (err instanceof Error && err.message === 'Unauthorized') {
          navigate({ to: '/' })
          return
        }
        setError(err instanceof Error ? err.message : 'Ошибка загрузки профиля')
      })
      .finally(() => {
        if (!cancelled) setLoading(false)
      })

    return () => {
      cancelled = true
    }
  }, [navigate])

  const winRate = useMemo(() => {
    if (!player) return 0
    const total = player.wins + player.losses
    if (!total) return 0
    return Math.round((player.wins / total) * 100)
  }, [player])

  if (loading) {
    return (
      <main className="flex min-h-dvh items-center justify-center text-muted-foreground">
        Загрузка...
      </main>
    )
  }

  if (error || !player || !stats) {
    return (
      <main className="flex min-h-dvh items-center justify-center px-4">
        <p className="text-sm text-destructive">{error ?? 'Не удалось загрузить профиль'}</p>
      </main>
    )
  }

  return (
    <main className="min-h-dvh px-4 pb-36 pt-6 text-[#1f1f24] dark:text-foreground">
      <div className="mx-auto flex w-full max-w-[420px] flex-col gap-3">
        {/* ── Header ─────────────────────────────────────────────────── */}
        <section className="overflow-hidden rounded-[34px] border border-black/6 dark:border-white/8 bg-white dark:bg-card p-5 shadow-[0_20px_50px_rgba(27,31,35,0.08)] dark:shadow-[0_20px_50px_rgba(0,0,0,0.3)]">
          <div className="flex items-center gap-4">
            <div className="flex size-14 shrink-0 items-center justify-center rounded-full bg-[#1a1d23] dark:bg-muted text-lg font-bold text-white dark:text-foreground">
              {player.username.slice(0, 2).toUpperCase()}
            </div>
            <div className="min-w-0 flex-1">
              <h1 className="truncate text-xl font-bold tracking-tight text-[#1a1d23] dark:text-foreground">
                {player.username}
              </h1>
              <div className="mt-1 flex items-center gap-2">
                <span className="rounded-md bg-amber-400 px-2 py-0.5 text-[11px] font-bold text-[#1a1d23]">
                  {player.league}
                </span>
              </div>
            </div>
          </div>
        </section>

        {/* ── Core stats row ─────────────────────────────────────────── */}
        <div className="grid grid-cols-3 gap-2">
          <div className="overflow-hidden rounded-[34px] border border-black/6 dark:border-white/8 bg-white dark:bg-card p-4 text-center shadow-[0_20px_50px_rgba(27,31,35,0.08)] dark:shadow-[0_20px_50px_rgba(0,0,0,0.3)]">
            <p className="text-2xl font-bold tracking-tight text-[#1a1d23] dark:text-foreground">{player.rating}</p>
            <p className="mt-1 text-[10px] font-semibold uppercase tracking-wider text-[#8b8e94] dark:text-muted-foreground">Рейтинг</p>
          </div>
          <div className="overflow-hidden rounded-[34px] border border-black/6 dark:border-white/8 bg-white dark:bg-card p-4 text-center shadow-[0_20px_50px_rgba(27,31,35,0.08)] dark:shadow-[0_20px_50px_rgba(0,0,0,0.3)]">
            <p className="text-2xl font-bold tracking-tight text-emerald-600">{player.wins}</p>
            <p className="mt-1 text-[10px] font-semibold uppercase tracking-wider text-[#8b8e94] dark:text-muted-foreground">Победы</p>
          </div>
          <div className="overflow-hidden rounded-[34px] border border-black/6 dark:border-white/8 bg-white dark:bg-card p-4 text-center shadow-[0_20px_50px_rgba(27,31,35,0.08)] dark:shadow-[0_20px_50px_rgba(0,0,0,0.3)]">
            <p className="text-2xl font-bold tracking-tight text-red-500">{player.losses}</p>
            <p className="mt-1 text-[10px] font-semibold uppercase tracking-wider text-[#8b8e94] dark:text-muted-foreground">Поражения</p>
          </div>
        </div>

        {/* ── Path of Glory achievements ──────────────────────────────── */}
        {glory && <AchievementsSection milestones={glory.milestones} />}

        {/* ── Win rate + details ──────────────────────────────────────── */}
        <section className="overflow-hidden rounded-[34px] border border-black/6 dark:border-white/8 bg-white dark:bg-card p-5 shadow-[0_20px_50px_rgba(27,31,35,0.08)] dark:shadow-[0_20px_50px_rgba(0,0,0,0.3)]">
          <div className="flex items-center justify-between">
            <p className="text-sm font-semibold text-[#1a1d23] dark:text-foreground">Винрейт</p>
            <p className="text-sm font-bold text-[#1a1d23] dark:text-foreground">{winRate}%</p>
          </div>
          <div className="mt-2.5 h-2.5 overflow-hidden rounded-full bg-[#f0f1f3] dark:bg-muted">
            <div
              className="h-full rounded-full bg-emerald-500 transition-all duration-500"
              style={{ width: `${winRate}%` }}
            />
          </div>
          <div className="mt-1.5 flex justify-between text-[10px] font-medium text-[#8b8e94] dark:text-muted-foreground">
            <span>{player.wins}W</span>
            <span>{player.losses}L</span>
          </div>

          <div className="mt-4 flex justify-center">
            <div className="text-center">
              <p className="text-lg font-bold text-[#1a1d23] dark:text-foreground">{stats.max_rating}</p>
              <p className="text-[10px] font-medium text-[#8b8e94] dark:text-muted-foreground">Пик</p>
            </div>
          </div>
        </section>

        {/* ── Match history ───────────────────────────────────────────── */}
        <section className="overflow-hidden rounded-[34px] border border-black/6 dark:border-white/8 bg-white dark:bg-card p-5 shadow-[0_20px_50px_rgba(27,31,35,0.08)] dark:shadow-[0_20px_50px_rgba(0,0,0,0.3)]">
          <div className="flex items-center justify-between">
            <p className="text-sm font-semibold text-[#1a1d23] dark:text-foreground">Последние матчи</p>
          </div>

          {history.length > 0 ? (
            <div className="mt-3 space-y-2">
              {history.map((item) => {
                const isWin = item.result === 'player1_win'
                const isDraw = item.result === 'draw'
                return (
                  <div
                    key={item.match_id}
                    className="flex items-center gap-3 rounded-xl bg-[#f6f7fa] dark:bg-muted px-3.5 py-3"
                  >
                    {item.is_bot_match ? (
                      <img
                        src="/lottie.png"
                        alt="Lottie"
                        className="h-8 w-8 shrink-0 rounded-full object-cover"
                      />
                    ) : (
                      <div
                        className={cn(
                          'flex h-8 w-8 shrink-0 items-center justify-center rounded-full text-xs font-bold',
                          isDraw
                            ? 'bg-[#e4e6ea] dark:bg-muted-foreground/20 text-[#8b8e94] dark:text-muted-foreground'
                            : isWin
                              ? 'bg-emerald-100 dark:bg-emerald-900/40 text-emerald-600'
                              : 'bg-red-100 dark:bg-red-900/40 text-red-500',
                        )}
                      >
                        {isDraw ? '=' : isWin ? 'W' : 'L'}
                      </div>
                    )}
                    <div className="min-w-0 flex-1">
                      <p className="truncate text-sm font-semibold text-[#1a1d23] dark:text-foreground">
                        {item.is_bot_match ? 'Lottie' : item.opponent_username}
                      </p>
                      <p className="text-[11px] text-[#8b8e94] dark:text-muted-foreground">
                        {item.is_bot_match ? 'Бот' : formatDateTime(item.finished_at)}
                      </p>
                    </div>
                    <p
                      className={cn(
                        'text-sm font-bold',
                        item.rating_delta >= 0 ? 'text-emerald-600' : 'text-red-500',
                      )}
                    >
                      {formatRatingDelta(item.rating_delta)}
                    </p>
                  </div>
                )
              })}
            </div>
          ) : (
            <p className="mt-4 rounded-xl bg-[#f6f7fa] dark:bg-muted px-4 py-4 text-center text-sm text-[#8b8e94] dark:text-muted-foreground">
              Сыграйте первую игру — здесь появится история матчей.
            </p>
          )}
        </section>
        {/* ── Logout ──────────────────────────────────────────────────── */}
        <HoldToLogout onConfirm={() => { clearToken(); navigate({ to: '/' }) }} />
      </div>
    </main>
  )
}

const CLUSTER_EMOJI: Record<string, string> = {
  travel_and_discovery: '✈️',
  household_and_routine: '🏠',
  mobility_and_auto: '🚗',
  health_wellness_and_style: '💪',
  leisure_and_growth: '📚',
  finance_and_administrative: '💼',
}

function AchievementsSection({ milestones }: { milestones: PathOfGlory['milestones'] }) {
  const unlocked = milestones.filter((m) => m.is_unlocked && m.title !== null)

  return (
    <section className="overflow-hidden rounded-[34px] border border-black/6 dark:border-white/8 bg-white dark:bg-card p-5 shadow-[0_20px_50px_rgba(27,31,35,0.08)] dark:shadow-[0_20px_50px_rgba(0,0,0,0.3)]">
      <p className="text-sm font-semibold text-[#1a1d23] dark:text-foreground">Достижения</p>
      {unlocked.length === 0 ? (
        <p className="mt-3 rounded-xl bg-[#f6f7fa] dark:bg-muted px-4 py-4 text-center text-sm text-[#8b8e94] dark:text-muted-foreground">
          Достигните 1200+ рейтинга, чтобы получить первое достижение.
        </p>
      ) : (
        <div className="mt-3 space-y-2">
          {unlocked.map((m, i) => {
            const emoji = m.cluster ? (CLUSTER_EMOJI[m.cluster] ?? '🎁') : '🎁'
            return (
              <div key={i} className="flex items-center gap-3 rounded-xl bg-[#f6f7fa] dark:bg-muted px-3.5 py-3">
                <div className="flex size-9 shrink-0 items-center justify-center rounded-full bg-primary/10 text-lg">
                  {emoji}
                </div>
                <div className="min-w-0 flex-1">
                  <p className="text-sm font-bold text-[#1a1d23] dark:text-foreground">{m.title}</p>
                  {m.description && (
                    <p className="mt-0.5 text-xs text-[#8b8e94] dark:text-muted-foreground line-clamp-2">{m.description}</p>
                  )}
                </div>
                <span className="shrink-0 rounded-full bg-primary px-2 py-0.5 text-[10px] font-bold text-white tabular-nums">
                  {m.threshold}+
                </span>
              </div>
            )
          })}
        </div>
      )}
    </section>
  )
}

function formatDateTime(value: string | null): string {
  if (!value) return 'ещё не играл'

  const date = new Date(value)
  if (Number.isNaN(date.getTime())) return 'нет данных'

  return new Intl.DateTimeFormat('ru-RU', {
    day: '2-digit',
    month: 'short',
    hour: '2-digit',
    minute: '2-digit',
  }).format(date)
}

function formatRatingDelta(value: number): string {
  const rounded = Math.round(value * 10) / 10
  return `${rounded > 0 ? '+' : ''}${rounded}`
}
