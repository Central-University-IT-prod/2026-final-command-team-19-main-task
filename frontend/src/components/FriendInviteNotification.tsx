import { AnimatePresence, motion } from 'motion/react'
import { Button } from '#/components/ui/button'
import type { FriendChallenge } from '#/types/api'

interface FriendInviteNotificationProps {
  challenge: FriendChallenge
  onAccept: () => void
  onDecline: () => void
}

export function FriendInviteNotification({ challenge, onAccept, onDecline }: FriendInviteNotificationProps) {
  return (
    <motion.div
      initial={{ y: -120, opacity: 0 }}
      animate={{ y: 0, opacity: 1 }}
      exit={{ y: -120, opacity: 0 }}
      transition={{ type: 'spring', stiffness: 400, damping: 30 }}
      style={{ position: 'fixed', top: 0, left: 0, right: 0, zIndex: 50 }}
    >
      <div className="max-w-[420px] mx-auto px-4 pt-3">
        <div className="rounded-2xl border border-black/8 bg-white shadow-[0_8px_30px_rgba(27,31,35,0.12)] px-4 py-3 flex items-center gap-3">
          <div className="flex size-10 shrink-0 items-center justify-center rounded-full bg-[#eef6ff]">
            <span className="text-xs font-bold text-[#1a5fb4]">
              {challenge.challenger.username.slice(0, 2).toUpperCase()}
            </span>
          </div>
          <div className="flex-1 min-w-0">
            <p className="text-sm font-semibold truncate text-[#1f1f24]">
              {challenge.challenger.username} приглашает вас сыграть!
            </p>
          </div>
          <div className="flex gap-2 shrink-0">
            <Button
              type="button"
              className="h-9 rounded-xl px-3 text-xs font-bold"
              onClick={onAccept}
            >
              Принять
            </Button>
            <Button
              type="button"
              variant="outline"
              className="h-9 rounded-xl px-3 text-xs border-black/10"
              onClick={onDecline}
            >
              Отклонить
            </Button>
          </div>
        </div>
      </div>
    </motion.div>
  )
}

export { AnimatePresence }
