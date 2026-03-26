import { getApiUrl } from './api'
import type { CardRarityApi, CardCategoryApi } from '#/types/api'

const ADMIN_TOKEN_KEY = 'admin_token'

export function getAdminToken(): string | null {
  if (typeof window === 'undefined') return null
  return window.localStorage.getItem(ADMIN_TOKEN_KEY)
}

export function setAdminToken(token: string): void {
  if (typeof window === 'undefined') return
  window.localStorage.setItem(ADMIN_TOKEN_KEY, token)
}

export function clearAdminToken(): void {
  if (typeof window === 'undefined') return
  window.localStorage.removeItem(ADMIN_TOKEN_KEY)
}

async function getErrorMessage(res: Response): Promise<string> {
  try {
    const data = (await res.json()) as { detail?: unknown }
    if (typeof data.detail === 'string') return data.detail
    return JSON.stringify(data)
  } catch {
    return `HTTP ${res.status}`
  }
}

async function adminRequest<T>(
  path: string,
  options: RequestInit = {},
): Promise<T> {
  const url = `${getApiUrl()}${path}`
  const token = getAdminToken()
  const isFormData = options.body instanceof FormData
  const headers: Record<string, string> = {
    ...(isFormData ? {} : { 'Content-Type': 'application/json' }),
    ...((options.headers as Record<string, string>) ?? {}),
  }
  if (token) headers['Authorization'] = `Bearer ${token}`
  const res = await fetch(url, { ...options, headers })
  if (!res.ok) {
    throw new Error(await getErrorMessage(res))
  }
  if (res.status === 204) return undefined as T
  return res.json() as Promise<T>
}

// ── Types ──────────────────────────────────────────────────────────────────

export interface AdminCard {
  id: number
  name: string
  description: string | null
  image_url: string | null
  top: number
  right: number
  bottom: number
  left: number
  rarity: CardRarityApi
  category: CardCategoryApi
  season: number
  is_promo: boolean
}

export interface AdminCardCreate {
  name: string
  rarity: CardRarityApi
  category: CardCategoryApi
  top: number
  right: number
  bottom: number
  left: number
  description?: string | null
  image_url?: string | null
  season?: number
  is_promo?: boolean
}

export interface AdminCardUpdate {
  name?: string
  rarity?: CardRarityApi
  category?: CardCategoryApi
  top?: number
  right?: number
  bottom?: number
  left?: number
  description?: string | null
  image_url?: string | null
  season?: number
  is_promo?: boolean
}

export interface AdminSeasonOut {
  id: number
  number: number
  name: string
  start_date: string
  end_date: string
  is_active: boolean
}

export interface SetConfigOut {
  name: string
  price: number
  common_weight: number
  rare_weight: number
  epic_weight: number
  legendary_weight: number
}

export interface ShopConfigOut {
  set1: SetConfigOut
  set2: SetConfigOut
  set3: SetConfigOut
  set4: SetConfigOut
  updated_at: string
}

export interface RatingConfigOut {
  k_factor: number
  min_delta: number
  max_delta: number
  league_silver_min: number
  league_gold_min: number
  league_platinum_min: number
  league_diamond_min: number
  currency_modifier: number
  currency_min: number
  currency_max: number
  dissolve_common: number
  dissolve_rare: number
  dissolve_epic: number
  dissolve_legendary: number
  season_duration_days: number
  updated_at: string
}

export interface ClusterReward {
  id: number
  cluster: string
  rating_threshold: number
  title: string
  description: string | null
  is_active: boolean
}

export interface AdminOut {
  id: number
  username: string
  is_active: boolean
  created_at: string
}

// ── Auth ───────────────────────────────────────────────────────────────────

export async function adminLogin(username: string, password: string) {
  const data = await adminRequest<{ access_token: string; token_type: string }>(
    '/api/v1/admin/auth/login',
    { method: 'POST', body: JSON.stringify({ username, password }) },
  )
  setAdminToken(data.access_token)
  return data
}

// ── Cards ──────────────────────────────────────────────────────────────────

export async function adminGetCards(params?: {
  search?: string
  rarity?: string
  category?: string
  season?: number
  skip?: number
  limit?: number
}) {
  const q = new URLSearchParams()
  if (params?.search) q.set('search', params.search)
  if (params?.rarity) q.set('rarity', params.rarity)
  if (params?.category) q.set('category', params.category)
  if (params?.season !== undefined) q.set('season', String(params.season))
  if (params?.skip !== undefined) q.set('skip', String(params.skip))
  if (params?.limit !== undefined) q.set('limit', String(params.limit))
  const qs = q.toString() ? `?${q.toString()}` : ''
  return adminRequest<AdminCard[]>(`/api/v1/admin/cards${qs}`)
}

export async function adminCreateCard(data: AdminCardCreate) {
  return adminRequest<AdminCard>('/api/v1/admin/cards', {
    method: 'POST',
    body: JSON.stringify(data),
  })
}

export async function adminUpdateCard(id: number, data: AdminCardUpdate) {
  return adminRequest<AdminCard>(`/api/v1/admin/cards/${id}`, {
    method: 'PUT',
    body: JSON.stringify(data),
  })
}

export async function adminDeleteCard(id: number) {
  return adminRequest<void>(`/api/v1/admin/cards/${id}`, { method: 'DELETE' })
}

// ── Shop config ────────────────────────────────────────────────────────────

export async function adminGetShopConfig() {
  return adminRequest<ShopConfigOut>('/api/v1/admin/shop-config')
}

export async function adminUpdateShopConfig(data: Record<string, unknown>) {
  return adminRequest<ShopConfigOut>('/api/v1/admin/shop-config', {
    method: 'PATCH',
    body: JSON.stringify(data),
  })
}

export async function adminResetShopConfig() {
  return adminRequest<ShopConfigOut>('/api/v1/admin/shop-config/reset', {
    method: 'POST',
  })
}

// ── Rating config ──────────────────────────────────────────────────────────

export async function adminGetRatingConfig() {
  return adminRequest<RatingConfigOut>('/api/v1/admin/rating-config')
}

export async function adminUpdateRatingConfig(data: Record<string, unknown>) {
  return adminRequest<RatingConfigOut>('/api/v1/admin/rating-config', {
    method: 'PATCH',
    body: JSON.stringify(data),
  })
}

export async function adminResetRatingConfig() {
  return adminRequest<RatingConfigOut>('/api/v1/admin/rating-config/reset', {
    method: 'POST',
  })
}

// ── Seasons ────────────────────────────────────────────────────────────────

export async function adminGetSeasons() {
  return adminRequest<AdminSeasonOut[]>('/api/v1/admin/seasons/')
}

export async function adminEndSeason() {
  return adminRequest<AdminSeasonOut>('/api/v1/admin/seasons/end', {
    method: 'POST',
  })
}

// ── Rewards ────────────────────────────────────────────────────────────────

export async function adminGetRewards(params?: {
  cluster?: string
  threshold?: number
}) {
  const q = new URLSearchParams()
  if (params?.cluster) q.set('cluster', params.cluster)
  if (params?.threshold !== undefined)
    q.set('threshold', String(params.threshold))
  const qs = q.toString() ? `?${q.toString()}` : ''
  return adminRequest<ClusterReward[]>(`/api/v1/admin/rewards${qs}`)
}

export async function adminCreateReward(data: {
  cluster: string
  rating_threshold: number
  title: string
  description?: string | null
}) {
  return adminRequest<ClusterReward>('/api/v1/admin/rewards', {
    method: 'POST',
    body: JSON.stringify(data),
  })
}

export async function adminUpdateReward(
  id: number,
  data: { title?: string; description?: string | null; is_active?: boolean },
) {
  return adminRequest<ClusterReward>(`/api/v1/admin/rewards/${id}`, {
    method: 'PATCH',
    body: JSON.stringify(data),
  })
}

export async function adminDeleteReward(id: number) {
  return adminRequest<ClusterReward>(`/api/v1/admin/rewards/${id}`, {
    method: 'DELETE',
  })
}

// ── Matchmaking config ─────────────────────────────────────────────────────

export interface MatchmakingConfigOut {
  base_range: number
  max_range: number
  expansion_rate: number
  bot_threshold: number
  new_player_matches: number
  w_rating: number
  w_wait: number
  min_quality: number
  extreme_low: number
  extreme_high: number
  extreme_base_range: number
  extreme_expansion_rate: number
  disconnect_grace_seconds: number
  updated_at: string
}

export async function adminGetMatchmakingConfig() {
  return adminRequest<MatchmakingConfigOut>('/api/v1/admin/matchmaking-config')
}

export async function adminUpdateMatchmakingConfig(data: Record<string, unknown>) {
  return adminRequest<MatchmakingConfigOut>('/api/v1/admin/matchmaking-config', {
    method: 'PATCH',
    body: JSON.stringify(data),
  })
}

export async function adminResetMatchmakingConfig() {
  return adminRequest<MatchmakingConfigOut>('/api/v1/admin/matchmaking-config/reset', {
    method: 'POST',
  })
}

// ── Admin users ────────────────────────────────────────────────────────────

export async function adminGetAdmins() {
  return adminRequest<AdminOut[]>('/api/v1/admin/admins')
}

export async function adminCreateAdminUser(data: {
  username: string
  password: string
}) {
  return adminRequest<AdminOut>('/api/v1/admin/admins', {
    method: 'POST',
    body: JSON.stringify(data),
  })
}

// ── Bot config ─────────────────────────────────────────────────────────────

export interface BotStatPoint {
  date: string
  wins: number
  losses: number
  draws: number
  total: number
  winrate: number
}

export interface BotStatsOut {
  use_ml: boolean
  total_wins: number
  total_losses: number
  total_draws: number
  total_matches: number
  overall_winrate: number
  history: BotStatPoint[]
}

export async function adminGetBotConfig() {
  return adminRequest<BotStatsOut>('/api/v1/admin/bot-config')
}

export async function adminUpdateBotConfig(use_ml: boolean) {
  return adminRequest<BotStatsOut>('/api/v1/admin/bot-config', {
    method: 'PATCH',
    body: JSON.stringify({ use_ml }),
  })
}

// ── Images ─────────────────────────────────────────────────────────────────

export async function adminUploadImage(file: File) {
  const token = getAdminToken()
  const formData = new FormData()
  formData.append('file', file)
  const headers: Record<string, string> = {}
  if (token) headers['Authorization'] = `Bearer ${token}`
  const res = await fetch(`${getApiUrl()}/api/v1/admin/images/upload`, {
    method: 'POST',
    headers,
    body: formData,
  })
  if (!res.ok) {
    throw new Error(await res.text())
  }
  return res.json() as Promise<{ url: string }>
}
