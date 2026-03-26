import { useEffect, useState } from 'react'
import { createFileRoute } from '@tanstack/react-router'
import { adminGetAdmins, adminCreateAdminUser, type AdminOut } from '#/lib/admin-api'
import { Button } from '#/components/ui/button'
import { Input } from '#/components/ui/input'
import { Label } from '#/components/ui/label'
import { Plus, Loader2, ShieldCheck, X, Eye, EyeOff } from 'lucide-react'

export const Route = createFileRoute('/utils/admin/admins')({
  component: AdminAdminsPage,
})

const darkInput =
  'bg-white/[0.06] border-white/[0.08] text-white/90 placeholder:text-white/25 focus-visible:border-[#4fb8b2]/50 focus-visible:ring-[#4fb8b2]/15'

function AdminAdminsPage() {
  const [admins, setAdmins] = useState<AdminOut[]>([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)

  const [modalOpen, setModalOpen] = useState(false)
  const [username, setUsername] = useState('')
  const [password, setPassword] = useState('')
  const [showPassword, setShowPassword] = useState(false)
  const [formError, setFormError] = useState<string | null>(null)
  const [saving, setSaving] = useState(false)

  useEffect(() => {
    load()
  }, [])

  async function load() {
    setLoading(true)
    setError(null)
    try {
      setAdmins(await adminGetAdmins())
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Ошибка загрузки')
    } finally {
      setLoading(false)
    }
  }

  function openCreate() {
    setUsername('')
    setPassword('')
    setShowPassword(false)
    setFormError(null)
    setModalOpen(true)
  }

  async function handleCreate() {
    if (!username.trim()) {
      setFormError('Введите имя пользователя')
      return
    }
    if (password.length < 6) {
      setFormError('Пароль должен быть не менее 6 символов')
      return
    }
    setFormError(null)
    setSaving(true)
    try {
      await adminCreateAdminUser({ username: username.trim(), password })
      setModalOpen(false)
      await load()
    } catch (err) {
      setFormError(err instanceof Error ? err.message : 'Ошибка создания')
    } finally {
      setSaving(false)
    }
  }

  return (
    <div className="space-y-6 max-w-2xl">
      <div className="flex items-start justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-white/90 tracking-tight">Администраторы</h1>
          <p className="text-white/40 text-sm mt-1">Управление учётными записями администраторов</p>
        </div>
        <Button
          onClick={openCreate}
          className="flex items-center gap-2 bg-[#FFDD2A] text-black hover:bg-[#f0d000] border-0 font-bold rounded-xl shadow-[0_4px_16px_rgba(255,221,42,0.3)] flex-shrink-0"
        >
          <Plus className="w-4 h-4" />
          Добавить
        </Button>
      </div>

      {loading ? (
        <div className="flex items-center justify-center py-16">
          <Loader2 className="w-6 h-6 text-[#4fb8b2] animate-spin" />
        </div>
      ) : error ? (
        <div className="p-4 bg-red-500/10 rounded-2xl text-red-400 text-sm border border-red-500/20">{error}</div>
      ) : (
        <div className="bg-[#0d1c24] rounded-2xl border border-white/[0.07] shadow-[0_8px_32px_rgba(0,0,0,0.4)] overflow-hidden">
          <div className="px-5 py-3 bg-[#0a1620] border-b border-white/[0.06]">
            <p className="text-xs font-bold text-white/30 uppercase tracking-wide">
              Всего администраторов ({admins.length})
            </p>
          </div>
          {admins.length === 0 ? (
            <div className="py-12 text-center text-white/25 text-sm">Администраторы не найдены</div>
          ) : (
            <div className="divide-y divide-white/[0.04]">
              {admins.map((admin) => (
                <div
                  key={admin.id}
                  className="flex items-center gap-4 px-5 py-4 hover:bg-white/[0.02] transition-colors"
                >
                  <div
                    className={`w-10 h-10 rounded-xl flex items-center justify-center flex-shrink-0 ${
                      admin.is_active ? 'bg-[#FFDD2A]/10' : 'bg-white/[0.04]'
                    }`}
                  >
                    <ShieldCheck
                      className={`w-5 h-5 ${admin.is_active ? 'text-[#FFDD2A]' : 'text-white/25'}`}
                    />
                  </div>
                  <div className="flex-1 min-w-0">
                    <div className="flex items-center gap-2 flex-wrap">
                      <p className="font-bold text-white/80">{admin.username}</p>
                      {!admin.is_active && (
                        <span className="text-xs bg-red-500/10 text-red-400 font-bold px-2 py-0.5 rounded-full">
                          Неактивен
                        </span>
                      )}
                    </div>
                    <p className="text-xs text-white/30 mt-0.5">
                      Создан: {new Date(admin.created_at).toLocaleString('ru-RU')}
                    </p>
                  </div>
                  <p className="text-xs font-bold text-white/25 flex-shrink-0">#{admin.id}</p>
                </div>
              ))}
            </div>
          )}
        </div>
      )}

      {/* Create modal */}
      {modalOpen && (
        <div className="fixed inset-0 bg-black/70 z-50 flex items-center justify-center p-4 backdrop-blur-sm">
          <div className="bg-[#0d1c24] rounded-2xl shadow-[0_32px_80px_rgba(0,0,0,0.7)] border border-white/[0.08] w-full max-w-md">
            <div className="flex items-center justify-between px-6 py-4 border-b border-white/[0.06]">
              <h2 className="text-lg font-bold text-white/90">Новый администратор</h2>
              <button
                onClick={() => setModalOpen(false)}
                className="p-1.5 rounded-lg hover:bg-white/[0.05] transition-colors"
              >
                <X className="w-5 h-5 text-white/40" />
              </button>
            </div>

            <div className="px-6 py-5 space-y-4">
              <div className="space-y-1.5">
                <Label className="text-white/50 font-semibold text-xs uppercase tracking-wide">
                  Имя пользователя *
                </Label>
                <Input
                  value={username}
                  onChange={(e) => setUsername(e.target.value)}
                  placeholder="username"
                  className={`rounded-xl ${darkInput}`}
                />
              </div>

              <div className="space-y-1.5">
                <Label className="text-white/50 font-semibold text-xs uppercase tracking-wide">Пароль *</Label>
                <div className="relative">
                  <Input
                    type={showPassword ? 'text' : 'password'}
                    value={password}
                    onChange={(e) => setPassword(e.target.value)}
                    placeholder="Минимум 6 символов"
                    className={`rounded-xl pr-10 ${darkInput}`}
                  />
                  <button
                    type="button"
                    onClick={() => setShowPassword((v) => !v)}
                    className="absolute right-3 top-1/2 -translate-y-1/2 text-white/30 hover:text-white/60 transition-colors"
                  >
                    {showPassword ? <EyeOff className="w-4 h-4" /> : <Eye className="w-4 h-4" />}
                  </button>
                </div>
              </div>

              {formError && (
                <div className="p-3 bg-red-500/10 rounded-xl text-red-400 text-sm border border-red-500/20">
                  {formError}
                </div>
              )}
            </div>

            <div className="flex items-center justify-end gap-2 px-6 py-4 border-t border-white/[0.06]">
              <Button
                variant="outline"
                onClick={() => setModalOpen(false)}
                className="rounded-xl border-white/[0.1] bg-white/[0.03] text-white/60 hover:bg-white/[0.07]"
              >
                Отмена
              </Button>
              <Button
                onClick={handleCreate}
                disabled={saving}
                className="rounded-xl bg-[#FFDD2A] text-black hover:bg-[#f0d000] border-0 font-bold shadow-[0_4px_16px_rgba(255,221,42,0.25)]"
              >
                {saving ? <Loader2 className="w-4 h-4 animate-spin mr-1" /> : null}
                Создать
              </Button>
            </div>
          </div>
        </div>
      )}
    </div>
  )
}
