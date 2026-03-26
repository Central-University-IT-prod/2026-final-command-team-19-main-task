import { useState, useEffect } from 'react'
import {
  getActiveElementKey,
  getCurrentStepDef,
  getCurrentStepIndex,
  getCurrentScreenTotalSteps,
  getOnboardingBorderClass,
  type OnboardingStep,
} from '#/lib/onboarding'

export function useOnboardingStep() {
  const [activeKey, setActiveKey] = useState(() => getActiveElementKey())
  const [currentStep, setCurrentStep] = useState<OnboardingStep | null>(() => getCurrentStepDef())
  const [stepIndex, setStepIndex] = useState(() => getCurrentStepIndex())
  const [totalSteps, setTotalSteps] = useState(() => getCurrentScreenTotalSteps())

  useEffect(() => {
    const handler = () => {
      setActiveKey(getActiveElementKey())
      setCurrentStep(getCurrentStepDef())
      setStepIndex(getCurrentStepIndex())
      setTotalSteps(getCurrentScreenTotalSteps())
      // Scroll the newly highlighted element into view after React commits the new class
      requestAnimationFrame(() => {
        requestAnimationFrame(() => {
          const el = document.querySelector('.ring-primary') as HTMLElement | null
          el?.scrollIntoView({ behavior: 'smooth', block: 'center', inline: 'nearest' })
        })
      })
    }
    window.addEventListener('onboarding-change', handler)
    // Sync immediately in case the cookie was set before this listener attached
    handler()
    return () => window.removeEventListener('onboarding-change', handler)
  }, [])

  const getBorderClass = (elementKey: string) => getOnboardingBorderClass(elementKey, activeKey)

  return { getBorderClass, currentStep, stepIndex, totalSteps }
}
