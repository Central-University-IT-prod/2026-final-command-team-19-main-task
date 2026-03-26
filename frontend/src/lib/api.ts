import type {
  Card,
  CollectionCard,
  Deck,
  Friend,
  FriendRequest,
  HandCard,
  LeaderboardEntry,
  LoginResponse,
  MatchHistoryEntry,
  PathOfGlory,
  Player,
  PlayerStats,
  Season,
  SetOpenResponse,
  ShopSetsResponse,
  DailyPackStatus,
  DailyPackResponse,
} from '#/types/api'
import type { GameCardData } from '#/types/card'

const RAW_API_URL = import.meta.env.VITE_API_URL as string | undefined
export const TOKEN_KEY = 'access_token'
const PLAYER_KEY = 'player'

function normalizeApiUrl(value: string | undefined): string {
  const trimmed = value?.trim()
  if (!trimmed) return ''
  return trimmed.replace(/\/+$/, '')
}

const DEV_API_URL = 'http://localhost:8000'

export function getApiUrl(): string {
  if (import.meta.env.DEV) {
    return DEV_API_URL
  }
  return normalizeApiUrl(RAW_API_URL)
}

export function getToken(): string | null {
  if (typeof window === 'undefined') return null
  return window.localStorage.getItem(TOKEN_KEY)
}

export function setToken(token: string): void {
  if (typeof window === 'undefined') return
  window.localStorage.setItem(TOKEN_KEY, token)
  window.dispatchEvent(new Event('auth-change'))
}

export function clearToken(): void {
  if (typeof window === 'undefined') return
  window.localStorage.removeItem(TOKEN_KEY)
  window.localStorage.removeItem(PLAYER_KEY)
  window.dispatchEvent(new Event('auth-change'))
}

export function getStoredPlayer(): Player | null {
  if (typeof window === 'undefined') return null
  try {
    const raw = window.localStorage.getItem(PLAYER_KEY)
    if (!raw) return null
    return JSON.parse(raw) as Player
  } catch {
    return null
  }
}

export function setStoredPlayer(player: Player): void {
  if (typeof window === 'undefined') return
  window.localStorage.setItem(PLAYER_KEY, JSON.stringify(player))
}

export function patchStoredPlayer(patch: Partial<Player>): void {
  const stored = getStoredPlayer()
  if (!stored) return
  setStoredPlayer({ ...stored, ...patch })
}

async function getErrorMessage(res: Response): Promise<string> {
  const contentType = res.headers.get('content-type') ?? ''

  if (contentType.includes('application/json')) {
    try {
      const data = (await res.json()) as { detail?: unknown; message?: unknown }
      if (typeof data.detail === 'string') return data.detail
      if (typeof data.message === 'string') return data.message
      return JSON.stringify(data)
    } catch {
      return `HTTP ${res.status}`
    }
  }

  const text = await res.text()
  if (!text) return `HTTP ${res.status}`

  try {
    const data = JSON.parse(text) as { detail?: unknown; message?: unknown }
    if (typeof data.detail === 'string') return data.detail
    if (typeof data.message === 'string') return data.message
  } catch {
    // Keep plain text errors intact.
  }

  return text
}

async function request<T>(
  path: string,
  options: RequestInit & { skipAuth?: boolean } = {}
): Promise<T> {
  const { skipAuth, ...init } = options
  const url = `${getApiUrl()}${path}`
  const headers: HeadersInit = {
    'Content-Type': 'application/json',
    ...((init.headers as Record<string, string>) ?? {}),
  }
  if (!skipAuth) {
    const token = getToken()
    if (token) headers['Authorization'] = `Bearer ${token}`
  }
  const res = await fetch(url, { ...init, headers })
  if (res.status === 401) {
    clearToken()
    throw new Error('Unauthorized')
  }
  if (!res.ok) {
    throw new Error(await getErrorMessage(res))
  }
  if (res.status === 204) return undefined as T
  return res.json() as Promise<T>
}

/** POST /api/v1/auth/login */
export async function login(partyRk: number): Promise<LoginResponse> {
  const data = await request<LoginResponse>('/api/v1/auth/login', {
    method: 'POST',
    body: JSON.stringify({ party_rk: partyRk }),
    skipAuth: true,
  })
  setToken(data.access_token)
  setStoredPlayer(data.player)
  return data
}

/** POST /api/v1/auth/login-credentials → resolve party_rk → POST /api/v1/auth/login */
export async function loginWithCredentials(username: string, password: string): Promise<LoginResponse> {
  const { party_rk } = await request<{ party_rk: number }>('/api/v1/auth/login-credentials', {
    method: 'POST',
    body: JSON.stringify({ username, password }),
    skipAuth: true,
  })
  return login(party_rk)
}

/** GET /api/v1/auth/me */
export async function getMe(): Promise<Player> {
  return request<Player>('/api/v1/auth/me')
}

/** GET /api/v1/stats/me */
export async function getMyStats(): Promise<PlayerStats> {
  return request<PlayerStats>('/api/v1/stats/me')
}

/** GET /api/v1/stats/me/history */
export async function getMyMatchHistory(limit = 20, offset = 0): Promise<MatchHistoryEntry[]> {
  return request<MatchHistoryEntry[]>(
    `/api/v1/stats/me/history?limit=${limit}&offset=${offset}`,
  )
}

/** GET /api/v1/cards/decks/active */
export async function getActiveDeck(): Promise<Deck> {
  return request<Deck>('/api/v1/cards/decks/active')
}

/** GET /api/v1/cards/decks/my */
export async function getMyDecks(): Promise<Deck[]> {
  return request<Deck[]>('/api/v1/cards/decks/my')
}

/** GET /api/v1/cards/collection */
export async function getMyCollection(): Promise<CollectionCard[]> {
  return request<CollectionCard[]>('/api/v1/cards/collection')
}

/** POST /api/v1/shop/cards/:instanceId/dissolve */
export async function dissolveCard(instanceId: string): Promise<{
  instance_id: string
  card_id: number
  currency_earned: number
  new_balance: number
  replacement_instance_id: string | null
}> {
  return request(`/api/v1/shop/cards/${instanceId}/dissolve`, { method: 'POST' })
}

/** GET /api/v1/shop/dissolve-config */
export async function getDissolveConfig(): Promise<{
  common: number
  rare: number
  epic: number
  legendary: number
}> {
  return request('/api/v1/shop/dissolve-config')
}

/** PUT /api/v1/cards/decks/:deckId */
export async function updateDeck(
  deckId: number,
  body: { name?: string; card_ids?: number[] },
): Promise<Deck> {
  return request<Deck>(`/api/v1/cards/decks/${deckId}`, {
    method: 'PUT',
    body: JSON.stringify(body),
  })
}

/** GET /api/v1/seasons/current */
export async function getCurrentSeason(): Promise<Season> {
  return request('/api/v1/seasons/current', { skipAuth: true })
}

/** GET /api/v1/leaderboard/ */
export async function getLeaderboard(limit = 50, offset = 0): Promise<LeaderboardEntry[]> {
  return request<LeaderboardEntry[]>(`/api/v1/leaderboard/?limit=${limit}&offset=${offset}`)
}

/** GET /api/v1/shop/sets */
export async function getShopSets(): Promise<ShopSetsResponse> {
  return request<ShopSetsResponse>('/api/v1/shop/sets')
}

/** POST /api/v1/shop/sets/{setId}/open */
export async function openShopSet(setId: number): Promise<SetOpenResponse> {
  return request<SetOpenResponse>(`/api/v1/shop/sets/${setId}/open`, {
    method: 'POST',
    body: JSON.stringify({}),
  })
}

/** GET /api/v1/shop/daily-pack/status */
export async function getDailyPackStatus(): Promise<DailyPackStatus> {
  return request<DailyPackStatus>('/api/v1/shop/daily-pack/status')
}

/** POST /api/v1/shop/daily-pack */
export async function claimDailyPack(): Promise<DailyPackResponse> {
  return request<DailyPackResponse>('/api/v1/shop/daily-pack', { method: 'POST' })
}

/** GET /api/v1/friends/ */
export async function getFriends(): Promise<Friend[]> {
  return request<Friend[]>('/api/v1/friends/')
}

/** POST /api/v1/friends/requests */
export async function sendFriendRequest(username: string): Promise<FriendRequest> {
  return request<FriendRequest>('/api/v1/friends/requests', {
    method: 'POST',
    body: JSON.stringify({ username }),
  })
}

/** GET /api/v1/friends/requests/incoming */
export async function getIncomingFriendRequests(): Promise<FriendRequest[]> {
  return request<FriendRequest[]>('/api/v1/friends/requests/incoming')
}

/** GET /api/v1/friends/requests/outgoing */
export async function getOutgoingFriendRequests(): Promise<FriendRequest[]> {
  return request<FriendRequest[]>('/api/v1/friends/requests/outgoing')
}

/** POST /api/v1/friends/requests/{request_id}/accept */
export async function acceptFriendRequest(requestId: number): Promise<Friend> {
  return request<Friend>(`/api/v1/friends/requests/${requestId}/accept`, { method: 'POST' })
}

/** POST /api/v1/friends/requests/{request_id}/decline */
export async function declineFriendRequest(requestId: number): Promise<FriendRequest> {
  return request<FriendRequest>(`/api/v1/friends/requests/${requestId}/decline`, { method: 'POST' })
}

/** DELETE /api/v1/friends/requests/{request_id} */
export async function cancelFriendRequest(requestId: number): Promise<FriendRequest> {
  return request<FriendRequest>(`/api/v1/friends/requests/${requestId}`, { method: 'DELETE' })
}

/** DELETE /api/v1/friends/{username} */
export async function removeFriend(username: string): Promise<void> {
  return request<void>(`/api/v1/friends/${username}`, { method: 'DELETE' })
}

/** GET /api/v1/path-of-glory */
export async function getPathOfGlory(): Promise<PathOfGlory> {
  return request<PathOfGlory>('/api/v1/path-of-glory')
}

/** Map API Card or HandCard to GameCardData for UI components */
export function apiCardToGameCard(
  card: Card | HandCard
): GameCardData {
  const id = 'id' in card ? card.id : card.card_id
  return {
    id: String(id),
    name: card.name,
    strengthTop: card.top,
    strengthRight: card.right,
    strengthBottom: card.bottom,
    strengthLeft: card.left,
    suit: card.category ?? '',
    image: card.image_url ?? '',
    description: card.description ?? '',
    rarity:
      (card.rarity as GameCardData['rarity']) ?? 'common',
  }
}
