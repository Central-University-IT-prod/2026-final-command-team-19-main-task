/** API types from docs/frontend-api.md §6 and Socket.IO events */

export interface Player {
  id: number
  party_rk: number
  username: string
  avatar_url: string | null
  rating: number
  wins: number
  losses: number
  draws: number
  season_points: number
  league: string
  created_at: string
  last_active_at: string
  currency: number
  currency_earned: number
}

export type CardRarityApi = 'common' | 'rare' | 'epic' | 'legendary'
export type CardCategoryApi =
  | 'deposit'
  | 'credit'
  | 'investment'
  | 'cashback'
  | 'transfer'
  | 'insurance'
  | 'lifestyle'
  | 'special'

export interface Card {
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
}

export interface HandCard {
  card_id: number
  name: string
  top: number
  right: number
  bottom: number
  left: number
  rarity: string
  category: string
  image_url: string | null
  description: string | null
}

export interface BoardCell {
  card_id: number
  owner: number
  top: number
  right: number
  bottom: number
  left: number
}

export interface DeckCardSlot {
  slot: number
  card: Card
}

export interface Deck {
  id: number
  name: string
  is_active: boolean
  cards: DeckCardSlot[]
}

export interface CollectionCard {
  instance_id: string
  in_active_deck: boolean
  acquired_at: string
  card: Card
}

export interface Season {
  id: number
  number: number
  name: string
  start_date: string
  end_date: string
  is_active: boolean
}

/** Leaderboard entry */
export interface LeaderboardEntry {
  rank: number
  player_id: number
  party_rk: number
  username: string
  rating: number
  wins: number
  losses: number
  league: string
}

/** Socket: match_found */
export interface MatchFoundOpponent {
  party_rk: string
  username: string
  rating: number
}

export interface MatchFoundPayload {
  match_id: number
  match_type: 'ranked' | 'bot' | 'friendly'
  my_turn: boolean
  current_turn_player_id: number
  board: (BoardCell | null)[][]
  my_hand: HandCard[]
  opponent_hand_count: number
  opponent: MatchFoundOpponent
}

export interface HintPayload {
  card_id: number
  row: number
  col: number
}

/** Socket: move_result new_state */
export interface GameState {
  board: (BoardCell | null)[][]
  player1_id: number
  player2_id: number
  player1_hand: HandCard[]
  player2_hand: HandCard[]
  player1_captured: number
  player2_captured: number
  current_turn: 1 | 2
  move_number: number
  finished: boolean
  result: 'player1_win' | 'player2_win' | 'draw' | null
}

export interface MoveResultPayload {
  is_finished: boolean
  captured: [number, number][]
  new_state: GameState
}

/** Socket: match_finished */
export interface MatchFinishedPayload {
  result: 'player1_win' | 'player2_win' | 'draw'
  player1_id: number
  player2_id: number
  player1_score: number
  player2_score: number
  player1_rating_delta: number
  player2_rating_delta: number
  player1_currency_reward: number
  player2_currency_reward: number
}

/** Login response */
export interface LoginResponse {
  access_token: string
  token_type: string
  player: Player
}

export interface ShopSet {
  id: number
  name: string
  price: number
  weights: { common: number; rare: number; epic: number; legendary: number }
}

export interface ShopSetsResponse {
  sets: ShopSet[]
  currency: number
}

export interface SetOpenCard extends Card {
  instance_id: string
  is_promo: boolean
}

export interface SetOpenResponse {
  card: SetOpenCard
  currency_spent: number
  new_balance: number
}

export interface DailyPackStatus {
  claimed_today: boolean
  next_claim_at: string
}

export interface DailyPackCard extends Card {
  is_promo: boolean
}

export interface DailyPackResponse {
  card: DailyPackCard
  next_claim_at: string
}

export interface Friend {
  id: number
  party_rk: number
  username: string
  avatar_url: string | null
  rating: number
  league: string
  friendship_created_at: string
}

export interface FriendRequestPlayer {
  id: number
  party_rk: number
  username: string
  avatar_url: string | null
  rating: number
  league: string
}

export interface FriendRequest {
  id: number
  status: 'pending' | 'accepted' | 'declined' | 'canceled'
  created_at: string
  responded_at: string | null
  sender: FriendRequestPlayer
  receiver: FriendRequestPlayer
}

export interface FriendChallengePlayer {
  id: number
  party_rk: number
  username: string
  avatar_url: string | null
  rating: number
  league: string
}

export interface FriendChallenge {
  id: number
  status: 'pending' | 'accepted' | 'declined' | 'canceled' | 'expired'
  match_id: number | null
  created_at: string
  responded_at: string | null
  expires_at: string | null
  challenger: FriendChallengePlayer
  challenged: FriendChallengePlayer
}

export interface PlayerStats {
  total_matches: number
  pvp_wins: number
  pvp_losses: number
  pvp_draws: number
  bot_wins: number
  bot_losses: number
  current_win_streak: number
  best_win_streak: number
  max_rating: number
  avg_rating_delta: number
  last_match_at: string | null
}

export type MatchHistoryResult = 'player1_win' | 'player2_win' | 'draw'

export interface MatchHistoryEntry {
  match_id: number
  opponent_username: string
  opponent_party_rk: number
  result: MatchHistoryResult
  rating_delta: number
  is_bot_match: boolean
  finished_at: string
}

export interface PathOfGloryMilestone {
  threshold: number
  title: string | null
  description: string | null
  is_unlocked: boolean
  cluster: string | null
}

export interface PathOfGlory {
  rating: number
  milestones: PathOfGloryMilestone[]
}
