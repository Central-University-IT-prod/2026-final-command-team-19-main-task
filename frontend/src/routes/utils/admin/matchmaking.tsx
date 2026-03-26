import { useEffect, useState } from 'react'
import { createFileRoute } from '@tanstack/react-router'
import {
  adminGetMatchmakingConfig,
  adminUpdateMatchmakingConfig,
  adminResetMatchmakingConfig,
  type MatchmakingConfigOut,
} from '#/lib/admin-api'
import { Button } from '#/components/ui/button'
import { Input } from '#/components/ui/input'
import { Label } from '#/components/ui/label'
import { Loader2, Save, CheckCircle2, RotateCcw, AlertTriangle } from 'lucide-react'

export const Route = createFileRoute('/utils/admin/matchmaking')({
  component: AdminMatchmakingPage,
})

type FormState = Omit<MatchmakingConfigOut, 'updated_at'>

const darkInput =
  'bg-white/[0.06] border-white/[0.08] text-white/90 placeholder:text-white/25 focus-visible:border-[#4fb8b2]/50 focus-visible:ring-[#4fb8b2]/15'

function AdminMatchmakingPage() {
  const [config, setConfig] = useState<MatchmakingConfigOut | null>(null)
  const [form, setForm] = useState<FormState | null>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const [saving, setSaving] = useState(false)
  const [saveError, setSaveError] = useState<string | null>(null)
  const [saved, setSaved] = useState(false)
  const [confirmReset, setConfirmReset] = useState(false)
  const [resetting, setResetting] = useState(false)
  const [resetError, setResetError] = useState<string | null>(null)

  useEffect(() => {
    adminGetMatchmakingConfig()
      .then((c) => {
        setConfig(c)
        const { updated_at, ...rest } = c
        setForm(rest)
      })
      .catch((err) => setError(err instanceof Error ? err.message : 'Ошибка загрузки'))
      .finally(() => setLoading(false))
  }, [])

  function setField(key: keyof FormState, value: number) {
    setForm((f) => (f ? { ...f, [key]: value } : f))
  }

  async function handleReset() {
    setResetting(true); setResetError(null)
    try {
      const updated = await adminResetMatchmakingConfig()
      setConfig(updated)
      const { updated_at, ...rest } = updated
      setForm(rest)
      setConfirmReset(false)
    } catch (err) {
      setResetError(err instanceof Error ? err.message : 'Ошибка сброса')
    } finally { setResetting(false) }
  }

  async function handleSave() {
    if (!form) return
    setSaving(true); setSaveError(null)
    try {
      const updated = await adminUpdateMatchmakingConfig(form as Record<string, unknown>)
      setConfig(updated)
      const { updated_at, ...rest } = updated
      setForm(rest)
      setSaved(true); setTimeout(() => setSaved(false), 3000)
    } catch (err) {
      setSaveError(err instanceof Error ? err.message : 'Ошибка сохранения')
    } finally { setSaving(false) }
  }

  function numField(
    label: string,
    key: keyof FormState,
    opts?: { min?: number; step?: number; float?: boolean; suffix?: string; hint?: string },
  ) {
    return (
      <div className="space-y-1.5">
        <Label className="text-white/40 text-xs font-bold uppercase tracking-wide">{label}</Label>
        <div className="relative">
          <Input
            type="number"
            min={opts?.min ?? 0}
            step={opts?.step ?? 1}
            value={form?.[key] ?? 0}
            onChange={(e) =>
              setField(key, opts?.float ? parseFloat(e.target.value) || 0 : parseInt(e.target.value) || 0)
            }
            className={`h-10 rounded-xl pr-12 ${darkInput}`}
          />
          {opts?.suffix && (
            <span className="absolute right-3 top-1/2 -translate-y-1/2 text-xs text-white/30 font-semibold">
              {opts.suffix}
            </span>
          )}
        </div>
        {opts?.hint && <p className="text-white/25 text-xs">{opts.hint}</p>}
      </div>
    )
  }

  const sections = [
    {
      title: 'Окно поиска',
      desc: 'Радиус подбора по рейтингу и скорость его расширения',
      color: '#4fb8b2',
      fields: () => (
        <div className="grid grid-cols-2 sm:grid-cols-3 gap-4">
          {numField('Базовый радиус', 'base_range', { min: 1, suffix: 'pts', hint: '±N очков рейтинга в начале поиска' })}
          {numField('Макс. радиус', 'max_range', { min: 1, suffix: 'pts' })}
          {numField('Расширение/сек', 'expansion_rate', { min: 1, suffix: 'pts/s' })}
        </div>
      ),
    },
    {
      title: 'Бот и новые игроки',
      desc: 'Замена соперника на бота и защита новичков',
      color: '#a78bfa',
      fields: () => (
        <div className="grid grid-cols-2 gap-4">
          {numField('Порог бота', 'bot_threshold', { min: 0, step: 0.5, float: true, suffix: 'сек', hint: 'Секунд ожидания до подстановки бота' })}
          {numField('Матчей новичка', 'new_player_matches', { min: 0, hint: 'Матчей до попадания в общий пул' })}
        </div>
      ),
    },
    {
      title: 'Качество матча',
      desc: 'Веса и минимальный порог качества (w_rating + w_wait = 1.0)',
      color: '#FFDD2A',
      fields: () => (
        <div className="grid grid-cols-2 sm:grid-cols-3 gap-4">
          {numField('Вес рейтинга', 'w_rating', { min: 0, step: 0.05, float: true, hint: 'Близость рейтинга' })}
          {numField('Вес ожидания', 'w_wait', { min: 0, step: 0.05, float: true, hint: 'Баланс времени ожидания' })}
          {numField('Мин. качество', 'min_quality', { min: 0, step: 0.05, float: true, hint: 'Порог [0.0–1.0]' })}
        </div>
      ),
    },
    {
      title: 'Экстремальный рейтинг',
      desc: 'Особые правила для очень высоких и очень низких рейтингов',
      color: '#f87171',
      fields: () => (
        <div className="grid grid-cols-2 sm:grid-cols-4 gap-4">
          {numField('Нижняя граница', 'extreme_low', { min: 0, suffix: 'pts' })}
          {numField('Верхняя граница', 'extreme_high', { min: 1, suffix: 'pts' })}
          {numField('Базовый радиус', 'extreme_base_range', { min: 1, suffix: 'pts' })}
          {numField('Расширение/сек', 'extreme_expansion_rate', { min: 1, suffix: 'pts/s' })}
        </div>
      ),
    },
    {
      title: 'Дисконнект',
      desc: 'Время до прерывания матча при потере соединения',
      color: '#6ec89a',
      fields: () => (
        <div className="max-w-48">
          {numField('Гресс-период', 'disconnect_grace_seconds', { min: 1, suffix: 'сек' })}
        </div>
      ),
    },
  ]

  return (
    <div className="space-y-6 max-w-3xl">
      <div className="flex items-start justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-white/90 tracking-tight">Матчмейкинг</h1>
          <p className="text-white/40 text-sm mt-1">
            Параметры алгоритма подбора игроков — изменения вступают в силу немедленно
          </p>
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
          <div className="space-y-3">
            {sections.map(({ title, desc, color, fields }) => (
              <div
                key={title}
                className="bg-[#0d1c24] rounded-2xl border border-white/[0.07] shadow-[0_4px_16px_rgba(0,0,0,0.3)] overflow-hidden"
              >
                <div className="flex items-center gap-3 px-5 py-4 bg-[#0a1620] border-b border-white/[0.06]">
                  <div className="w-1.5 h-8 rounded-full" style={{ backgroundColor: color }} />
                  <div>
                    <p className="font-bold text-white/85 text-sm">{title}</p>
                    <p className="text-xs text-white/35">{desc}</p>
                  </div>
                </div>
                <div className="px-5 py-5">{fields()}</div>
              </div>
            ))}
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
              Все параметры матчмейкинга будут сброшены до заводских значений.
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
