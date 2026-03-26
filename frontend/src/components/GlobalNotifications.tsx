import { useEffect, useState } from 'react'
import { useNavigate, useRouterState } from '@tanstack/react-router'
import { AnimatePresence, motion } from 'motion/react'
import { getToken } from '#/lib/api'
import { useFriendChallengeListener } from '#/hooks/use-friend-challenge-listener'
import { FriendInviteNotification } from '#/components/FriendInviteNotification'
import { FriendRequestNotification } from '#/components/FriendRequestNotification'
import { OnboardingTooltip } from '#/components/OnboardingTooltip'
import { useOnboardingStep } from '#/hooks/use-onboarding-step'
import { advanceOnboarding, skipAllOnboarding, skipOnboarding, skipToLastMainStep, startOnboarding } from '#/lib/onboarding'

export function GlobalNotifications() {
  const navigate = useNavigate()
  const pathname = useRouterState({ select: (s) => s.location.pathname })
  const [token, setToken] = useState<string | null>(null)
  const { currentStep, stepIndex, totalSteps } = useOnboardingStep()

  useEffect(() => {
    const t = getToken()
    setToken(t)
    if (t && pathname === '/') startOnboarding('main')
    const handleAuthChange = () => {
      const next = getToken()
      setToken(next)
      if (next) startOnboarding('main')
    }
    window.addEventListener('auth-change', handleAuthChange)
    return () => window.removeEventListener('auth-change', handleAuthChange)
  }, [])

  const { challenge, accept, decline, onMatchFound, friendRequest, acceptFriendRequest, declineFriendRequest } =
    useFriendChallengeListener(token)

  useEffect(() => {
    onMatchFound((payload) => {
      sessionStorage.setItem('pending_friendly_match', JSON.stringify(payload))
      navigate({ to: '/game', search: { friendly: true } })
    })
  }, [onMatchFound, navigate])

  const isGame = pathname === '/game'

  return (
    <AnimatePresence>
      {challenge && (
        <FriendInviteNotification
          key={`challenge-${challenge.id}`}
          challenge={challenge}
          onAccept={() => accept(challenge.id)}
          onDecline={() => decline(challenge.id)}
        />
      )}
      {!challenge && friendRequest && (
        <FriendRequestNotification
          key={`fr-${friendRequest.id}`}
          request={friendRequest}
          onAccept={() => acceptFriendRequest(friendRequest.id)}
          onDecline={() => declineFriendRequest(friendRequest.id)}
        />
      )}
      {!challenge && !friendRequest && currentStep && !isGame && (
        <motion.div
          key="onboarding-blocker"
          className="fixed inset-0 z-50 bg-black/40 backdrop-blur-[2px]"
          initial={{ opacity: 0 }}
          animate={{ opacity: 1 }}
          exit={{ opacity: 0 }}
          transition={{ duration: 0.2 }}
        />
      )}
      {!challenge && !friendRequest && currentStep && (
        <OnboardingTooltip
          key={currentStep.id}
          step={currentStep}
          stepIndex={stepIndex}
          totalSteps={totalSteps}
          isLastMainStep={!isGame && stepIndex + 1 === totalSteps}
          onNext={() => {
            const isLastMainStep = !isGame && stepIndex + 1 === totalSteps
            advanceOnboarding()
            if (isLastMainStep) {
              navigate({ to: '/game', search: { vs_bot: true } })
            }
          }}
          onSkip={isGame ? skipOnboarding : skipToLastMainStep}
          onSkipAll={skipAllOnboarding}
          isGame={isGame}
        />
      )}
    </AnimatePresence>
  )
}
