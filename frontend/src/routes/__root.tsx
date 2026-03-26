import { useState, useEffect } from 'react'
import {
  HeadContent,
  Outlet,
  Scripts,
  createRootRouteWithContext,
  useRouterState,
} from '@tanstack/react-router'
import TanStackQueryProvider from '../integrations/tanstack-query/root-provider'
import { AnimatePresence } from 'motion/react'
import BottomNav from '../components/BottomNav'
import { GlobalNotifications } from '../components/GlobalNotifications'
import { HideNavContext } from '../lib/hide-nav-context'
import { getOnboardingState } from '../lib/onboarding'
import { TooltipProvider } from '../components/ui/tooltip'

import appCss from '../styles.css?url'

import type { QueryClient } from '@tanstack/react-query'

interface MyRouterContext {
  queryClient: QueryClient
}

const THEME_INIT_SCRIPT = `document.documentElement.classList.add('light');document.documentElement.style.colorScheme='light';`

export const Route = createRootRouteWithContext<MyRouterContext>()({
  head: () => ({
    meta: [
      {
        charSet: 'utf-8',
      },
      {
        name: 'viewport',
        content: 'width=device-width, initial-scale=1',
      },
      {
        title: 'Карточная игра',
      },
    ],
    links: [
      {
        rel: 'stylesheet',
        href: appCss,
      },
    ],
  }),
  shellComponent: RootDocument,
  component: RootLayout,
  notFoundComponent: RootNotFound,
})

function RootLayout() {
  const [hideNav, setHideNav] = useState(false)
  const [mainOnboardingDone, setMainOnboardingDone] = useState(
    () => getOnboardingState().completed.main,
  )
  const pathname = useRouterState({
    select: (state) => state.location.pathname,
  })

  useEffect(() => {
    const handler = () => setMainOnboardingDone(getOnboardingState().completed.main)
    window.addEventListener('onboarding-change', handler)
    return () => window.removeEventListener('onboarding-change', handler)
  }, [])

  const isGameScreen = pathname === '/game'
  const isAdminPage = pathname.startsWith('/utils/admin')
  const showNav = !hideNav && !isGameScreen && !isAdminPage && mainOnboardingDone
  return (
    <TooltipProvider>
      <HideNavContext.Provider value={setHideNav}>
        <GlobalNotifications />
        <div className="app-shell" style={(hideNav || isGameScreen || isAdminPage) ? { paddingBottom: 0 } : undefined}>
          <Outlet />
        </div>
        <AnimatePresence>{showNav && <BottomNav />}</AnimatePresence>
      </HideNavContext.Provider>
    </TooltipProvider>
  )
}

function RootDocument({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ru" suppressHydrationWarning>
      <head>
        <script dangerouslySetInnerHTML={{ __html: THEME_INIT_SCRIPT }} />
        <HeadContent />
      </head>
      <body className="font-sans antialiased [overflow-wrap:anywhere] selection:bg-[rgba(79,184,178,0.24)] overflow-x-hidden">
        <TanStackQueryProvider>
          {children}
        </TanStackQueryProvider>
        <Scripts />
      </body>
    </html>
  )
}

function RootNotFound() {
  return (
    <main className="flex min-h-dvh items-center justify-center px-4 text-center">
      <p className="text-sm font-semibold text-muted-foreground">
        Страница не найдена
      </p>
    </main>
  )
}
