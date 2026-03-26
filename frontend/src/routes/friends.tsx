import { useEffect, useRef, useState } from 'react'
import { createFileRoute, useNavigate } from '@tanstack/react-router'
import type { Socket } from 'socket.io-client'
import { Button } from '#/components/ui/button'
import { Input } from '#/components/ui/input'
import {
  getToken,
  getStoredPlayer,
  getFriends,
  getIncomingFriendRequests,
  getOutgoingFriendRequests,
  cancelFriendRequest,
  removeFriend,
} from '#/lib/api'
import {
  createGameSocket,
  emitSendFriendRequest,
  emitAcceptFriendRequest,
  emitDeclineFriendRequest,
  emitSendFriendChallenge,
  emitAcceptFriendChallenge,
  emitDeclineFriendChallenge,
  emitCancelFriendChallenge,
  emitListFriendChallenges,
  GameSocketEvents,
} from '#/lib/socket'
import type { Friend, FriendRequest, FriendChallenge, MatchFoundPayload } from '#/types/api'

export const Route = createFileRoute('/friends')({
  component: FriendsPage,
})

function FriendsPage() {
  const navigate = useNavigate()
  const socketRef = useRef<Socket | null>(null)

  const [friends, setFriends] = useState<Friend[]>([])
  const [incoming, setIncoming] = useState<FriendRequest[]>([])
  const [outgoing, setOutgoing] = useState<FriendRequest[]>([])
  const [challenges, setChallenges] = useState<FriendChallenge[]>([])
  const [loading, setLoading] = useState(true)
  const [tab, setTab] = useState<'friends' | 'requests'>('friends')

  // Add friend form
  const [addValue, setAddValue] = useState('')
  const [addLoading, setAddLoading] = useState(false)
  const [addError, setAddError] = useState<string | null>(null)
  const [addSuccess, setAddSuccess] = useState(false)

  // Per-friend action loading states
  const [actionLoading, setActionLoading] = useState<Record<string, boolean>>({})

  const myPlayer = getStoredPlayer()

  // Load REST data on mount
  useEffect(() => {
    setLoading(true)
    Promise.all([getFriends(), getIncomingFriendRequests(), getOutgoingFriendRequests()])
      .then(([f, inc, out]) => {
        setFriends(f)
        setIncoming(inc)
        setOutgoing(out)
      })
      .catch(() => {})
      .finally(() => setLoading(false))
  }, [])

  // Socket for real-time challenges
  useEffect(() => {
    const token = getToken()
    if (!token) {
      navigate({ to: '/' })
      return
    }

    const socket = createGameSocket(token)
    socketRef.current = socket

    socket.on(GameSocketEvents.connect, () => {
      emitListFriendChallenges(socket)
    })

    socket.on(GameSocketEvents.friend_challenges, (list: FriendChallenge[]) => {
      setChallenges(list)
      setActionLoading((prev) => {
        const next = { ...prev }
        Object.keys(next).forEach((k) => {
          if (k.startsWith('challenge_')) delete next[k]
        })
        return next
      })
    })

    socket.on(GameSocketEvents.friend_challenge_received, (challenge: FriendChallenge) => {
      setChallenges((prev) => {
        const exists = prev.some((c) => c.id === challenge.id)
        return exists ? prev : [...prev, challenge]
      })
    })

    socket.on(GameSocketEvents.friend_challenge_updated, (challenge: FriendChallenge) => {
      setChallenges((prev) => prev.map((c) => (c.id === challenge.id ? challenge : c)))
      setActionLoading((prev) => {
        const next = { ...prev }
        Object.keys(next).forEach((k) => {
          if (k.startsWith('challenge_')) delete next[k]
        })
        return next
      })
    })

    socket.on(GameSocketEvents.friend_match_found, (payload: MatchFoundPayload) => {
      sessionStorage.setItem('pending_friendly_match', JSON.stringify(payload))
      navigate({ to: '/game', search: { friendly: true, match_id: payload.match_id } })
    })

    socket.on(GameSocketEvents.friend_request_received, (req: FriendRequest) => {
      setIncoming((prev) => {
        const exists = prev.some((r) => r.id === req.id)
        return exists ? prev : [...prev, req]
      })
    })

    socket.on(GameSocketEvents.friend_request_updated, (req: FriendRequest) => {
      if (req.status === 'pending') {
        // Confirmed outgoing request — add to outgoing list
        setOutgoing((prev) => {
          const exists = prev.some((r) => r.id === req.id)
          return exists ? prev : [...prev, req]
        })
      } else if (req.status === 'accepted') {
        setOutgoing((prev) => prev.filter((r) => r.id !== req.id))
        setIncoming((prev) => prev.filter((r) => r.id !== req.id))
        getFriends().then(setFriends).catch(() => {})
      } else if (req.status === 'declined') {
        setOutgoing((prev) => prev.filter((r) => r.id !== req.id))
        setIncoming((prev) => prev.filter((r) => r.id !== req.id))
      } else if (req.status === 'canceled') {
        setIncoming((prev) => prev.filter((r) => r.id !== req.id))
        setOutgoing((prev) => prev.filter((r) => r.id !== req.id))
      }
    })

    return () => {
      socket.off(GameSocketEvents.connect)
      socket.off(GameSocketEvents.friend_challenges)
      socket.off(GameSocketEvents.friend_challenge_received)
      socket.off(GameSocketEvents.friend_challenge_updated)
      socket.off(GameSocketEvents.friend_match_found)
      socket.off(GameSocketEvents.friend_request_received)
      socket.off(GameSocketEvents.friend_request_updated)
      socket.disconnect()
      socketRef.current = null
    }
  }, [navigate])

  const handleAddFriend = (e: React.FormEvent) => {
    e.preventDefault()
    const username = addValue.trim()
    if (!username) return
    const socket = socketRef.current
    if (!socket) return
    setAddError(null)
    setAddSuccess(false)
    setAddLoading(true)

    const onUpdated = (req: FriendRequest) => {
      if (req.status === 'pending') {
        setAddValue('')
        setAddSuccess(true)
        setTimeout(() => setAddSuccess(false), 3000)
      }
      setAddLoading(false)
      socket.off(GameSocketEvents.friend_request_updated, onUpdated)
      socket.off(GameSocketEvents.error, onError)
    }
    const onError = (payload: { message?: string }) => {
      setAddError(payload.message ?? 'Ошибка')
      setAddLoading(false)
      socket.off(GameSocketEvents.friend_request_updated, onUpdated)
      socket.off(GameSocketEvents.error, onError)
    }

    socket.once(GameSocketEvents.friend_request_updated, onUpdated)
    socket.once(GameSocketEvents.error, onError)
    emitSendFriendRequest(socket, { username })
  }

  const handleAcceptRequest = (requestId: number) => {
    const socket = socketRef.current
    if (!socket) return
    setActionLoading((s) => ({ ...s, [`req_${requestId}`]: true }))
    emitAcceptFriendRequest(socket, { request_id: requestId })
    // friend_request_updated will fire and update the lists
    setActionLoading((s) => ({ ...s, [`req_${requestId}`]: false }))
  }

  const handleDeclineRequest = (requestId: number) => {
    const socket = socketRef.current
    if (!socket) return
    setActionLoading((s) => ({ ...s, [`req_${requestId}`]: true }))
    emitDeclineFriendRequest(socket, { request_id: requestId })
    setActionLoading((s) => ({ ...s, [`req_${requestId}`]: false }))
  }

  const handleCancelRequest = async (requestId: number) => {
    setActionLoading((s) => ({ ...s, [`req_${requestId}`]: true }))
    try {
      await cancelFriendRequest(requestId)
      setOutgoing((prev) => prev.filter((r) => r.id !== requestId))
    } catch (err) {
      console.error(err)
    } finally {
      setActionLoading((s) => ({ ...s, [`req_${requestId}`]: false }))
    }
  }

  const handleRemoveFriend = async (friendUsername: string) => {
    setActionLoading((s) => ({ ...s, [`friend_${friendUsername}`]: true }))
    try {
      await removeFriend(friendUsername)
      setFriends((prev) => prev.filter((f) => f.username !== friendUsername))
    } catch (err) {
      console.error(err)
    } finally {
      setActionLoading((s) => ({ ...s, [`friend_${friendUsername}`]: false }))
    }
  }

  const handleChallengeFriend = (friendPartyRk: number) => {
    const socket = socketRef.current
    if (!socket) return
    setActionLoading((s) => ({ ...s, [`challenge_${friendPartyRk}`]: true }))
    socket.once(GameSocketEvents.error, () => {
      setActionLoading((s) => ({ ...s, [`challenge_${friendPartyRk}`]: false }))
    })
    emitSendFriendChallenge(socket, { friend_party_rk: friendPartyRk })
  }

  const handleAcceptChallenge = (challengeId: number) => {
    const socket = socketRef.current
    if (!socket) return
    emitAcceptFriendChallenge(socket, { challenge_id: challengeId })
  }

  const handleDeclineChallenge = (challengeId: number) => {
    const socket = socketRef.current
    if (!socket) return
    emitDeclineFriendChallenge(socket, { challenge_id: challengeId })
  }

  const handleCancelChallenge = (challengeId: number) => {
    const socket = socketRef.current
    if (!socket) return
    emitCancelFriendChallenge(socket, { challenge_id: challengeId })
  }

  // Challenges where I am the receiver and status is pending
  const pendingIncomingChallenges = challenges.filter(
    (c) => c.status === 'pending' && c.challenged.id === myPlayer?.id,
  )

  // Per-friend outgoing pending challenges
  const outgoingChallengeByFriend = (friendId: number) =>
    challenges.find(
      (c) => c.status === 'pending' && c.challenger.id === myPlayer?.id && c.challenged.id === friendId,
    )

  const requestsCount = incoming.length + outgoing.length

  return (
    <main className="min-h-dvh px-4 py-6 text-[#1f1f24] dark:text-foreground">
      <div className="mx-auto w-full max-w-[420px] flex flex-col gap-4 py-4">

        {/* Header */}
        <div className="flex items-center gap-3">
          <button
            type="button"
            onClick={() => navigate({ to: '/' })}
            className="flex size-10 cursor-pointer items-center justify-center rounded-2xl border border-black/8 dark:border-white/10 bg-white dark:bg-card text-[#7c8188] dark:text-muted-foreground shadow-sm hover:bg-[#f5f5f5] dark:hover:bg-muted"
          >
            ←
          </button>
          <h1 className="text-2xl font-bold tracking-[-0.03em]">Друзья</h1>
        </div>

        {/* Add friend form */}
        <section className="rounded-[28px] border border-black/6 dark:border-white/8 bg-white dark:bg-card shadow-[0_8px_30px_rgba(27,31,35,0.06)] dark:shadow-[0_8px_30px_rgba(0,0,0,0.3)] px-5 py-5">
          <p className="text-sm font-semibold text-[#7c8188] dark:text-muted-foreground mb-3">Добавить друга</p>
          <form className="flex gap-2" onSubmit={handleAddFriend}>
            <Input
              type="text"
              placeholder="Логин игрока"
              value={addValue}
              onChange={(e) => setAddValue(e.target.value)}
              className="min-h-11 rounded-2xl px-4 flex-1"
            />
            <Button
              type="submit"
              disabled={!addValue.trim() || addLoading}
              className="h-11 rounded-2xl px-5 font-semibold"
            >
              {addLoading ? '...' : 'Отправить'}
            </Button>
          </form>
          {addError && <p className="mt-2 text-sm text-destructive">{addError}</p>}
          {addSuccess && <p className="mt-2 text-sm text-[#2e7d32]">Заявка отправлена!</p>}
        </section>

        {/* Incoming challenges banner */}
        {pendingIncomingChallenges.length > 0 && (
          <section className="rounded-[28px] border border-[#f59e0b]/30 bg-[#fffbeb] shadow-[0_8px_30px_rgba(27,31,35,0.06)] px-5 py-5">
            <p className="text-sm font-bold text-[#92400e] mb-3">Входящие вызовы</p>
            <div className="space-y-3">
              {pendingIncomingChallenges.map((c) => (
                <div key={c.id} className="flex items-center gap-3">
                  <div className="flex size-9 shrink-0 items-center justify-center rounded-full bg-[#fef3c7]">
                    <span className="text-xs font-bold text-[#92400e]">
                      {c.challenger.username.slice(0, 2).toUpperCase()}
                    </span>
                  </div>
                  <div className="flex-1 min-w-0">
                    <p className="text-sm font-semibold truncate">{c.challenger.username}</p>
                    <p className="text-xs text-[#7c8188] dark:text-muted-foreground">вызывает тебя на бой</p>
                  </div>
                  <div className="flex gap-2 shrink-0">
                    <Button
                      type="button"
                      className="h-9 rounded-xl px-3 text-xs font-bold bg-[#2e7d32] hover:bg-[#1b5e20]"
                      onClick={() => handleAcceptChallenge(c.id)}
                    >
                      Принять
                    </Button>
                    <Button
                      type="button"
                      variant="secondary"
                      className="h-9 rounded-xl px-3 text-xs border border-black/10"
                      onClick={() => handleDeclineChallenge(c.id)}
                    >
                      Отклонить
                    </Button>
                  </div>
                </div>
              ))}
            </div>
          </section>
        )}

        {/* Tabs */}
        <div className="flex gap-1 rounded-2xl bg-[#f1f3f5] dark:bg-muted p-1">
          <button
            type="button"
            className={
              'flex-1 cursor-pointer rounded-xl py-2 text-sm font-semibold transition-colors ' +
              (tab === 'friends'
                ? 'bg-white dark:bg-card text-[#1f1f24] dark:text-foreground shadow-sm'
                : 'text-[#7c8188] dark:text-muted-foreground hover:text-[#1f1f24] dark:hover:text-foreground')
            }
            onClick={() => setTab('friends')}
          >
            Друзья {friends.length > 0 && `(${friends.length})`}
          </button>
          <button
            type="button"
            className={
              'flex-1 cursor-pointer rounded-xl py-2 text-sm font-semibold transition-colors ' +
              (tab === 'requests'
                ? 'bg-white dark:bg-card text-[#1f1f24] dark:text-foreground shadow-sm'
                : 'text-[#7c8188] dark:text-muted-foreground hover:text-[#1f1f24] dark:hover:text-foreground')
            }
            onClick={() => setTab('requests')}
          >
            Заявки {requestsCount > 0 && `(${requestsCount})`}
          </button>
        </div>

        {/* Friends tab */}
        {tab === 'friends' && (
          <section className="rounded-[28px] border border-black/6 dark:border-white/8 bg-white dark:bg-card shadow-[0_8px_30px_rgba(27,31,35,0.06)] dark:shadow-[0_8px_30px_rgba(0,0,0,0.3)] px-5 py-5">
            {loading ? (
              <p className="text-center text-sm text-[#7c8188] dark:text-muted-foreground">Загрузка...</p>
            ) : friends.length === 0 ? (
              <p className="text-center text-sm text-[#7c8188] dark:text-muted-foreground">У вас пока нет друзей</p>
            ) : (
              <div className="space-y-1">
                {friends.map((friend) => {
                  const pendingChallenge = outgoingChallengeByFriend(friend.id)
                  const isChallenging = actionLoading[`challenge_${friend.party_rk}`]
                  const isRemoving = actionLoading[`friend_${friend.party_rk}`]
                  return (
                    <div key={friend.id} className="rounded-2xl px-3 py-3 hover:bg-[#f5f5f5] dark:hover:bg-muted transition-colors">
                      <div className="flex items-center gap-3">
                        <div className="flex size-10 shrink-0 items-center justify-center rounded-full bg-[#f1f3f5] dark:bg-muted">
                          <span className="text-xs font-bold text-[#7c8188] dark:text-muted-foreground">
                            {friend.username.slice(0, 2).toUpperCase()}
                          </span>
                        </div>
                        <div className="flex-1 min-w-0">
                          <p className="text-sm font-semibold truncate">{friend.username}</p>
                          <p className="text-xs text-[#7c8188] dark:text-muted-foreground">
                            {friend.league} · {friend.rating}
                          </p>
                        </div>
                        <div className="flex gap-2 shrink-0">
                          {pendingChallenge ? (
                            <Button
                              type="button"
                              variant="secondary"
                              className="h-8 rounded-xl px-3 text-xs border border-black/10 text-[#7c8188]"
                              onClick={() => handleCancelChallenge(pendingChallenge.id)}
                            >
                              Отменить вызов
                            </Button>
                          ) : (
                            <Button
                              type="button"
                              variant="secondary"
                              disabled={isChallenging}
                              className="h-8 rounded-xl px-3 text-xs border border-black/10 bg-[#eef6ff] text-[#1a5fb4] hover:bg-[#ddeeff]"
                              onClick={() => handleChallengeFriend(friend.party_rk)}
                            >
                              {isChallenging ? (
                                <span className="inline-flex items-center gap-1.5">
                                  <span className="size-3.5 shrink-0 animate-spin rounded-full border-2 border-[#1a5fb4]/30 border-t-[#1a5fb4]" />
                                  Отправка...
                                </span>
                              ) : (
                                'Вызвать'
                              )}
                            </Button>
                          )}
                          <Button
                            type="button"
                            variant="secondary"
                            disabled={isRemoving}
                            className="h-8 rounded-xl px-3 text-xs border border-black/10 text-[#7c8188] hover:text-[#e53935] hover:border-[#e53935]/20 hover:bg-[#ffeaea]"
                            onClick={() => handleRemoveFriend(friend.username)}
                          >
                            {isRemoving ? '...' : 'Удалить'}
                          </Button>
                        </div>
                      </div>
                    </div>
                  )
                })}
              </div>
            )}
          </section>
        )}

        {/* Requests tab */}
        {tab === 'requests' && (
          <section className="rounded-[28px] border border-black/6 dark:border-white/8 bg-white dark:bg-card shadow-[0_8px_30px_rgba(27,31,35,0.06)] dark:shadow-[0_8px_30px_rgba(0,0,0,0.3)] px-5 py-5">
            {loading ? (
              <p className="text-center text-sm text-[#7c8188] dark:text-muted-foreground">Загрузка...</p>
            ) : (
              <>
                {incoming.length > 0 && (
                  <div className="mb-5">
                    <p className="text-xs font-bold uppercase tracking-wide text-[#7c8188] dark:text-muted-foreground mb-3">Входящие</p>
                    <div className="space-y-1">
                      {incoming.map((req) => {
                        const busy = actionLoading[`req_${req.id}`]
                        return (
                          <div key={req.id} className="flex items-center gap-3 rounded-2xl px-3 py-3 hover:bg-[#f5f5f5] dark:hover:bg-muted">
                            <div className="flex size-10 shrink-0 items-center justify-center rounded-full bg-[#f1f3f5] dark:bg-muted">
                              <span className="text-xs font-bold text-[#7c8188] dark:text-muted-foreground">
                                {req.sender.username.slice(0, 2).toUpperCase()}
                              </span>
                            </div>
                            <div className="flex-1 min-w-0">
                              <p className="text-sm font-semibold truncate">{req.sender.username}</p>
                              <p className="text-xs text-[#7c8188] dark:text-muted-foreground">{req.sender.league} · {req.sender.rating}</p>
                            </div>
                            <div className="flex gap-2 shrink-0">
                              <Button
                                type="button"
                                disabled={busy}
                                className="h-8 rounded-xl px-3 text-xs font-bold"
                                onClick={() => handleAcceptRequest(req.id)}
                              >
                                {busy ? '...' : 'Принять'}
                              </Button>
                              <Button
                                type="button"
                                variant="secondary"
                                disabled={busy}
                                className="h-8 rounded-xl px-3 text-xs border border-black/10"
                                onClick={() => handleDeclineRequest(req.id)}
                              >
                                {busy ? '...' : 'Отклонить'}
                              </Button>
                            </div>
                          </div>
                        )
                      })}
                    </div>
                  </div>
                )}

                {outgoing.length > 0 && (
                  <div>
                    <p className="text-xs font-bold uppercase tracking-wide text-[#7c8188] dark:text-muted-foreground mb-3">Исходящие</p>
                    <div className="space-y-1">
                      {outgoing.map((req) => {
                        const busy = actionLoading[`req_${req.id}`]
                        return (
                          <div key={req.id} className="flex items-center gap-3 rounded-2xl px-3 py-3 hover:bg-[#f5f5f5] dark:hover:bg-muted">
                            <div className="flex size-10 shrink-0 items-center justify-center rounded-full bg-[#f1f3f5] dark:bg-muted">
                              <span className="text-xs font-bold text-[#7c8188] dark:text-muted-foreground">
                                {req.receiver.username.slice(0, 2).toUpperCase()}
                              </span>
                            </div>
                            <div className="flex-1 min-w-0">
                              <p className="text-sm font-semibold truncate">{req.receiver.username}</p>
                              <p className="text-xs text-[#7c8188] dark:text-muted-foreground">{req.receiver.league} · {req.receiver.rating}</p>
                            </div>
                            <Button
                              type="button"
                              variant="secondary"
                              disabled={busy}
                              className="h-8 rounded-xl px-3 text-xs border border-black/10 shrink-0"
                              onClick={() => handleCancelRequest(req.id)}
                            >
                              {busy ? '...' : 'Отменить'}
                            </Button>
                          </div>
                        )
                      })}
                    </div>
                  </div>
                )}

                {incoming.length === 0 && outgoing.length === 0 && (
                  <p className="text-center text-sm text-[#7c8188] dark:text-muted-foreground">Нет активных заявок</p>
                )}
              </>
            )}
          </section>
        )}
      </div>
    </main>
  )
}
