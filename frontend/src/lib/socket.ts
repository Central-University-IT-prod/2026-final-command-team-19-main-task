import { io, type Socket } from 'socket.io-client'
import { getApiUrl } from '#/lib/api'
import type {
  MatchFoundPayload,
  MatchFinishedPayload,
  MoveResultPayload,
  GameState,
  HintPayload,
} from '#/types/api'

const WS_PATH = '/ws/socket.io'

export function createGameSocket(token: string): Socket {
  const url = getApiUrl()
  return io(url, {
    path: WS_PATH,
    auth: { token },
    transports: ['websocket'],
    reconnection: true,
    reconnectionAttempts: 10,
    reconnectionDelay: 1000,
    reconnectionDelayMax: 5000,
    timeout: 10000,
  })
}

export type GameSocket = Socket

/** Emit search_match */
export function emitSearchMatch(socket: Socket, options?: { vs_bot?: boolean }): void {
  socket.emit('search_match', options?.vs_bot ? { vs_bot: true } : {})
}

/** Emit cancel_search */
export function emitCancelSearch(socket: Socket): void {
  socket.emit('cancel_search', {})
}

/** Emit make_move */
export function emitMakeMove(
  socket: Socket,
  payload: { match_id: number; card_id: number; row: number; col: number }
): void {
  socket.emit('make_move', payload)
}

/** Emit request_state */
export function emitRequestState(
  socket: Socket,
  payload: { match_id: number }
): void {
  socket.emit('request_state', payload)
}

/** Emit rejoin_match */
export function emitRejoinMatch(
  socket: Socket,
  payload: { match_id: number }
): void {
  socket.emit('rejoin_match', payload)
}

/** Emit surrender (player gives up, match ends) */
export function emitSurrender(
  socket: Socket,
  payload: { match_id: number }
): void {
  socket.emit('surrender', payload)
}

/** Emit request_hint (bot matches only) */
export function emitRequestHint(
  socket: Socket,
  payload: { match_id: number }
): void {
  socket.emit('request_hint', payload)
}

/** Event names for type-safe listeners */
export const GameSocketEvents = {
  connect: 'connect',
  disconnect: 'disconnect',
  connect_error: 'connect_error',
  searching: 'searching',
  match_found: 'match_found',
  move_result: 'move_result',
  match_finished: 'match_finished',
  match_state: 'match_state',
  opponent_disconnected: 'opponent_disconnected',
  opponent_reconnected: 'opponent_reconnected',
  rejoin_success: 'rejoin_success',
  rejoin_failed: 'rejoin_failed',
  match_abandoned: 'match_abandoned',
  error: 'error',
  hint: 'hint',
  friend_match_found: 'friend_match_found',
  friend_challenge_received: 'friend_challenge_received',
  friend_challenge_updated: 'friend_challenge_updated',
  friend_challenges: 'friend_challenges',
  friend_request_received: 'friend_request_received',
  friend_request_updated: 'friend_request_updated',
} as const

export type MatchFoundListener = (payload: MatchFoundPayload) => void
export type MoveResultListener = (payload: MoveResultPayload) => void
export type MatchFinishedListener = (payload: MatchFinishedPayload) => void
export type MatchStateListener = (state: GameState) => void
export type SocketErrorListener = (payload: { message?: string }) => void
export type HintListener = (payload: HintPayload) => void

/** Emit send_friend_request */
export function emitSendFriendRequest(socket: Socket, payload: { username: string }): void {
  socket.emit('send_friend_request', payload)
}

/** Emit send_friend_challenge */
export function emitSendFriendChallenge(socket: Socket, payload: { friend_party_rk: number }): void {
  socket.emit('send_friend_challenge', payload)
}

/** Emit accept_friend_challenge */
export function emitAcceptFriendChallenge(socket: Socket, payload: { challenge_id: number }): void {
  socket.emit('accept_friend_challenge', payload)
}

/** Emit decline_friend_challenge */
export function emitDeclineFriendChallenge(socket: Socket, payload: { challenge_id: number }): void {
  socket.emit('decline_friend_challenge', payload)
}

/** Emit cancel_friend_challenge */
export function emitCancelFriendChallenge(socket: Socket, payload: { challenge_id: number }): void {
  socket.emit('cancel_friend_challenge', payload)
}

/** Emit list_friend_challenges */
export function emitListFriendChallenges(socket: Socket): void {
  socket.emit('list_friend_challenges', {})
}

/** Emit accept_friend_request */
export function emitAcceptFriendRequest(socket: Socket, payload: { request_id: number }): void {
  socket.emit('accept_friend_request', payload)
}

/** Emit decline_friend_request */
export function emitDeclineFriendRequest(socket: Socket, payload: { request_id: number }): void {
  socket.emit('decline_friend_request', payload)
}
