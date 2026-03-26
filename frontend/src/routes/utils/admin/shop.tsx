import { useEffect, useState } from 'react'
import { createFileRoute } from '@tanstack/react-router'
import {
  adminGetShopConfig,
  adminUpdateShopConfig,
  adminResetShopConfig,
  type ShopConfigOut,
  type SetConfigOut,
} from '#/lib/admin-api'
import { Button } from '#/components/ui/button'
import { Input } from '#/components/ui/input'
import { Label } from '#/components/ui/label'
import { Loader2, Save, ShoppingBag, RotateCcw, AlertTriangle } from 'lucide-react'

export const Route = createFileRoute('/utils/admin/shop')({
  component: AdminShopPage,
})

type SetKey = 'set1' | 'set2' | 'set3' | 'set4'
const SET_KEYS: SetKey[] = ['set1', 'set2', 'set3', 'set4']
const SET_BACKEND_KEYS: Record<SetKey, string> = {
  set1: 'common_pack', set2: 'rare_pack', set3: 'epic_pack', set4: 'leg_pack',
}

const darkInput = 'bg-white/[0.06] border-white/[0.08] text-white/90 placeholder:text-white/25 focus-visible:border-[#4fb8b2]/50 focus-visible:ring-[#4fb8b2]/15'

const RARITY_ITEMS = [
  { key: 'common_weight', label: 'Обычная', color: '#6b7280' },
  { key: 'rare_weight', label: 'Редкая', color: '#3b82f6' },
  { key: 'epic_weight', label: 'Эпическая', color: '#8b5cf6' },
  { key: 'legendary_weight', label: 'Легендарная', color: '#f59e0b' },
] as const

function AdminShopPage() {
  const [config, setConfig] = useState<ShopConfigOut | null>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const [editSet, setEditSet] = useState<SetKey | null>(null)
  const [form, setForm] = useState<SetConfigOut | null>(null)
  const [saving, setSaving] = useState(false)
  const [saveError, setSaveError] = useState<string | null>(null)
  const [savedKey, setSavedKey] = useState<SetKey | null>(null)
  const [confirmReset, setConfirmReset] = useState(false)
  const [resetting, setResetting] = useState(false)
  const [resetError, setResetError] = useState<string | null>(null)

  useEffect(() => {
    adminGetShopConfig()
      .then(setConfig)
      .catch((err) => setError(err instanceof Error ? err.message : 'Ошибка загрузки'))
      .finally(() => setLoading(false))
  }, [])

  function startEdit(key: SetKey) {
    if (!config) return
    setEditSet(key); setForm({ ...config[key] }); setSaveError(null)
  }
  function cancelEdit() { setEditSet(null); setForm(null); setSaveError(null) }

  async function handleReset() {
    setResetting(true); setResetError(null)
    try {
      const updated = await adminResetShopConfig()
      setConfig(updated); setConfirmReset(false); setEditSet(null); setForm(null)
    } catch (err) {
      setResetError(err instanceof Error ? err.message : 'Ошибка сброса')
    } finally { setResetting(false) }
  }

  async function handleSave(key: SetKey) {
    if (!form) return
    setSaving(true); setSaveError(null)
    try {
      const updated = await adminUpdateShopConfig({
        [SET_BACKEND_KEYS[key]]: {
          name: form.name, price: form.price,
          common_weight: form.common_weight, rare_weight: form.rare_weight,
          epic_weight: form.epic_weight, legendary_weight: form.legendary_weight,
        },
      })
      setConfig(updated); setEditSet(null); setForm(null)
      setSavedKey(key); setTimeout(() => setSavedKey(null), 2000)
    } catch (err) {
      setSaveError(err instanceof Error ? err.message : 'Ошибка сохранения')
    } finally { setSaving(false) }
  }

  function totalWeight(set: SetConfigOut) {
    return set.common_weight + set.rare_weight + set.epic_weight + set.legendary_weight
  }
  function weightPercent(weight: number, set: SetConfigOut) {
    const t = totalWeight(set); return t > 0 ? Math.round((weight / t) * 100) : 0
  }

  return (
    <div className="space-y-6 max-w-4xl">
      <div className="flex items-start justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-white/90 tracking-tight">Магазин</h1>
          <p className="text-white/40 text-sm mt-1">Настройка наборов карточек</p>
        </div>
        <Button
          variant="outline"
          onClick={() => { setConfirmReset(true); setResetError(null) }}
          disabled={!config}
          className="flex items-center gap-2 rounded-xl border-white/[0.1] bg-white/[0.03] text-white/50 hover:bg-white/[0.07] flex-shrink-0"
        >
          <RotateCcw className="w-4 h-4" />
          Сбросить
        </Button>
      </div>

      {loading ? (
        <div className="flex items-center justify-center py-16">
          <Loader2 className="w-6 h-6 text-[#4fb8b2] animate-spin" />
        </div>
      ) : error ? (
        <div className="p-4 bg-red-500/10 rounded-2xl text-red-400 text-sm border border-red-500/20">{error}</div>
      ) : config ? (
        <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
          {SET_KEYS.map((key) => {
            const set = config[key]
            const isEditing = editSet === key
            const f = isEditing && form ? form : set

            return (
              <div key={key} className="bg-[#0d1c24] rounded-2xl border border-white/[0.07] shadow-[0_8px_32px_rgba(0,0,0,0.4)] overflow-hidden">
                {/* Header */}
                <div className="flex items-center gap-3 px-5 py-4 bg-[#0a1620] border-b border-white/[0.06]">
                  <div className="w-8 h-8 bg-[#4fb8b2]/10 rounded-lg flex items-center justify-center">
                    <ShoppingBag className="w-4 h-4 text-[#4fb8b2]" />
                  </div>
                  {isEditing ? (
                    <Input value={form?.name ?? ''} onChange={(e) => setForm((f) => f ? { ...f, name: e.target.value } : f)}
                      className={`h-8 rounded-lg text-sm font-bold flex-1 ${darkInput}`} />
                  ) : (
                    <span className="font-bold text-white/85 flex-1">{set.name}</span>
                  )}
                  {savedKey === key && (
                    <span className="text-xs text-[#4fb8b2] font-bold bg-[#4fb8b2]/10 px-2 py-0.5 rounded-full">Сохранено</span>
                  )}
                </div>

                <div className="px-5 py-4 space-y-4">
                  {/* Price */}
                  <div className="space-y-1.5">
                    <Label className="text-white/40 text-xs font-bold uppercase tracking-wide">Цена (монеты)</Label>
                    {isEditing ? (
                      <Input type="number" min={1} value={form?.price ?? 0}
                        onChange={(e) => setForm((f) => f ? { ...f, price: Math.max(1, parseInt(e.target.value) || 1) } : f)}
                        className={`h-9 rounded-xl ${darkInput}`} />
                    ) : (
                      <p className="text-2xl font-bold text-white/90">{set.price}</p>
                    )}
                  </div>

                  {/* Weights */}
                  <div className="space-y-2">
                    <Label className="text-white/40 text-xs font-bold uppercase tracking-wide">Веса редкостей</Label>
                    {RARITY_ITEMS.map(({ key: wKey, label, color }) => (
                      <div key={wKey} className="flex items-center gap-2">
                        <span className="w-2 h-2 rounded-full flex-shrink-0" style={{ backgroundColor: color }} />
                        <span className="text-sm text-white/45 w-24 flex-shrink-0">{label}</span>
                        {isEditing ? (
                          <Input type="number" min={0} step={0.1} value={form?.[wKey] ?? 0}
                            onChange={(e) => setForm((f) => f ? { ...f, [wKey]: parseFloat(e.target.value) || 0 } : f)}
                            className={`h-7 rounded-lg text-xs w-20 ${darkInput}`} />
                        ) : (
                          <div className="flex items-center gap-2 flex-1">
                            <div className="flex-1 h-1 bg-white/[0.06] rounded-full overflow-hidden">
                              <div className="h-full rounded-full" style={{ width: `${weightPercent(set[wKey], set)}%`, backgroundColor: color + 'aa' }} />
                            </div>
                            <span className="text-xs font-bold text-white/50 tabular-nums w-8 text-right">
                              {weightPercent(set[wKey], set)}%
                            </span>
                          </div>
                        )}
                      </div>
                    ))}
                  </div>

                  {saveError && isEditing && (
                    <div className="p-2 bg-red-500/10 rounded-lg text-red-400 text-xs border border-red-500/20">{saveError}</div>
                  )}

                  <div className="flex gap-2 pt-1">
                    {isEditing ? (
                      <>
                        <Button variant="outline" size="sm" onClick={cancelEdit}
                          className="flex-1 rounded-xl border-white/[0.1] bg-white/[0.03] text-white/60 hover:bg-white/[0.07] text-xs">
                          Отмена
                        </Button>
                        <Button size="sm" onClick={() => handleSave(key)} disabled={saving}
                          className="flex-1 rounded-xl bg-[#FFDD2A] text-black hover:bg-[#f0d000] border-0 font-bold text-xs shadow-[0_2px_12px_rgba(255,221,42,0.25)]">
                          {saving ? <Loader2 className="w-3 h-3 animate-spin mr-1" /> : <Save className="w-3 h-3 mr-1" />}
                          Сохранить
                        </Button>
                      </>
                    ) : (
                      <Button size="sm" variant="outline" onClick={() => startEdit(key)}
                        disabled={editSet !== null && editSet !== key}
                        className="w-full rounded-xl border-white/[0.1] bg-white/[0.03] text-white/60 hover:bg-white/[0.07] text-xs">
                        Редактировать
                      </Button>
                    )}
                  </div>
                </div>
              </div>
            )
          })}
        </div>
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
              Все параметры наборов карточек будут сброшены до заводских значений.
            </p>
            {resetError && (
              <div className="mb-4 p-3 bg-red-500/10 rounded-xl text-red-400 text-sm border border-red-500/20">{resetError}</div>
            )}
            <div className="flex gap-2">
              <Button variant="outline" onClick={() => setConfirmReset(false)} disabled={resetting}
                className="flex-1 rounded-xl border-white/[0.1] bg-white/[0.03] text-white/60 hover:bg-white/[0.07]">
                Отмена
              </Button>
              <Button onClick={handleReset} disabled={resetting}
                className="flex-1 rounded-xl bg-amber-500 hover:bg-amber-600 text-white border-0 font-bold">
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
