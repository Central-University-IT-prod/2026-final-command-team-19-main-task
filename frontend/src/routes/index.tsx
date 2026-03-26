import { useEffect, useRef, useState } from 'react'
import { AnimatePresence, motion } from 'motion/react'
import { createFileRoute, useNavigate } from '@tanstack/react-router'
import { useSetHideNav } from '#/lib/hide-nav-context'
import { Button } from '#/components/ui/button'
import { useOnboardingStep } from '#/hooks/use-onboarding-step'
import { getOnboardingState } from '#/lib/onboarding'
import { cn } from '#/lib/utils'
import { Label } from '#/components/ui/label'
import { Input } from '#/components/ui/input'
import { CardDeck } from '#/components/CardDeck'
import { AppIcon } from '#/components/AppIcon'
import { Tooltip, TooltipContent, TooltipTrigger } from '#/components/ui/tooltip'
import { useCompactGameLayout } from '#/hooks/use-compact-game-layout'
import {
  getToken,
  loginWithCredentials,
  getMe,
  getActiveDeck,
  getLeaderboard,
  getPathOfGlory,
  getStoredPlayer,
  setStoredPlayer,
  apiCardToGameCard,
  getIncomingFriendRequests,
  getCurrentSeason,
} from '#/lib/api'
import type { Player, LeaderboardEntry, Season, PathOfGlory } from '#/types/api'
import type { Deck } from '#/types/api'

export const Route = createFileRoute('/')({
  component: HomePage,
})

type AuthStatus = 'loading' | 'guest' | 'authenticated'

function HomePage() {
  const navigate = useNavigate()
  const setHideNav = useSetHideNav()
  const [authStatus, setAuthStatus] = useState<AuthStatus>('loading')
  const [player, setPlayer] = useState<Player | null>(null)
  const [deck, setDeck] = useState<Deck | null>(null)
  const [deckError, setDeckError] = useState<string | null>(null)
  const [leaderboard, setLeaderboard] = useState<LeaderboardEntry[]>([])
  const [friendRequestCount, setFriendRequestCount] = useState(0)
  const [season, setSeason] = useState<Season | null>(null)
  const [pathOfGlory, setPathOfGlory] = useState<PathOfGlory | null>(null)

  useEffect(() => {
    if (!setHideNav) return
    setHideNav(authStatus === 'guest')
    return () => setHideNav(false)
  }, [authStatus, setHideNav])

  useEffect(() => {
    getCurrentSeason()
      .then((s) => {
        console.log('%c🏆 SEASON DATA 🏆', 'color: gold; font-size: 24px; font-weight: bold;', s)
        setSeason(s)
      })
      .catch((err) => {
        console.log('%c❌ SEASON FETCH FAILED ❌', 'color: red; font-size: 24px; font-weight: bold;', err)
      })
  }, [])

  useEffect(() => {
    const token = getToken()
    if (!token) {
      setAuthStatus('guest')
      return
    }
    getMe()
      .then((p) => {
        setStoredPlayer(p)
        setPlayer(p)
        setAuthStatus('authenticated')
      })
      .catch(() => {
        setAuthStatus('guest')
        setPlayer(null)
      })
  }, [])

  useEffect(() => {
    if (authStatus !== 'authenticated') return
    setDeckError(null)
    getActiveDeck()
      .then((d) => {
        setDeck(d)
        setDeckError(null)
      })
      .catch((err) => setDeckError(err instanceof Error ? err.message : 'Ошибка загрузки колоды'))
    getLeaderboard(10).then(setLeaderboard).catch(() => {})
    getIncomingFriendRequests().then((r) => setFriendRequestCount(r.length)).catch(() => {})
    getPathOfGlory().then(setPathOfGlory).catch(() => {})
  }, [authStatus])

  if (authStatus === 'loading') {
    return <main className="min-h-dvh flex items-center justify-center text-muted-foreground">Загрузка...</main>
  }

  if (authStatus === 'guest') {
    return (
      <LoginScreen
        onSuccess={(p) => {
          setPlayer(p)
          setStoredPlayer(p)
          setAuthStatus('authenticated')
        }}
      />
    )
  }

  return (
    <>
      <MainScreen
        player={player ?? getStoredPlayer()}
        deck={deck}
        deckError={deckError}
        onStartGame={() => navigate({ to: '/game' })}
        onStartBotGame={() => navigate({ to: '/game', search: { vs_bot: true } })}
        onOpenFriends={() => navigate({ to: '/friends' })}
        leaderboard={leaderboard}
        friendRequestCount={friendRequestCount}
        season={season}
        pathOfGlory={pathOfGlory}
      />
    </>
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

function PathOfGlorySection({ data, className }: { data: PathOfGlory; className?: string }) {
  const [expandedIdx, setExpandedIdx] = useState<number | null>(null)
  const { rating, milestones } = data

  // Progress: 1000 → 1600 (600 pt range)
  const progressFraction = Math.min(Math.max((rating - 1000) / 600, 0), 1)
  const dotPositions = [200 / 600, 400 / 600, 600 / 600] // relative positions

  return (
    <section className={cn('mt-4 overflow-hidden rounded-[34px] border border-black/6 dark:border-white/8 bg-white dark:bg-card shadow-[0_20px_50px_rgba(27,31,35,0.08)] dark:shadow-[0_20px_50px_rgba(0,0,0,0.3)]', className)}>
      <div className="px-6 pt-5 pb-4">
        <div className="flex items-center justify-between">
          <h2 className="text-lg font-bold tracking-[-0.02em]">Путь воина</h2>
          <span className="rounded-full bg-primary px-3 py-0.5 text-xs font-bold text-white tabular-nums">
            {rating}
          </span>
        </div>

        {/* Progress bar */}
        <div className="relative mt-3 mb-4 h-1.5 overflow-visible rounded-full bg-[#f1f3f5] dark:bg-muted">
          <div
            className="h-full rounded-full bg-primary transition-all duration-500"
            style={{ width: `${progressFraction * 100}%` }}
          />
          {dotPositions.map((pos, i) => {
            const filled = milestones[i]?.is_unlocked ?? false
            return (
              <div
                key={i}
                className={[
                  'absolute top-1/2 -translate-y-1/2 -translate-x-1/2 size-3 rounded-full border-2 border-white dark:border-card transition-colors',
                  filled ? 'bg-primary' : 'bg-[#d1d5db] dark:bg-muted-foreground/40',
                ].join(' ')}
                style={{ left: `${pos * 100}%` }}
              />
            )
          })}
        </div>
      </div>

      <div className="border-t border-black/6 dark:border-white/8">
        {milestones.map((milestone, idx) => {
          const emoji = milestone.cluster ? (CLUSTER_EMOJI[milestone.cluster] ?? '🎁') : '🎁'
          const isLocked = !milestone.is_unlocked
          const noTitle = milestone.title === null
          const isExpanded = expandedIdx === idx

          const handlePress = () => {
            if (isLocked || noTitle) return
            setExpandedIdx(isExpanded ? null : idx)
          }

          return (
            <div key={idx} className={idx > 0 ? 'border-t border-black/6 dark:border-white/8' : ''}>
              <div
                role={!isLocked && !noTitle ? 'button' : undefined}
                tabIndex={!isLocked && !noTitle ? 0 : undefined}
                onClick={handlePress}
                onKeyDown={(e) => { if (e.key === 'Enter' || e.key === ' ') handlePress() }}
                className={[
                  'flex items-center gap-3 px-6 py-4 transition-colors',
                  !isLocked && !noTitle ? 'cursor-pointer active:bg-[#f9fafb] dark:active:bg-muted' : 'cursor-default',
                ].join(' ')}
              >
                {/* Emoji circle */}
                <div
                  className={[
                    'flex size-11 shrink-0 items-center justify-center rounded-full text-xl',
                    isLocked ? 'bg-[#f1f3f5] dark:bg-muted' : 'bg-primary/10',
                  ].join(' ')}
                >
                  <span className={isLocked ? 'opacity-40' : ''}>{emoji}</span>
                </div>

                {/* Text */}
                <div className="min-w-0 flex-1">
                  <p className={['text-xs font-semibold tabular-nums', isLocked ? 'text-[#b0b5bc] dark:text-muted-foreground/60' : 'text-primary'].join(' ')}>
                    {milestone.threshold}+
                  </p>
                  {noTitle ? (
                    <p className="text-sm font-semibold text-[#b0b5bc] dark:text-muted-foreground/60">Скоро</p>
                  ) : (
                    <p className={['text-sm font-bold leading-snug', isLocked ? 'text-[#7c8188] dark:text-muted-foreground' : 'text-[#1f1f24] dark:text-foreground'].join(' ')}>
                      {milestone.title}
                    </p>
                  )}
                  {!noTitle && milestone.description && !isExpanded && (
                    <p className="mt-0.5 text-xs text-[#7c8188] dark:text-muted-foreground line-clamp-1">{milestone.description}</p>
                  )}
                </div>

                {/* Status */}
                <div className="shrink-0">
                  {isLocked || noTitle ? (
                    <span className="text-base text-[#b0b5bc]">🔒</span>
                  ) : (
                    <div className="flex size-6 items-center justify-center rounded-full bg-primary">
                      <span className="text-xs text-white">✓</span>
                    </div>
                  )}
                </div>
              </div>

              {/* Expanded description */}
              <AnimatePresence initial={false}>
                {isExpanded && milestone.description && (
                  <motion.div
                    key="desc"
                    initial={{ height: 0, opacity: 0 }}
                    animate={{ height: 'auto', opacity: 1 }}
                    exit={{ height: 0, opacity: 0 }}
                    transition={{ duration: 0.22, ease: 'easeInOut' }}
                    className="overflow-hidden"
                  >
                    <p className="px-6 pb-4 text-sm text-[#4b5563] dark:text-muted-foreground leading-relaxed">
                      {milestone.description}
                    </p>
                  </motion.div>
                )}
              </AnimatePresence>
            </div>
          )
        })}
      </div>
    </section>
  )
}

function formatDaysLeft(endDate: string): string {
  const ms = new Date(endDate).getTime() - Date.now()
  if (ms <= 0) return '0 дн.'
  const days = Math.ceil(ms / (1000 * 60 * 60 * 24))
  return `${days} дн.`
}

function seasonProgress(startDate: string, endDate: string): number {
  const start = new Date(startDate).getTime()
  const end = new Date(endDate).getTime()
  const now = Date.now()
  if (now <= start) return 0
  if (now >= end) return 100
  return Math.round(((now - start) / (end - start)) * 100)
}

function LoginScreen({
  onSuccess,
}: {
  onSuccess: (player: Player) => void
}) {
  const [username, setUsername] = useState('')
  const [password, setPassword] = useState('')
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState<string | null>(null)

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault()
    if (!username.trim() || !password.trim()) return
    setError(null)
    setLoading(true)
    loginWithCredentials(username.trim(), password.trim())
      .then((res) => onSuccess(res.player))
      .catch((err) => setError(err instanceof Error ? err.message : 'Ошибка входа'))
      .finally(() => setLoading(false))
  }

  return (
    <main className="min-h-dvh px-4 py-6 text-[#1f1f24] dark:text-foreground">
      <div className="mx-auto flex min-h-[calc(100dvh-3rem)] w-full max-w-[420px] flex-col justify-center">
        <section className="rounded-[34px] border border-black/6 dark:border-white/8 bg-white dark:bg-card shadow-[0_20px_50px_rgba(27,31,35,0.08)] dark:shadow-[0_20px_50px_rgba(0,0,0,0.3)]">
          <form className="px-6 py-8" onSubmit={handleSubmit}>
            <h1 className="text-3xl font-bold tracking-[-0.03em]">Вход</h1>
            <div className="mt-6 space-y-3">
              <div className="space-y-2">
                <Label htmlFor="username">Логин</Label>
                <Input
                  id="username"
                  type="text"
                  autoComplete="username"
                  value={username}
                  onChange={(e) => setUsername(e.target.value)}
                  placeholder="player01"
                  className="min-h-12 rounded-2xl px-4"
                />
              </div>
              <div className="space-y-2">
                <Label htmlFor="password">Пароль</Label>
                <Input
                  id="password"
                  type="password"
                  autoComplete="current-password"
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  placeholder="••••••"
                  className="min-h-12 rounded-2xl px-4"
                />
              </div>
              {error && <p className="text-sm text-destructive">{error}</p>}
            </div>
            <Button
              type="submit"
              disabled={!username.trim() || !password.trim() || loading}
              className="mt-6 h-14 w-full rounded-2xl text-base font-bold"
            >
              {loading ? 'Вход...' : 'Войти'}
            </Button>
          </form>
        </section>
      </div>
    </main>
  )
}

function MainScreen({
  player,
  deck,
  deckError,
  onStartGame,
  onStartBotGame,
  onOpenFriends,
  leaderboard,
  friendRequestCount,
  season,
  pathOfGlory,
}: {
  player: Player | null
  deck: Deck | null
  deckError: string | null
  onStartGame: () => void
  onStartBotGame: () => void
  onOpenFriends: () => void
  leaderboard: LeaderboardEntry[]
  friendRequestCount: number
  season: Season | null
  pathOfGlory: PathOfGlory | null
}) {
  const username = player?.username ?? 'Игрок'
  const deckCards = deck?.cards ?? []
  const deckRef = useRef<HTMLDivElement | null>(null)
  const compactLayout = useCompactGameLayout(deckRef, { initialWidth: 388, inset: 16 })
  const { getBorderClass } = useOnboardingStep()
  const mainOnboardingDone = getOnboardingState().completed.main

  return (
    <main className="min-h-dvh px-4 py-6 text-[#1f1f24] dark:text-foreground">
      <div className="mx-auto w-full max-w-[420px] flex flex-col gap-0 py-4">
        <section className="overflow-hidden rounded-[34px] border border-black/6 dark:border-white/8 bg-white dark:bg-card shadow-[0_20px_50px_rgba(27,31,35,0.08)] dark:shadow-[0_20px_50px_rgba(0,0,0,0.3)]">
          <div className="px-6 py-8">
            <div className="flex flex-col items-center">
              <div className="flex size-24 items-center justify-center rounded-full bg-[#f1f3f5] dark:bg-muted">
                <span className="text-2xl font-bold text-[#7c8188] dark:text-muted-foreground">
                  {username.slice(0, 2).toUpperCase()}
                </span>
              </div>
              <h1 className="mt-5 text-center text-3xl font-bold tracking-[-0.03em]">{username}</h1>
              {player && (
                <p className="mt-2 text-center text-sm text-[#7c8188] dark:text-muted-foreground">
                  Рейтинг: {player.rating} · {player.league}
                </p>
              )}
            </div>

            {deckError && (
              <p className="mt-4 text-center text-sm text-destructive">{deckError}</p>
            )}
            {deck && deckCards.length > 0 && (
              <div ref={deckRef} className={cn('mt-6', getBorderClass('deck'))}>
                <p className="mb-2 text-sm font-semibold text-muted-foreground">Активная колода ({deck.name})</p>
                <div className="overflow-x-auto overflow-y-hidden">
                  <CardDeck
                    cards={deckCards.map(({ card }) => apiCardToGameCard(card))}
                    selectedCard={null}
                    draggableCards={false}
                    compact
                    compactLayout={compactLayout}
                  />
                </div>
              </div>
            )}

            <div className="mt-8 flex flex-col gap-3">
              {/* Play — full width */}
              <Tooltip>
                <TooltipTrigger asChild>
                  <button
                    type="button"
                    onClick={onStartGame}
                    className={cn(
                      'flex items-center justify-center gap-3 rounded-3xl bg-primary py-5 active:scale-95 transition-transform cursor-pointer',
                      getBorderClass('start-game'),
                    )}
                  >
                    <AppIcon name="play" className="size-6 object-contain" />
                    <span className="text-sm font-bold text-black">Начать игру</span>
                  </button>
                </TooltipTrigger>
                {!mainOnboardingDone && (
                  <TooltipContent>
                    Сначала сыграйте хотя бы одну игру с ботом
                  </TooltipContent>
                )}
              </Tooltip>

              {/* Bot + Friends side by side */}
              <div className="grid grid-cols-2 gap-3">
                <button
                  type="button"
                  onClick={onStartBotGame}
                  className={cn(
                    'flex flex-col items-center justify-center gap-2 rounded-3xl bg-[#eef6ff] dark:bg-blue-950 py-5 active:scale-95 transition-transform cursor-pointer',
                    getBorderClass('bot-game'),
                  )}
                >
                  <AppIcon name="ai" className="size-7 object-contain" />
                  <span className="text-xs font-bold text-[#1a5fb4] dark:text-blue-300">Игра с ботом</span>
                </button>

                <button
                  type="button"
                  onClick={onOpenFriends}
                  className={cn(
                    'relative flex flex-col items-center justify-center gap-2 rounded-3xl bg-[#e8f5e9] dark:bg-green-950 py-5 active:scale-95 transition-transform cursor-pointer',
                    getBorderClass('friends'),
                  )}
                >
                  <AppIcon name="ninja" className="size-7 object-contain" />
                  <span className="text-xs font-bold text-[#2e7d32] dark:text-green-300">Друзья</span>
                  {friendRequestCount > 0 && (
                    <span className="absolute right-3 top-3 flex h-5 min-w-5 items-center justify-center rounded-full bg-[#e53935] px-1 text-xs font-bold text-white">
                      {friendRequestCount}
                    </span>
                  )}
                </button>
              </div>
            </div>
          </div>
        </section>

        {pathOfGlory && (
          <PathOfGlorySection data={pathOfGlory} className={getBorderClass('path-of-glory')} />
        )}

        {season && (
          <section className="mt-4 overflow-hidden rounded-[34px] border border-black/6 dark:border-white/8 bg-white dark:bg-card shadow-[0_20px_50px_rgba(27,31,35,0.08)] dark:shadow-[0_20px_50px_rgba(0,0,0,0.3)]">
            <div className="px-6 py-5">
              <div className="flex items-center justify-between">
                <div>
                  <p className="text-xs font-semibold uppercase tracking-[0.18em] text-[#7c8188] dark:text-muted-foreground">Текущий сезон</p>
                  <h2 className="mt-0.5 text-lg font-bold tracking-[-0.02em]">{season.name}</h2>
                </div>
                <div className="text-right">
                  <p className="text-xs text-[#7c8188] dark:text-muted-foreground">Осталось</p>
                  <p className="mt-0.5 text-sm font-bold tabular-nums text-[#1f1f24] dark:text-foreground">
                    {formatDaysLeft(season.end_date)}
                  </p>
                </div>
              </div>
              <div className="mt-3 h-1.5 overflow-hidden rounded-full bg-[#f1f3f5] dark:bg-muted">
                <div
                  className="h-full rounded-full bg-amber-400"
                  style={{ width: `${seasonProgress(season.start_date, season.end_date)}%` }}
                />
              </div>
            </div>
          </section>
        )}

        {leaderboard.length > 0 && (
          <section className={cn('mt-4 overflow-hidden rounded-[34px] border border-black/6 dark:border-white/8 bg-white dark:bg-card shadow-[0_20px_50px_rgba(27,31,35,0.08)] dark:shadow-[0_20px_50px_rgba(0,0,0,0.3)]', getBorderClass('leaderboard'))}>
            <div className="px-6 py-6">
              <h2 className="text-lg font-bold tracking-[-0.02em]">Таблица лидеров</h2>
              <div className="mt-4 space-y-0.5">
                {leaderboard.map((entry) => {
                  const isMe = player?.id === entry.player_id
                  return (
                    <div
                      key={entry.player_id}
                      className={
                        'flex items-center gap-3 rounded-2xl px-4 py-3 transition-colors ' +
                        (isMe ? 'bg-primary/8 ring-1 ring-primary/20' : 'hover:bg-[#f5f5f5] dark:hover:bg-muted')
                      }
                    >
                      <span className="w-7 shrink-0 text-center text-sm font-bold text-[#7c8188] dark:text-muted-foreground">
                        {entry.rank}
                      </span>
                      <div className="flex size-9 shrink-0 items-center justify-center rounded-full bg-[#f1f3f5] dark:bg-muted">
                        <span className="text-xs font-bold text-[#7c8188] dark:text-muted-foreground">
                          {entry.username.slice(0, 2).toUpperCase()}
                        </span>
                      </div>
                      <div className="min-w-0 flex-1">
                        <p className={'truncate text-sm font-semibold ' + (isMe ? 'text-primary' : 'text-[#1f1f24] dark:text-foreground')}>
                          {entry.username}
                        </p>
                        <p className="text-xs text-[#7c8188] dark:text-muted-foreground">
                          {entry.league} · {entry.wins} П / {entry.losses} Пр
                        </p>
                      </div>
                      <span className="shrink-0 text-sm font-bold tabular-nums text-[#1f1f24] dark:text-foreground">
                        {entry.rating}
                      </span>
                    </div>
                  )
                })}
              </div>
            </div>
          </section>
        )}
      </div>
    </main>
  )
}
