import { useEffect, useState } from 'react'
import { createFileRoute } from '@tanstack/react-router'
import {
  adminGetRatingConfig,
  adminUpdateRatingConfig,
  type RatingConfigOut,
} from '#/lib/admin-api'
import { Button } from '#/components/ui/button'
import { Input } from '#/components/ui/input'
import { Loader2, Save, CheckCircle2, RotateCcw, AlertTriangle, Flame } from 'lucide-react'

export const Route = createFileRoute('/utils/admin/dissolve')({
  component: AdminDissolvePage,
})

type DissolveFields = Pick<
  RatingConfigOut,
  'dissolve_common' | 'dissolve_rare' | 'dissolve_epic' | 'dissolve_legendary'
>

const RARITIES: { key: keyof DissolveFields; label: string; color: string; desc: string }[] = [
  { key: 'dissolve_common',    label: 'Обычная',     color: '#6b7280', desc: 'common' },
  { key: 'dissolve_rare',      label: 'Редкая',      color: '#3b82f6', desc: 'rare' },
  { key: 'dissolve_epic',      label: 'Эпическая',   color: '#8b5cf6', desc: 'epic' },
  { key: 'dissolve_legendary', label: 'Легендарная', color: '#f59e0b', desc: 'legendary' },
]

const darkInput =
  'bg-white/[0.06] border-white/[0.08] text-white/90 placeholder:text-white/25 focus-visible:border-[#4fb8b2]/50 focus-visible:ring-[#4fb8b2]/15'

function AdminDissolvePage() {
  const [config, setConfig] = useState<RatingConfigOut | null>(null)
  const [form, setForm] = useState<DissolveFields | null>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const [saving, setSaving] = useState(false)
  const [saveError, setSaveError] = useState<string | null>(null)
  const [saved, setSaved] = useState(false)
  const [confirmReset, setConfirmReset] = useState(false)
  const [resetting, setResetting] = useState(false)
  const [resetError, setResetError] = useState<string | null>(null)

  useEffect(() => {
    adminGetRatingConfig()
      .then((c) => {
        setConfig(c)
        setForm({
          dissolve_common: c.dissolve_common,
          dissolve_rare: c.dissolve_rare,
          dissolve_epic: c.dissolve_epic,
          dissolve_legendary: c.dissolve_legendary,
        })
      })
      .catch((err) => setError(err instanceof Error ? err.message : 'Ошибка загрузки'))
      .finally(() => setLoading(false))
  }, [])

  async function handleSave() {
    if (!form) return
    setSaving(true); setSaveError(null)
    try {
      const updated = await adminUpdateRatingConfig(form as Record<string, unknown>)
      setConfig(updated)
      setForm({
        dissolve_common: updated.dissolve_common,
        dissolve_rare: updated.dissolve_rare,
        dissolve_epic: updated.dissolve_epic,
        dissolve_legendary: updated.dissolve_legendary,
      })
      setSaved(true); setTimeout(() => setSaved(false), 3000)
    } catch (err) {
      setSaveError(err instanceof Error ? err.message : 'Ошибка сохранения')
    } finally { setSaving(false) }
  }

  async function handleReset() {
    setResetting(true); setResetError(null)
    try {
      const updated = await adminUpdateRatingConfig({
        dissolve_common: 20, dissolve_rare: 35, dissolve_epic: 60, dissolve_legendary: 90,
      })
      setConfig(updated)
      setForm({
        dissolve_common: updated.dissolve_common,
        dissolve_rare: updated.dissolve_rare,
        dissolve_epic: updated.dissolve_epic,
        dissolve_legendary: updated.dissolve_legendary,
      })
      setConfirmReset(false)
    } catch (err) {
      setResetError(err instanceof Error ? err.message : 'Ошибка сброса')
    } finally { setResetting(false) }
  }

  return (
    <div className="space-y-6 max-w-xl">
      <div className="flex items-start justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-white/90 tracking-tight">Цены распыления</h1>
          <p className="text-white/40 text-sm mt-1">Валюта, начисляемая игроку за распыление карты</p>
        </div>
        {config && (
          <p className="text-xs text-white/25 flex-shrink-0 mt-1">
            Обновлено: {new Date(config.updated_at).toLocaleString('ru-RU')}
          </p>
        )}
      </div>

      {loading ? (
        <div className="flex items-center justify-center py-16">
          <Loader2 className="w-6 h-6 text-[#4fb8b2] animate-spin" />
        </div>
      ) : error ? (
        <div className="p-4 bg-red-500/10 rounded-2xl text-red-400 text-sm border border-red-500/20">{error}</div>
      ) : form ? (
        <>
          <div className="bg-[#0d1c24] rounded-2xl border border-white/[0.07] shadow-[0_4px_16px_rgba(0,0,0,0.3)] overflow-hidden w-fit">
            <div className="flex items-center gap-3 px-5 py-4 bg-[#0a1620] border-b border-white/[0.06]">
              <div className="w-8 h-8 bg-orange-500/10 rounded-lg flex items-center justify-center">
                <Flame className="w-4 h-4 text-orange-400" />
              </div>
              <div>
                <p className="font-bold text-white/85 text-sm">Награда за распыление</p>
                <p className="text-xs text-white/35">Монеты за каждую редкость</p>
              </div>
            </div>

            <div className="px-5 py-5 space-y-4">
              {RARITIES.map(({ key, label, color, desc }) => (
                <div key={key} className="flex items-center gap-4">
                  <div className="flex items-center gap-2.5 w-36 flex-shrink-0">
                    <span className="w-2.5 h-2.5 rounded-full flex-shrink-0" style={{ backgroundColor: color }} />
                    <div>
                      <p className="text-sm font-bold text-white/80">{label}</p>
                      <p className="text-xs text-white/30">{desc}</p>
                    </div>
                  </div>
                  <div className="relative flex-1 max-w-[160px]">
                    <Input
                      type="number"
                      min={1}
                      value={form[key]}
                      onChange={(e) =>
                        setForm((f) => f ? { ...f, [key]: Math.max(1, parseInt(e.target.value) || 1) } : f)
                      }
                      className={`h-10 rounded-xl pr-16 ${darkInput}`}
                    />
                    <span className="absolute right-3 top-1/2 -translate-y-1/2 text-xs text-white/30 font-semibold">
                      монет
                    </span>
                  </div>
                </div>
              ))}
            </div>
          </div>

          {saveError && (
            <div className="p-3 bg-red-500/10 rounded-xl text-red-400 text-sm border border-red-500/20">
              {saveError}
            </div>
          )}

          <div className="flex items-center gap-3 flex-wrap">
            <Button
              onClick={handleSave}
              disabled={saving}
              className="flex items-center gap-2 rounded-xl bg-[#FFDD2A] text-black hover:bg-[#f0d000] border-0 font-bold shadow-[0_4px_16px_rgba(255,221,42,0.3)]"
            >
              {saving ? <Loader2 className="w-4 h-4 animate-spin" /> : <Save className="w-4 h-4" />}
              Сохранить изменения
            </Button>
            <Button
              variant="outline"
              onClick={() => { setConfirmReset(true); setResetError(null) }}
              className="flex items-center gap-2 rounded-xl border-white/[0.1] bg-white/[0.03] text-white/50 hover:bg-white/[0.07]"
            >
              <RotateCcw className="w-4 h-4" />
              Сбросить
            </Button>
            {saved && (
              <span className="flex items-center gap-1.5 text-sm text-[#6ec89a] font-semibold">
                <CheckCircle2 className="w-4 h-4" />Сохранено
              </span>
            )}
          </div>
        </>
      ) : null}

      {/* Reset confirm */}
      {confirmReset && (
        <div className="fixed inset-0 bg-black/70 z-50 flex items-center justify-center p-4 backdrop-blur-sm">
          <div className="bg-[#0d1c24] rounded-2xl shadow-[0_32px_80px_rgba(0,0,0,0.7)] border border-white/[0.08] w-full max-w-sm p-6">
            <div className="flex items-center gap-3 mb-4">
              <div className="w-10 h-10 bg-amber-500/10 rounded-xl flex items-center justify-center">
                <AlertTriangle className="w-5 h-5 text-amber-400" />
              </div>
              <h2 className="text-lg font-bold text-white/90">Сбросить настройки?</h2>
            </div>
            <p className="text-white/40 text-sm mb-6">
              Все цены распыления будут сброшены до заводских значений
              (Common: 20, Rare: 35, Epic: 60, Legendary: 90).
            </p>
            {resetError && (
              <div className="mb-4 p-3 bg-red-500/10 rounded-xl text-red-400 text-sm border border-red-500/20">
                {resetError}
              </div>
            )}
            <div className="flex gap-2">
              <Button
                variant="outline"
                onClick={() => setConfirmReset(false)}
                disabled={resetting}
                className="flex-1 rounded-xl border-white/[0.1] bg-white/[0.03] text-white/60 hover:bg-white/[0.07]"
              >
                Отмена
              </Button>
              <Button
                onClick={handleReset}
                disabled={resetting}
                className="flex-1 rounded-xl bg-amber-500 hover:bg-amber-600 text-white border-0 font-bold"
              >
                {resetting ? <Loader2 className="w-4 h-4 animate-spin mr-1" /> : null}
                Сбросить
              </Button>
            </div>
          </div>
        </div>
      )}
    </div>
  )
}
