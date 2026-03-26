import { useEffect, useRef, useState } from 'react'
import type { Socket } from 'socket.io-client'
import {
  createGameSocket,
  emitAcceptFriendChallenge,
  emitDeclineFriendChallenge,
  emitListFriendChallenges,
  emitAcceptFriendRequest,
  emitDeclineFriendRequest,
  GameSocketEvents,
} from '#/lib/socket'
import type { FriendChallenge, FriendRequest, MatchFoundPayload } from '#/types/api'

export function useFriendChallengeListener(token: string | null) {
  const [challenge, setChallenge] = useState<FriendChallenge | null>(null)
  const [friendRequest, setFriendRequest] = useState<FriendRequest | null>(null)
  const socketRef = useRef<Socket | null>(null)
  const onMatchFoundRef = useRef<((payload: MatchFoundPayload) => void) | null>(null)

  useEffect(() => {
    if (!token) return

    const socket = createGameSocket(token)
    socketRef.current = socket

    socket.on(GameSocketEvents.connect, () => {
      emitListFriendChallenges(socket)
    })

    socket.on(GameSocketEvents.friend_challenges, (list: FriendChallenge[]) => {
      const pending = list.find((c) => c.status === 'pending')
      setChallenge(pending ?? null)
    })

    socket.on(GameSocketEvents.friend_challenge_received, (incoming: FriendChallenge) => {
      setChallenge((prev) => (prev === null ? incoming : prev))
    })

    socket.on(GameSocketEvents.friend_challenge_updated, (updated: FriendChallenge) => {
      setChallenge((prev) => {
        if (prev?.id !== updated.id) return prev
        return updated.status === 'pending' ? updated : null
      })
    })

    socket.on(GameSocketEvents.friend_match_found, (payload: MatchFoundPayload) => {
      setChallenge(null)
      onMatchFoundRef.current?.(payload)
    })

    socket.on(GameSocketEvents.friend_request_received, (incoming: FriendRequest) => {
      setFriendRequest((prev) => (prev === null ? incoming : prev))
    })

    socket.on(GameSocketEvents.friend_request_updated, (updated: FriendRequest) => {
      setFriendRequest((prev) => {
        if (prev?.id !== updated.id) return prev
        return updated.status === 'pending' ? updated : null
      })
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
  }, [token])

  const accept = (challengeId: number) => {
    const socket = socketRef.current
    if (!socket) return
    emitAcceptFriendChallenge(socket, { challenge_id: challengeId })
  }

  const decline = (challengeId: number) => {
    const socket = socketRef.current
    if (!socket) return
    emitDeclineFriendChallenge(socket, { challenge_id: challengeId })
    setChallenge(null)
  }

  const dismiss = () => setChallenge(null)

  const onMatchFound = (cb: (payload: MatchFoundPayload) => void) => {
    onMatchFoundRef.current = cb
  }

  const acceptFriendRequest = (requestId: number) => {
    const socket = socketRef.current
    if (!socket) return
    emitAcceptFriendRequest(socket, { request_id: requestId })
    setFriendRequest(null)
  }

  const declineFriendRequest = (requestId: number) => {
    const socket = socketRef.current
    if (!socket) return
    emitDeclineFriendRequest(socket, { request_id: requestId })
    setFriendRequest(null)
  }

  return { challenge, accept, decline, onMatchFound, dismiss, friendRequest, acceptFriendRequest, declineFriendRequest }
}
