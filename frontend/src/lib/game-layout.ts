export interface GameCompactLayout {
  gridGap: number
  gridCellWidth: number
  gridCellHeight: number
  deckCardWidth: number
  deckCardHeight: number
  deckPeek: number
  deckTrackWidth: number
  deckNeedsScroll: boolean
  isDesktop: boolean
}

const GRID_GAP = 6
const GRID_CELL_MIN_WIDTH = 84
const GRID_CELL_MAX_WIDTH = 260
const GRID_CELL_HEIGHT_RATIO = 4 / 3

const DECK_CARD_MIN_WIDTH = 96
const DECK_CARD_MAX_WIDTH = 220   // native card width — scaled up on desktop
const DECK_CARD_HEIGHT_RATIO = 4 / 3
const DECK_PEEK_RATIO = 70 / 132
const DECK_PEEK_MIN = 48
const DECK_PEEK_MAX = 100
const HAND_SLOT_COUNT = 5

// ── Desktop layout (md: ≥ 768 px) ─────────────────────────────────────────
// Right panel width + gap between panels.  Panel = 640 px, gap = 12 px.
const DESKTOP_SIDEBAR_WIDTH = 652
// Fixed vertical chrome on desktop (header ≈ 26 px + pt/pb 16 px + gaps ≈ 14 px).
// Timer (h-0.5 = 2 px) + gap below grid (6 px) are also inside the left column.
const HEIGHT_OVERHEAD_DESKTOP = 58

// ── Mobile layout ─────────────────────────────────────────────────────────
// Same chrome PLUS deck card height + deck py-2 (16 px), since deck is below grid.
const HEIGHT_OVERHEAD_MOBILE_BASE = 78

// Available-width threshold at which we treat the layout as desktop.
const DESKTOP_LAYOUT_THRESHOLD = 700

function clamp(value: number, min: number, max: number): number {
  return Math.min(Math.max(value, min), max)
}

export function getGameCompactLayout(availableWidth: number, availableHeight?: number): GameCompactLayout {
  const safeWidth = Math.max(Math.floor(availableWidth), 0)
  const isDesktop = safeWidth >= DESKTOP_LAYOUT_THRESHOLD

  // ── Deck card sizing ─────────────────────────────────────────────────────
  // Always size to the full container width (layout is always vertical).
  const deckSafeWidth = safeWidth
  const deckCardWidth = clamp(
    Math.floor(deckSafeWidth / (1 + (HAND_SLOT_COUNT - 1) * DECK_PEEK_RATIO)),
    DECK_CARD_MIN_WIDTH,
    DECK_CARD_MAX_WIDTH,
  )
  const deckCardHeight = Math.round(deckCardWidth * DECK_CARD_HEIGHT_RATIO)
  const deckPeek = clamp(
    Math.round(deckCardWidth * DECK_PEEK_RATIO),
    DECK_PEEK_MIN,
    DECK_PEEK_MAX,
  )
  const deckTrackWidth = deckCardWidth + (HAND_SLOT_COUNT - 1) * deckPeek

  // ── Grid cell sizing ─────────────────────────────────────────────────────
  // Always use full container width (layout is always vertical).
  const gridSafeWidth = safeWidth

  let effectiveMaxCell = GRID_CELL_MAX_WIDTH
  if (availableHeight) {
    // Height constraint: ensure the full grid fits without overflowing.
    // Desktop: deck is beside the grid, so only the chrome eats into grid height.
    // Mobile:  deck is below the grid, so its height also reduces the grid budget.
    const heightOverhead = (isDesktop ? HEIGHT_OVERHEAD_DESKTOP : HEIGHT_OVERHEAD_MOBILE_BASE) + deckCardHeight
    const heightMaxCell = Math.max(
      GRID_CELL_MIN_WIDTH,
      Math.floor((availableHeight - heightOverhead - GRID_GAP * 2) / 3 / GRID_CELL_HEIGHT_RATIO),
    )
    effectiveMaxCell = Math.min(GRID_CELL_MAX_WIDTH, heightMaxCell)
  }

  const gridCellWidth = clamp(
    Math.floor((gridSafeWidth - GRID_GAP * 2) / 3),
    GRID_CELL_MIN_WIDTH,
    effectiveMaxCell,
  )
  const gridCellHeight = Math.round(gridCellWidth * GRID_CELL_HEIGHT_RATIO)

  return {
    gridGap: GRID_GAP,
    gridCellWidth,
    gridCellHeight,
    deckCardWidth,
    deckCardHeight,
    deckPeek,
    deckTrackWidth,
    deckNeedsScroll: deckTrackWidth > deckSafeWidth,
    isDesktop,
  }
}

export function getGamePointerActivationDistance(pointerType?: string | null): number {
  return pointerType === 'touch' ? 8 : 4
}
