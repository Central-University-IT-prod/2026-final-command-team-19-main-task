import { useState, useEffect } from 'react'
import { createFileRoute, useNavigate } from '@tanstack/react-router'
import { adminLogin, getAdminToken } from '#/lib/admin-api'
import { Button } from '#/components/ui/button'
import { Input } from '#/components/ui/input'
import { Label } from '#/components/ui/label'
import { Lock, User, ShieldCheck } from 'lucide-react'

export const Route = createFileRoute('/utils/admin/login')({
  component: AdminLoginPage,
})

function AdminLoginPage() {
  const navigate = useNavigate()
  const [username, setUsername] = useState('')
  const [password, setPassword] = useState('')
  const [error, setError] = useState<string | null>(null)
  const [loading, setLoading] = useState(false)

  useEffect(() => {
    if (getAdminToken()) {
      navigate({ to: '/utils/admin/' })
    }
  }, [navigate])

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault()
    if (!username.trim() || !password) return
    setError(null)
    setLoading(true)
    try {
      await adminLogin(username.trim(), password)
      navigate({ to: '/utils/admin/' })
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Ошибка входа')
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="min-h-screen flex items-center justify-center bg-[#070d12] px-4">
      {/* Background glows */}
      <div className="absolute inset-0 overflow-hidden pointer-events-none">
        <div className="absolute top-1/4 left-1/2 -translate-x-1/2 w-[600px] h-[400px] bg-[#FFDD2A]/[0.03] rounded-full blur-3xl" />
        <div className="absolute bottom-1/4 left-1/2 -translate-x-1/2 w-[400px] h-[300px] bg-[#4fb8b2]/[0.04] rounded-full blur-3xl" />
      </div>

      <div className="relative w-full max-w-sm">
        {/* Card */}
        <div className="bg-[#0d1c24] rounded-3xl border border-white/[0.08] shadow-[0_32px_80px_rgba(0,0,0,0.6)] overflow-hidden">
          {/* Header */}
          <div className="px-8 py-7 border-b border-white/[0.06]">
            <div className="flex items-center gap-4">
              <div className="w-12 h-12 rounded-2xl bg-[#FFDD2A] flex items-center justify-center shadow-[0_4px_20px_rgba(255,221,42,0.4)]">
                <ShieldCheck className="w-6 h-6 text-black" />
              </div>
              <div>
                <h1 className="text-xl font-bold text-white/90 leading-tight">Вход в панель</h1>
                <p className="text-white/35 text-sm">Администрирование</p>
              </div>
            </div>
          </div>

          {/* Form */}
          <form onSubmit={handleSubmit} className="px-8 py-7 space-y-5">
            <div className="space-y-2">
              <Label className="text-white/60 font-semibold text-xs uppercase tracking-wide">
                Логин
              </Label>
              <div className="relative">
                <User className="absolute left-3 top-1/2 -translate-y-1/2 w-4 h-4 text-white/30" />
                <Input
                  type="text"
                  value={username}
                  onChange={(e) => setUsername(e.target.value)}
                  placeholder="admin"
                  className="pl-9 h-11 rounded-xl bg-white/[0.06] border-white/[0.08] text-white/90 placeholder:text-white/25 focus-visible:border-[#4fb8b2]/60 focus-visible:ring-[#4fb8b2]/20"
                  required
                  autoComplete="username"
                />
              </div>
            </div>

            <div className="space-y-2">
              <Label className="text-white/60 font-semibold text-xs uppercase tracking-wide">
                Пароль
              </Label>
              <div className="relative">
                <Lock className="absolute left-3 top-1/2 -translate-y-1/2 w-4 h-4 text-white/30" />
                <Input
                  type="password"
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  placeholder="••••••••"
                  className="pl-9 h-11 rounded-xl bg-white/[0.06] border-white/[0.08] text-white/90 placeholder:text-white/25 focus-visible:border-[#4fb8b2]/60 focus-visible:ring-[#4fb8b2]/20"
                  required
                  autoComplete="current-password"
                />
              </div>
            </div>

            {error && (
              <div className="flex items-center gap-2 p-3 rounded-xl bg-red-500/10 border border-red-500/20 text-red-400 text-sm font-medium">
                {error}
              </div>
            )}

            <Button
              type="submit"
              disabled={loading || !username.trim() || !password}
              className="w-full h-11 rounded-xl text-base font-bold bg-[#FFDD2A] text-black hover:bg-[#f0d000] border-0 shadow-[0_4px_20px_rgba(255,221,42,0.35)] disabled:opacity-50"
            >
              {loading ? 'Вход...' : 'Войти'}
            </Button>
          </form>
        </div>
      </div>
    </div>
  )
}
