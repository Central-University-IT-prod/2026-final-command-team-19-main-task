import { getToken } from '#/lib/api'

export type OnboardingStep = {
  id: string
  elementKey: string
  title: string
  body: string
}

const ONBOARDING_STEPS: Record<'main' | 'game', OnboardingStep[]> = {
  main: [
    {
      id: 'main-start-game',
      elementKey: 'start-game',
      title: 'Начать игру',
      body: 'Нажмите эту кнопку, чтобы начать матч с другим игроком.',
    },
    {
      id: 'main-bot-game',
      elementKey: 'bot-game',
      title: 'Игра с ботом',
      body: 'Хотите потренироваться? Сыграйте против бота!',
    },
    {
      id: 'main-friends',
      elementKey: 'friends',
      title: 'Друзья',
      body: 'Добавляйте друзей и приглашайте их в матч.',
    },
    {
      id: 'main-deck',
      elementKey: 'deck',
      title: 'Активная колода',
      body: 'Это ваша текущая колода. Управляйте картами в коллекции.',
    },
    {
      id: 'main-path-of-glory',
      elementKey: 'path-of-glory',
      title: 'Путь воина',
      body: 'Повышайте рейтинг и открывайте реальные награды на отметках 1200, 1400 и 1600.',
    },
    {
      id: 'main-leaderboard',
      elementKey: 'leaderboard',
      title: 'Таблица лидеров',
      body: 'Соревнуйтесь с другими игроками за топовые позиции.',
    },
    {
      id: 'main-bot-final',
      elementKey: 'bot-game',
      title: 'Сначала — тренировка',
      body: 'Перед настоящим матчем нужно сыграть хотя бы одну игру с ботом. Нажмите кнопку ниже, чтобы начать!',
    },
  ],
  game: [
    {
      id: 'game-score',
      elementKey: 'score',
      title: 'Счёт и соперник',
      body: 'Здесь отображается текущий счёт и имя вашего соперника.',
    },
    {
      id: 'game-hand',
      elementKey: 'hand',
      title: 'Ваши карты',
      body: 'Это ваши карты. Выберите карту для хода.',
    },
    {
      id: 'game-grid',
      elementKey: 'grid',
      title: 'Игровое поле',
      body: 'Перетащите или выберите карту и нажмите на клетку, чтобы сыграть.',
    },
    {
      id: 'game-turn',
      elementKey: 'turn',
      title: 'Индикатор хода',
      body: 'Показывает, чей сейчас ход.',
    },
    {
      id: 'game-rules',
      elementKey: 'rules',
      title: 'Правила игры',
      body: 'Нажмите эту кнопку, чтобы открыть подробное руководство по правилам прямо во время матча.',
    },
    {
      id: 'game-hint',
      elementKey: 'hint',
      title: 'Подсказка',
      body: 'В игре с ботом нажмите на лампочку — и бот подскажет лучший ход: какую карту сыграть и куда её поставить.',
    },
    {
      id: 'game-surrender',
      elementKey: 'surrender',
      title: 'Сдаться',
      body: 'Нажмите эту кнопку, если хотите завершить матч досрочно.',
    },
  ],
}

export type OnboardingState = {
  completed: { main: boolean; game: boolean }
  current: { screen: 'main' | 'game'; step: number } | null
}

const DEFAULT_STATE: OnboardingState = {
  completed: { main: false, game: false },
  current: null,
}

function dispatch() {
  window.dispatchEvent(new Event('onboarding-change'))
}

const STORAGE_KEY = 'onboarding'

export function getOnboardingState(): OnboardingState {
  try {
    const raw = localStorage.getItem(STORAGE_KEY)
    if (!raw) return { completed: { ...DEFAULT_STATE.completed }, current: null }
    return JSON.parse(raw) as OnboardingState
  } catch {
    return { completed: { ...DEFAULT_STATE.completed }, current: null }
  }
}

function saveState(state: OnboardingState) {
  localStorage.setItem(STORAGE_KEY, JSON.stringify(state))
  dispatch()
}

export function startOnboarding(screen: 'main' | 'game'): void {
  if (!getToken()) return
  const state = getOnboardingState()
  if (state.completed[screen]) return
  if (state.current?.screen === screen) {
    dispatch() // Re-notify listeners in case they missed the original event
    return
  }
  // Never let 'main' overwrite an active 'game' onboarding — game takes priority
  if (screen === 'main' && state.current?.screen === 'game') return
  saveState({ ...state, current: { screen, step: 0 } })
}

export function advanceOnboarding(): void {
  const state = getOnboardingState()
  if (!state.current) return
  const { screen, step } = state.current
  const steps = ONBOARDING_STEPS[screen]
  const nextStep = step + 1
  if (nextStep >= steps.length) {
    saveState({
      ...state,
      completed: { ...state.completed, [screen]: true },
      current: null,
    })
  } else {
    saveState({ ...state, current: { screen, step: nextStep } })
  }
}

export function skipOnboarding(): void {
  const state = getOnboardingState()
  if (!state.current) return
  const { screen } = state.current
  saveState({
    ...state,
    completed: { ...state.completed, [screen]: true },
    current: null,
  })
}

export function skipAllOnboarding(): void {
  const state = getOnboardingState()
  saveState({
    ...state,
    completed: { main: true, game: true },
    current: null,
  })
}

export function skipToLastMainStep(): void {
  const state = getOnboardingState()
  if (!state.current || state.current.screen !== 'main') return
  const lastIdx = ONBOARDING_STEPS.main.length - 1
  saveState({ ...state, current: { screen: 'main', step: lastIdx } })
}

export function getActiveElementKey(): string | null {
  const state = getOnboardingState()
  if (!state.current) return null
  const { screen, step } = state.current
  return ONBOARDING_STEPS[screen][step]?.elementKey ?? null
}

export function getCurrentStepDef(): OnboardingStep | null {
  const state = getOnboardingState()
  if (!state.current) return null
  const { screen, step } = state.current
  return ONBOARDING_STEPS[screen][step] ?? null
}

export function getCurrentStepIndex(): number {
  const state = getOnboardingState()
  return state.current?.step ?? 0
}

export function getCurrentScreenTotalSteps(): number {
  const state = getOnboardingState()
  if (!state.current) return 0
  return ONBOARDING_STEPS[state.current.screen].length
}

export function getOnboardingBorderClass(elementKey: string, activeKey: string | null): string {
  if (activeKey === elementKey) {
    return 'relative z-[51] outline outline-[3px] outline-primary outline-offset-4 ring-primary transition-[outline] duration-200'
  }
  return ''
}
