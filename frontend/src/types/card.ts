export type CardRarity = 'common' | 'rare' | 'epic' | 'legendary'

export interface GameCardData {
  id?: string
  name: string
  strengthTop: number
  strengthBottom: number
  strengthLeft: number
  strengthRight: number
  suit: string
  image: string
  description: string
  rarity: CardRarity
  /** UUID of the collection instance — present only for owned cards */
  instanceId?: string
  /** True if the card is currently in the active deck (cannot be dissolved) */
  inActiveDeck?: boolean
}

export const RARITY_LABELS: Record<CardRarity, string> = {
  common: 'Обычная',
  rare: 'Редкая',
  epic: 'Эпическая',
  legendary: 'Легендарная',
}

export const RARITY_OPTIONS: CardRarity[] = [
  'common',
  'rare',
  'epic',
  'legendary',
]
