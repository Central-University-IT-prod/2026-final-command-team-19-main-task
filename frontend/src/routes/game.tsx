import { useEffect, useState, useRef, useCallback } from 'react'
import { createFileRoute, useNavigate } from '@tanstack/react-router'
import { PointerActivationConstraints } from '@dnd-kit/dom'
import {
  DragDropProvider,
  DragOverlay,
  PointerSensor,
} from '@dnd-kit/react'
import type { ComponentProps } from 'react'
import { AnimatePresence, motion } from 'motion/react'
import { CardDeck } from '#/components/CardDeck'
import { GameCardView } from '#/components/GameCard'
import { GameRulesModal } from '#/components/GameRulesModal'
import { Flag } from 'lucide-react'
import { GameGrid, type GameGridCellValue } from '#/components/GameGrid'
import { TurnCountdown } from '#/components/TurnCountdown'
import { Button } from '#/components/ui/button'
import { ScrollText, Lightbulb } from 'lucide-react'
import {
  getToken,
  getStoredPlayer,
  apiCardToGameCard,
} from '#/lib/api'
import {
  createGameSocket,
  emitSearchMatch,
  emitCancelSearch,
  emitMakeMove,
  emitRequestState,
  emitSurrender,
  emitRequestHint,
  GameSocketEvents,
} from '#/lib/socket'
import type { Socket } from 'socket.io-client'
import type {
  HandCard,
  BoardCell,
  MatchFoundPayload,
  MoveResultPayload,
  MatchFinishedPayload,
  GameState,
  HintPayload,
} from '#/types/api'
import type { GameCardData } from '#/types/card'
import { getGamePointerActivationDistance } from '#/lib/game-layout'
import { useCompactGameLayout } from '#/hooks/use-compact-game-layout'
import { useSetHideNav } from '#/lib/hide-nav-context'
import { cn } from '#/lib/utils'
import { useOnboardingStep } from '#/hooks/use-onboarding-step'
import { getOnboardingState, startOnboarding, skipOnboarding } from '#/lib/onboarding'

const MATCH_FINISH_DELAY_MS = 1000
const RESULT_EASE_OUT = [0.215, 0.61, 0.355, 1] as const
const GAME_POINTER_SENSORS = [
  PointerSensor.configure({
    activationConstraints: (event) => [
      new PointerActivationConstraints.Distance({
        value: getGamePointerActivationDistance(event.pointerType),
      }),
    ],
  }),
]

/** Flatten 3x3 board to array of 9; null = empty */
function boardToFlat(
  board: (BoardCell | null)[][],
  cardRegistry: Record<number, HandCard>
): GameGridCellValue[] {
  const out: GameGridCellValue[] = []
  for (let row = 0; row < 3; row++) {
    for (let col = 0; col < 3; col++) {
      const cell = board[row]?.[col] ?? null
      if (!cell) {
        out.push(null)
        continue
      }
      const info = cardRegistry[cell.card_id]
      out.push({
        id: String(cell.card_id),
        name: info?.name ?? 'Карта',
        strengthTop: cell.top,
        strengthRight: cell.right,
        strengthBottom: cell.bottom,
        strengthLeft: cell.left,
        suit: info?.category ?? '',
        image: info?.image_url ?? '',
        description: info?.description ?? '',
        rarity: (info?.rarity as GameCardData['rarity']) ?? 'common',
      })
    }
  }
  return out
}

/** Build registry from hand cards */
function buildRegistry(hand: HandCard[]): Record<number, HandCard> {
  const r: Record<number, HandCard> = {}
  for (const c of hand) r[c.card_id] = c
  return r
}

type GamePhase =
  | 'connecting'
  | 'searching'
  | 'playing'
  | 'finishing'
  | 'reconnecting'
  | 'finished'
  | 'error'
  | 'opponent_left'

interface RejoinSuccessPayload {
  match_id: number
  game_state: GameState
  opponent: { username: string; party_rk: string; rating: number }
  card_registry: Record<number, HandCard>
}

type GameSearch = {
  vs_bot?: boolean
  friendly?: boolean
  match_id?: number
}

export const Route = createFileRoute('/game')({
  validateSearch: (search: Record<string, unknown>): GameSearch => ({
    vs_bot: search.vs_bot === true || search.vs_bot === 'true',
    friendly: search.friendly === true || search.friendly === 'true',
    match_id: search.match_id ? Number(search.match_id) : undefined,
  }),
  component: GamePage,
})

function GamePage() {
  const navigate = useNavigate()
  const setHideNav = useSetHideNav()
  const { vs_bot, friendly, match_id: urlMatchId } = Route.useSearch()
  const socketRef = useRef<Socket | null>(null)
  const myPlayerIdRef = useRef<number | null>(null)
  const matchIdRef = useRef<number | null>(null)
  const mainRef = useRef<HTMLElement | null>(null)

  const [phase, setPhase] = useState<GamePhase>('connecting')
  const [errorMessage, setErrorMessage] = useState<string | null>(null)
  const [isReconnecting, setIsReconnecting] = useState(false)
  const [opponentDisconnected, setOpponentDisconnected] = useState(false)

  const [matchId, setMatchId] = useState<number | null>(null)
  const [myTurn, setMyTurn] = useState(false)
  const [board, setBoard] = useState<(BoardCell | null)[][]>([
    [null, null, null],
    [null, null, null],
    [null, null, null],
  ])
  const [myHand, setMyHand] = useState<HandCard[]>([])
  const [cardRegistry, setCardRegistry] = useState<Record<number, HandCard>>({})
  const [opponentName, setOpponentName] = useState<string>('')
  const [score1, setScore1] = useState(0)
  const [score2, setScore2] = useState(0)
  const [_player1Id, setPlayer1Id] = useState<number | null>(null)
  const [_player2Id, setPlayer2Id] = useState<number | null>(null)

  const [matchType, setMatchType] = useState<'ranked' | 'bot' | 'friendly' | null>(null)
  const [hint, setHint] = useState<HintPayload | null>(null)

  const [selectedCard, setSelectedCard] = useState<GameCardData | null>(null)
  const [activeDraggedCard, setActiveDraggedCard] = useState<GameCardData | null>(null)
  const [isOverCell, setIsOverCell] = useState(false)
  const compactLayout = useCompactGameLayout(mainRef)
  const [isDesktop, setIsDesktop] = useState(
    () => typeof window !== 'undefined' && window.matchMedia('(min-width: 700px)').matches
  )
  useEffect(() => {
    const mql = window.matchMedia('(min-width: 700px)')
    const handler = (e: MediaQueryListEvent) => setIsDesktop(e.matches)
    mql.addEventListener('change', handler)
    return () => mql.removeEventListener('change', handler)
  }, [])
  const { getBorderClass } = useOnboardingStep()
  const [gameOnboardingDone, setGameOnboardingDone] = useState(
    () => getOnboardingState().completed.game
  )
  useEffect(() => {
    const handler = () => setGameOnboardingDone(getOnboardingState().completed.game)
    window.addEventListener('onboarding-change', handler)
    return () => window.removeEventListener('onboarding-change', handler)
  }, [])

  const [showRules, setShowRules] = useState(false)
  const [showSurrenderModal, setShowSurrenderModal] = useState(false)

  const [finishedResult, setFinishedResult] = useState<MatchFinishedPayload | null>(null)
  const [pendingFinishedResult, setPendingFinishedResult] = useState<MatchFinishedPayload | null>(null)
  const [recentlyCapturedIndices, setRecentlyCapturedIndices] = useState<number[]>([])
  const [flipTrigger, setFlipTrigger] = useState<Record<number, number>>({})
  const prevCellOwnersRef = useRef<(number | null)[]>([])

  const applyGameState = useCallback((state: GameState) => {
    const myId = myPlayerIdRef.current
    const newCellOwners: (number | null)[] = []
    for (let row = 0; row < 3; row++) {
      for (let col = 0; col < 3; col++) {
        const cell = state.board[row]?.[col] ?? null
        newCellOwners.push(cell?.owner ?? null)
      }
    }
    const prev = prevCellOwnersRef.current
    const captured: number[] = []
    for (let i = 0; i < 9; i++) {
      if (prev[i] !== undefined && prev[i] !== newCellOwners[i] && newCellOwners[i] != null) {
        captured.push(i)
      }
    }
    prevCellOwnersRef.current = newCellOwners

    if (captured.length > 0) {
      setRecentlyCapturedIndices(captured)
      setFlipTrigger((t) => {
        const next = { ...t }
        captured.forEach((i) => {
          next[i] = (next[i] ?? 0) + 1
        })
        return next
      })
    }

    // Clone board so React detects the update (server may send same reference)
    setBoard(state.board.map((r) => [...r]))
    setPlayer1Id(state.player1_id)
    setPlayer2Id(state.player2_id)
    setScore1(state.player1_captured)
    setScore2(state.player2_captured)
    setMyTurn(
      myId != null &&
        ((state.current_turn === 1 && state.player1_id === myId) ||
          (state.current_turn === 2 && state.player2_id === myId))
    )
    const meFirst = myId != null && state.player1_id === myId
    setMyHand(meFirst ? state.player1_hand : state.player2_hand)
    const nextRegistry = { ...buildRegistry(state.player1_hand), ...buildRegistry(state.player2_hand) }
    setCardRegistry((prev) => ({ ...prev, ...nextRegistry }))
  }, [])

  useEffect(() => {
    if (!setHideNav) return
    setHideNav(true)
    return () => setHideNav(false)
  }, [setHideNav])

  useEffect(() => {
    if (phase === 'playing') {
      startOnboarding('game')
    }
  }, [phase])

  useEffect(() => {
    const token = getToken()
    if (!token) {
      navigate({ to: '/' })
      return
    }

    myPlayerIdRef.current = getStoredPlayer()?.id ?? null

    const socket = createGameSocket(token)
    socketRef.current = socket

    const applyMatchFound = (payload: MatchFoundPayload) => {
      matchIdRef.current = payload.match_id
      setMatchId(payload.match_id)
      sessionStorage.setItem('active_match_id', String(payload.match_id))
      setMatchType(payload.match_type ?? null)
      setMyTurn(payload.my_turn)
      setBoard(payload.board)
      setMyHand(payload.my_hand)
      setOpponentName(payload.opponent.username)
      const reg = buildRegistry(payload.my_hand)
      setCardRegistry(reg)
      setScore1(0)
      setScore2(0)
      setFinishedResult(null)
      setPendingFinishedResult(null)
      setRecentlyCapturedIndices([])
      setHint(null)
      setPhase('playing')
      setIsReconnecting(false)
      setOpponentDisconnected(false)
      setErrorMessage(null)
      const owners: (number | null)[] = []
      for (let row = 0; row < 3; row++) {
        for (let col = 0; col < 3; col++) {
          const cell = payload.board[row]?.[col] ?? null
          owners.push(cell?.owner ?? null)
        }
      }
      prevCellOwnersRef.current = owners
    }

    /** Try to recover an active match by match_id via request_state */
    let recoveryTimeout: ReturnType<typeof setTimeout> | null = null
    const recoverMatch = (mid: number) => {
      matchIdRef.current = mid
      setMatchId(mid)
      emitRequestState(socket, { match_id: mid })
      setPhase('reconnecting')
      // Safety: if server never responds, give up after 5s
      recoveryTimeout = setTimeout(() => {
        if (matchIdRef.current === mid) {
          matchIdRef.current = null
          setMatchId(null)
          sessionStorage.removeItem('active_match_id')
          if (friendly) {
            setPhase('error')
            setErrorMessage('Матч не найден или завершён')
          } else {
            emitSearchMatch(socket, { vs_bot: !!vs_bot })
            setPhase('searching')
          }
        }
      }, 5000)
    }

    socket.on(GameSocketEvents.connect, () => {
      setErrorMessage(null)

      // 1. Socket reconnect within same page session
      if (matchIdRef.current) {
        emitRequestState(socket, { match_id: matchIdRef.current })
        setPhase('playing')
        return
      }

      // 2. Friendly match flow
      if (friendly) {
        // Try full payload from sessionStorage (set by friends page before navigation)
        const raw = sessionStorage.getItem('pending_friendly_match')
        if (raw) {
          sessionStorage.removeItem('pending_friendly_match')
          applyMatchFound(JSON.parse(raw) as MatchFoundPayload)
          return
        }
        // Fallback: recover via match_id from URL or stored active match
        const recoveryId = urlMatchId || Number(sessionStorage.getItem('active_match_id')) || null
        if (recoveryId) {
          recoverMatch(recoveryId)
          return
        }
        setPhase('error')
        setErrorMessage('Дружеский матч не найден')
        return
      }

      // 3. Ranked: check for active match to recover from page refresh
      const storedMatchId = Number(sessionStorage.getItem('active_match_id')) || null
      if (storedMatchId) {
        recoverMatch(storedMatchId)
        return
      }

      // 4. New ranked search
      emitSearchMatch(socket, { vs_bot: !!vs_bot })
      setPhase('searching')
    })

    socket.on(GameSocketEvents.disconnect, () => {
      if (matchIdRef.current) {
        setPhase('reconnecting')
      }
    })

    socket.on(GameSocketEvents.connect_error, () => {
      if (!matchIdRef.current) {
        setPhase('error')
        setErrorMessage('Ошибка подключения. Проверьте токен.')
      }
    })

    socket.on(GameSocketEvents.searching, () => {
      setPhase('searching')
    })

    socket.on(GameSocketEvents.match_found, applyMatchFound)
    socket.on(GameSocketEvents.friend_match_found, applyMatchFound)

    socket.on(GameSocketEvents.rejoin_success, (payload: RejoinSuccessPayload) => {
      if (recoveryTimeout) { clearTimeout(recoveryTimeout); recoveryTimeout = null }
      matchIdRef.current = payload.match_id
      setMatchId(payload.match_id)
      sessionStorage.setItem('active_match_id', String(payload.match_id))
      setOpponentName(payload.opponent.username)
      if (payload.card_registry) {
        setCardRegistry((prev) => ({ ...prev, ...payload.card_registry }))
      }
      applyGameState(payload.game_state)
      setFinishedResult(null)
      setPendingFinishedResult(null)
      setPhase('playing')
      setIsReconnecting(false)
      setOpponentDisconnected(false)
      setErrorMessage(null)
    })

    socket.on(GameSocketEvents.rejoin_failed, () => {
      if (recoveryTimeout) { clearTimeout(recoveryTimeout); recoveryTimeout = null }
      matchIdRef.current = null
      sessionStorage.removeItem('active_match_id')
      setIsReconnecting(false)
      if (friendly) {
        setPhase('error')
        setErrorMessage('Матч не найден или завершён')
      } else {
        emitSearchMatch(socket, { vs_bot: !!vs_bot })
        setPhase('searching')
      }
    })

    socket.on(GameSocketEvents.move_result, (payload: MoveResultPayload) => {
      applyGameState(payload.new_state)
      setSelectedCard(null)
      if (payload.is_finished) {
        // Server will emit match_finished right after; if it's lost (e.g. brief disconnect)
        // re-request state after a short delay — backend will re-send match_finished.
        const mid = matchIdRef.current
        if (mid != null) {
          setTimeout(() => {
            // Only retry if we still haven't transitioned out of 'playing'
            if (matchIdRef.current != null) {
              emitRequestState(socket, { match_id: mid })
            }
          }, 3000)
        }
      }
    })

    socket.on(GameSocketEvents.match_finished, (payload: MatchFinishedPayload) => {
      if (recoveryTimeout) { clearTimeout(recoveryTimeout); recoveryTimeout = null }
      matchIdRef.current = null
      sessionStorage.removeItem('active_match_id')
      sessionStorage.removeItem('pending_friendly_match')
      skipOnboarding()
      setMyTurn(false)
      setSelectedCard(null)
      setPendingFinishedResult(payload)
      setPhase('finishing')
    })

    socket.on(GameSocketEvents.match_state, (state: GameState) => {
      if (recoveryTimeout) { clearTimeout(recoveryTimeout); recoveryTimeout = null }
      applyGameState(state)
      if (matchIdRef.current) {
        setMatchId(matchIdRef.current)
      }
      setPhase('playing')
      setIsReconnecting(false)
    })

    socket.on(GameSocketEvents.opponent_disconnected, () => {
      setOpponentDisconnected(true)
    })

    socket.on(GameSocketEvents.opponent_reconnected, () => {
      setOpponentDisconnected(false)
    })

    socket.on(GameSocketEvents.match_abandoned, () => {
      matchIdRef.current = null
      sessionStorage.removeItem('active_match_id')
      sessionStorage.removeItem('pending_friendly_match')
      setOpponentDisconnected(false)
      setPhase('opponent_left')
    })

    socket.on(GameSocketEvents.error, (payload: { message?: string }) => {
      setErrorMessage(payload.message ?? 'Ошибка')
    })

    socket.on(GameSocketEvents.hint, (payload: HintPayload) => {
      setHint(payload)
    })

    return () => {
      if (recoveryTimeout) { clearTimeout(recoveryTimeout); recoveryTimeout = null }
      socket.off(GameSocketEvents.connect)
      socket.off(GameSocketEvents.disconnect)
      socket.off(GameSocketEvents.connect_error)
      socket.off(GameSocketEvents.disconnect)
      socket.off(GameSocketEvents.searching)
      socket.off(GameSocketEvents.match_found)
      socket.off(GameSocketEvents.friend_match_found)
      socket.off(GameSocketEvents.rejoin_success)
      socket.off(GameSocketEvents.rejoin_failed)
      socket.off(GameSocketEvents.move_result)
      socket.off(GameSocketEvents.match_finished)
      socket.off(GameSocketEvents.match_state)
      socket.off(GameSocketEvents.opponent_disconnected)
      socket.off(GameSocketEvents.opponent_reconnected)
      socket.off(GameSocketEvents.match_abandoned)
      socket.off(GameSocketEvents.error)
      socket.off(GameSocketEvents.hint)
      matchIdRef.current = null
      socket.disconnect()
      socketRef.current = null
    }
  }, [navigate, applyGameState, vs_bot, friendly, urlMatchId])

  const handleCancelSearch = () => {
    const s = socketRef.current
    if (s) emitCancelSearch(s)
    sessionStorage.removeItem('active_match_id')
    sessionStorage.removeItem('pending_friendly_match')
    navigate({ to: '/' })
  }

  const applyMove = useCallback(
    (card: GameCardData, index: number) => {
      if (phase !== 'playing' || !myTurn || !matchId) return
      const row = Math.floor(index / 3)
      const col = index % 3
      if (row < 0 || row > 2 || col < 0 || col > 2) return
      if (board[row][col]) return
      const cardId = Number(card.id)
      if (Number.isNaN(cardId)) return
      const myId = myPlayerIdRef.current
      if (myId == null) return

      const newCell: BoardCell = {
        card_id: cardId,
        owner: myId,
        top: card.strengthTop,
        right: card.strengthRight,
        bottom: card.strengthBottom,
        left: card.strengthLeft,
      }
      setBoard((prev) => {
        const next = prev.map((r) => [...r])
        next[row] = [...next[row]]
        next[row][col] = newCell
        return next
      })
      setMyHand((prev) => prev.filter((c) => c.card_id !== cardId))
      setCardRegistry((prev) => ({
        ...prev,
        [cardId]: {
          card_id: cardId,
          name: card.name,
          top: card.strengthTop,
          right: card.strengthRight,
          bottom: card.strengthBottom,
          left: card.strengthLeft,
          rarity: card.rarity,
          category: card.suit,
          image_url: card.image || null,
          description: card.description || null,
        },
      }))
      setSelectedCard(null)
      setHint(null)
      setMyTurn(false)

      const s = socketRef.current
      if (s) emitMakeMove(s, { match_id: matchId, card_id: cardId, row, col })
    },
    [phase, myTurn, matchId, board]
  )

  const handleCellClick = (index: number) => {
    if (!selectedCard) return
    applyMove(selectedCard, index)
  }

  type DragStartPayload = Parameters<NonNullable<ComponentProps<typeof DragDropProvider>['onDragStart']>>[0]
  type DragEndPayload = Parameters<NonNullable<ComponentProps<typeof DragDropProvider>['onDragEnd']>>[0]
  type DragOverPayload = Parameters<NonNullable<ComponentProps<typeof DragDropProvider>['onDragOver']>>[0]

  const handleDragStart = useCallback((event: DragStartPayload) => {
    const card = event.operation.source?.data.card as GameCardData | undefined
    setActiveDraggedCard(card ?? null)
    setIsOverCell(false)
  }, [])

  const handleDragOver = useCallback((event: DragOverPayload) => {
    const target = event.operation.target
    if (!target) {
      setIsOverCell(false)
      return
    }
    const idStr = String(target.id)
    setIsOverCell(idStr.startsWith('game-grid-cell-'))
  }, [])

  const handleDragEnd = useCallback(
    (event: DragEndPayload) => {
      setActiveDraggedCard(null)
      setIsOverCell(false)
      const target = event.operation.target
      const source = event.operation.source
      if (event.canceled || !target || !source || phase !== 'playing' || !myTurn || !matchId) {
        return
      }
      const idStr = String(target.id)
      if (!idStr.startsWith('game-grid-cell-')) return
      const index = parseInt(idStr.slice('game-grid-cell-'.length), 10)
      if (Number.isNaN(index) || index < 0 || index > 8) return
      const card = source.data.card as GameCardData | undefined
      if (!card) return
      applyMove(card, index)
    },
    [phase, myTurn, matchId, applyMove]
  )

  const handleGoHome = () => {
    sessionStorage.removeItem('active_match_id')
    sessionStorage.removeItem('pending_friendly_match')
    navigate({ to: '/' })
  }

  const handleSurrender = useCallback(() => {
    const matchId = matchIdRef.current
    const s = socketRef.current
    if (matchId != null && s) {
      emitSurrender(s, { match_id: matchId })
    }
  }, [])

  const handleRequestHint = useCallback(() => {
    const s = socketRef.current
    const mid = matchIdRef.current
    if (s && mid != null) emitRequestHint(s, { match_id: mid })
  }, [])

  useEffect(() => {
    if (recentlyCapturedIndices.length === 0) return
    const t = setTimeout(() => setRecentlyCapturedIndices([]), 600)
    return () => clearTimeout(t)
  }, [recentlyCapturedIndices])

  useEffect(() => {
    if (!pendingFinishedResult) return
    const t = setTimeout(() => {
      setFinishedResult(pendingFinishedResult)
      setPendingFinishedResult(null)
      setPhase('finished')
    }, MATCH_FINISH_DELAY_MS)
    return () => clearTimeout(t)
  }, [pendingFinishedResult])

  const hintCellIndex = hint ? hint.row * 3 + hint.col : undefined
  const hintCardId = hint ? String(hint.card_id) : undefined

  const flatBoard = boardToFlat(board, cardRegistry)
  const cellOwners: (number | null)[] = []
  for (let row = 0; row < 3; row++) {
    for (let col = 0; col < 3; col++) {
      const cell = board[row]?.[col] ?? null
      cellOwners.push(cell?.owner ?? null)
    }
  }
  const handAsGameCards: GameCardData[] = myHand.map((c) => apiCardToGameCard(c))

  if (phase === 'reconnecting') {
    return (
      <div className="min-h-dvh flex flex-col items-center justify-center gap-6 px-4 bg-background">
        <div className="text-center">
          <p className="text-lg font-semibold text-foreground">Переподключение...</p>
          <p className="mt-2 text-sm text-muted-foreground">
            Соединение прервано. Пытаемся восстановить игру.
          </p>
        </div>
      </div>
    )
  }

  if (phase === 'connecting' || phase === 'searching') {
    return (
      <div className="min-h-dvh flex flex-col items-center justify-center gap-6 px-4 bg-background">
        <div className="text-center">
          <p className="text-lg font-semibold text-foreground">
            {phase === 'connecting' ? 'Подключение...' : 'Ищем соперника...'}
          </p>
          <p className="mt-2 text-sm text-muted-foreground">
            {phase === 'searching' && 'Ожидание другого игрока или бота (до 10 сек)'}
          </p>
        </div>
        <Button
          variant="secondary"
          className="rounded-2xl"
          onClick={handleCancelSearch}
        >
          Отмена
        </Button>
      </div>
    )
  }

  if (phase === 'error' || phase === 'opponent_left') {
    return (
      <div className="min-h-dvh flex flex-col items-center justify-center gap-6 px-4 bg-background">
        <p className="text-center text-foreground">
          {phase === 'opponent_left' ? 'Матч отменён — соперник не вернулся.' : errorMessage}
        </p>
        <Button className="rounded-2xl" onClick={handleGoHome}>
          На главную
        </Button>
      </div>
    )
  }

  const myId = myPlayerIdRef.current ?? getStoredPlayer()?.id ?? null
  const iAmPlayer1 = finishedResult ? myId === finishedResult.player1_id : false
  const myScore = finishedResult ? (iAmPlayer1 ? finishedResult.player1_score : finishedResult.player2_score) : 0
  const oppScore = finishedResult ? (iAmPlayer1 ? finishedResult.player2_score : finishedResult.player1_score) : 0
  const myDelta = finishedResult
    ? (iAmPlayer1 ? finishedResult.player1_rating_delta : finishedResult.player2_rating_delta)
    : 0
  const win = finishedResult
    ? finishedResult.result === 'draw'
      ? null
      : (finishedResult.result === 'player1_win') === iAmPlayer1
    : null
  const resultTitle = win === null ? 'Ничья' : win ? 'Победа!' : 'Поражение'
  const resultToneClass =
    win === null
      ? 'from-slate-500/25 via-background/92 to-background/96'
      : win
        ? 'from-primary/25 via-background/92 to-background/96'
        : 'from-destructive/20 via-background/92 to-background/96'

  return (
    <div className="fixed inset-0 z-40 bg-background overflow-hidden overscroll-none" style={{ touchAction: 'none' }}>
      {myTurn && <div className="turn-glow" />}
      {isReconnecting && (
        <div className="absolute inset-0 z-50 flex items-center justify-center bg-background/80 backdrop-blur-sm animate-[fadeIn_200ms_cubic-bezier(0.215,0.61,0.355,1)] motion-reduce:animate-none">
          <div className="flex flex-col items-center gap-3">
            <div className="h-6 w-6 animate-spin rounded-full border-2 border-muted-foreground border-t-primary motion-reduce:animate-none" />
            <p className="text-sm font-medium text-foreground">Переподключение...</p>
          </div>
        </div>
      )}
      {opponentDisconnected && (
        <div className="absolute inset-0 z-50 flex items-center justify-center bg-background/80 backdrop-blur-sm animate-[fadeIn_200ms_cubic-bezier(0.215,0.61,0.355,1)] motion-reduce:animate-none">
          <div className="flex flex-col items-center gap-3">
            <div className="h-8 w-8 animate-spin rounded-full border-2 border-muted-foreground border-t-primary motion-reduce:animate-none" />
            <p className="text-sm font-medium text-foreground">Соперник отключился</p>
            <p className="text-xs text-muted-foreground">Ожидание переподключения...</p>
          </div>
        </div>
      )}
      <motion.div
        className="mx-auto flex h-full w-full max-w-[1200px] flex-col overflow-hidden"
        animate={
          phase === 'finished'
            ? { scale: 0.985, y: -8, filter: 'blur(6px)' }
            : { scale: 1, y: 0, filter: 'blur(0px)' }
        }
        transition={{ duration: 0.24, ease: RESULT_EASE_OUT }}
      >
        <main
          ref={mainRef}
          className="flex min-h-0 flex-1 flex-col gap-1.5 overflow-hidden px-3 pb-[calc(env(safe-area-inset-bottom)+0.5rem)] pt-2"
        >
          {errorMessage && (
            <p className="rounded-lg bg-destructive/20 px-3 py-2 text-sm text-destructive">
              {errorMessage}
            </p>
          )}
          <div className="flex items-center justify-between gap-2 px-1 md:px-3 md:py-1">
            <div className={cn('min-w-0 flex-1', getBorderClass('score'))}>
              <p className="truncate text-sm font-semibold text-foreground md:text-lg">
                {score1} : {score2}
                {opponentName ? ` · ${opponentName}` : ''}
              </p>
            </div>
            <div className="flex shrink-0 items-center gap-1.5 md:gap-2">
              <div
                className={cn(
                  'relative overflow-hidden rounded-full px-2.5 py-0.5 text-[11px] font-semibold md:px-4 md:py-1 md:text-sm',
                  phase === 'finishing'
                    ? 'border border-amber-300/30 bg-amber-500/15 text-amber-100'
                    : myTurn
                      ? 'bg-primary text-primary-foreground turn-shimmer'
                      : 'bg-muted text-muted-foreground',
                  getBorderClass('turn'),
                )}
              >
                {phase === 'finishing' ? 'Результат...' : myTurn ? 'Ваш ход' : 'Ход соперника'}
              </div>
              <div className={cn('rounded-full', getBorderClass('rules'))}>
                <Button
                  variant="ghost"
                  size="icon-sm"
                  className="rounded-full text-muted-foreground md:h-9 md:w-9"
                  onClick={() => setShowRules(true)}
                  aria-label="Правила игры"
                >
                  <ScrollText className="h-4 w-4 md:h-5 md:w-5" />
                </Button>
              </div>
              {(matchType === 'bot' || vs_bot) && (
                <div className={cn('rounded-full', getBorderClass('hint'))}>
                  <Button
                    variant="ghost"
                    size="icon-sm"
                    className="rounded-full text-amber-400 md:h-9 md:w-9"
                    onClick={handleRequestHint}
                    disabled={!myTurn}
                    aria-label="Подсказка"
                  >
                    <Lightbulb className="h-4 w-4 md:h-5 md:w-5" />
                  </Button>
                </div>
              )}
              <div className={cn('rounded-full', getBorderClass('surrender'))}>
                <Button
                  variant="ghost"
                  size="icon-sm"
                  className="rounded-full text-destructive md:h-9 md:w-9"
                  onClick={() => setShowSurrenderModal(true)}
                  disabled={phase !== 'playing' && phase !== 'finishing'}
                  aria-label="Сдаться"
                >
                  <Flag className="h-4 w-4 md:h-5 md:w-5" />
                </Button>
              </div>
            </div>
          </div>

          <DragDropProvider
            sensors={GAME_POINTER_SENSORS}
            onDragStart={handleDragStart}
            onDragOver={handleDragOver}
            onDragEnd={handleDragEnd}
          >
            <div className="flex min-h-0 flex-1 flex-col gap-1.5" style={{ touchAction: 'none' }}>
              {/* Grid (centered) */}
              <div className={cn('flex justify-center px-1', getBorderClass('grid'))}>
                <GameGrid
                  value={flatBoard}
                  onCellClick={myTurn ? handleCellClick : undefined}
                  compact
                  compactLayout={compactLayout}
                  cellOwners={cellOwners}
                  myPlayerId={myPlayerIdRef.current}
                  cellsClickable={myTurn}
                  recentlyCapturedIndices={recentlyCapturedIndices}
                  flipTrigger={flipTrigger}
                  hintCellIndex={hintCellIndex}
                />
              </div>
              {/* Timer */}
              <TurnCountdown visible={phase === 'playing'} active={myTurn && gameOnboardingDone} paused={showRules && (matchType === 'bot' || vs_bot)} graceMs={2000} onEnd={handleSurrender} />
              {/* Cards */}
              <div className={cn('flex flex-col items-center justify-end gap-1.5', getBorderClass('hand'))}>
                <CardDeck
                  cards={handAsGameCards}
                  selectedCard={selectedCard}
                  activeCardId={activeDraggedCard?.id ?? null}
                  onSelectCard={(card) =>
                    myTurn ? setSelectedCard((prev) => (prev?.id === card.id ? null : card)) : undefined
                  }
                  draggableCards={myTurn}
                  compact
                  compactLayout={compactLayout}
                  isOwn
                  disabled={!myTurn}
                  hintCardId={hintCardId}
                  noOverlap={isDesktop}
                />
              </div>
            </div>

            <DragOverlay dropAnimation={null} className="pointer-events-none z-50">
              {(source) => {
                const card = source.data.card as GameCardData | undefined
                if (!card) return null

                return (
                  <motion.div
                    className="origin-center"
                    animate={{ scale: isOverCell ? 0.55 : 0.75 }}
                    transition={{ type: 'spring', stiffness: 500, damping: 30 }}
                  >
                    <GameCardView card={card} isDragging isOwn />
                  </motion.div>
                )
              }}
            </DragOverlay>
          </DragDropProvider>
        </main>
      </motion.div>

      <AnimatePresence>
        {phase === 'finished' && finishedResult && (
          <motion.div
            className="absolute inset-0 z-60 flex items-center justify-center px-4"
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            exit={{ opacity: 0 }}
            transition={{ duration: 0.24, ease: RESULT_EASE_OUT }}
          >
            <motion.div
              className={cn(
                'absolute inset-0 bg-[radial-gradient(circle_at_top,rgba(255,255,255,0.08),transparent_45%)] bg-linear-to-b backdrop-blur-md',
                resultToneClass,
              )}
              initial={{ opacity: 0 }}
              animate={{ opacity: 1 }}
              exit={{ opacity: 0 }}
              transition={{ duration: 0.24, ease: RESULT_EASE_OUT }}
            />
            <motion.div
              className="relative z-10 w-full max-w-sm rounded-[28px] border border-white/10 bg-background/92 p-6 text-center shadow-[0_24px_80px_rgba(0,0,0,0.35)]"
              initial={{ opacity: 0, y: 18, scale: 0.96 }}
              animate={{ opacity: 1, y: 0, scale: 1 }}
              exit={{ opacity: 0, y: 12, scale: 0.98 }}
              transition={{ duration: 0.28, ease: RESULT_EASE_OUT }}
            >
              <p className="text-[11px] font-semibold uppercase tracking-[0.24em] text-muted-foreground">
                Матч завершён
              </p>
              <h2 className="mt-3 text-3xl font-bold text-foreground">{resultTitle}</h2>
              <p className="mt-3 text-base text-muted-foreground">
                Счёт: {myScore} : {oppScore}
              </p>
              {myDelta !== 0 && (
                <p className="mt-2 text-sm text-muted-foreground">
                  Рейтинг: {myDelta > 0 ? '+' : ''}{myDelta}
                </p>
              )}
              <Button className="mt-6 w-full rounded-2xl" onClick={handleGoHome}>
                На главную
              </Button>
            </motion.div>
          </motion.div>
        )}
      </AnimatePresence>

      <AnimatePresence>
        {showSurrenderModal && (
          <motion.div
            className="absolute inset-0 z-60 flex items-center justify-center px-4"
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            exit={{ opacity: 0 }}
            transition={{ duration: 0.18, ease: RESULT_EASE_OUT }}
          >
            <motion.div
              className="absolute inset-0 bg-background/60 backdrop-blur-sm"
              onClick={() => setShowSurrenderModal(false)}
            />
            <motion.div
              className="relative z-10 w-full max-w-xs rounded-[24px] border border-white/10 bg-background/95 p-6 text-center shadow-[0_24px_80px_rgba(0,0,0,0.35)]"
              initial={{ opacity: 0, y: 16, scale: 0.96 }}
              animate={{ opacity: 1, y: 0, scale: 1 }}
              exit={{ opacity: 0, y: 10, scale: 0.98 }}
              transition={{ duration: 0.22, ease: RESULT_EASE_OUT }}
            >
              <p className="text-base font-bold text-foreground">Сдаться?</p>
              <p className="mt-2 text-sm text-muted-foreground">Матч завершится поражением.</p>
              <div className="mt-5 flex gap-2">
                <Button
                  variant="secondary"
                  className="flex-1 rounded-2xl"
                  onClick={() => setShowSurrenderModal(false)}
                >
                  Отмена
                </Button>
                <Button
                  variant="destructive"
                  className="flex-1 rounded-2xl"
                  onClick={() => { setShowSurrenderModal(false); handleSurrender() }}
                >
                  Сдаться
                </Button>
              </div>
            </motion.div>
          </motion.div>
        )}
      </AnimatePresence>

      <GameRulesModal isOpen={showRules} onClose={() => setShowRules(false)} />
    </div>
  )
}
