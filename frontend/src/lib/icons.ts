/**
 * Central icon assets from src/icons/.
 * Use with <img src={icons.play} alt="" /> or <AppIcon name="play" className="..." />.
 */
import aiImg from '#/icons/ai.png'
import cardsImg from '#/icons/cards.png'
import coinsImg from '#/icons/coins.png'
import cupImg from '#/icons/cup.png'
import fireImg from '#/icons/fire.png'
import ninjaImg from '#/icons/ninja.png'
import playImg from '#/icons/play.png'
import playerImg from '#/icons/player.png'
import precentageImg from '#/icons/precentage.png'

export const icons = {
  ai: aiImg,
  cards: cardsImg,
  coins: coinsImg,
  cup: cupImg,
  fire: fireImg,
  ninja: ninjaImg,
  play: playImg,
  player: playerImg,
  precentage: precentageImg,
} as const

export type IconName = keyof typeof icons
