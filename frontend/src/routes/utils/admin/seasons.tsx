import { useEffect, useState } from 'react'
import { createFileRoute } from '@tanstack/react-router'
import { adminGetSeasons, adminEndSeason, type AdminSeasonOut } from '#/lib/admin-api'
import { Button } from '#/components/ui/button'
import { Loader2, CheckCircle, Clock, ChevronRight, AlertTriangle } from 'lucide-react'

export const Route = createFileRoute('/utils/admin/seasons')({
  component: AdminSeasonsPage,
})

function AdminSeasonsPage() {
  const [seasons, setSeasons] = useState<AdminSeasonOut[]>([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const [ending, setEnding] = useState(false)
  const [endError, setEndError] = useState<string | null>(null)
  const [confirmEnd, setConfirmEnd] = useState(false)

  const activeSeason = seasons.find((s) => s.is_active)

  useEffect(() => { load() }, [])

  async function load() {
    setLoading(true); setError(null)
    try { setSeasons(await adminGetSeasons()) }
    catch (err) { setError(err instanceof Error ? err.message : 'Ошибка загрузки') }
    finally { setLoading(false) }
  }

  async function handleEndSeason() {
    setEnding(true); setEndError(null)
    try { await adminEndSeason(); setConfirmEnd(false); await load() }
    catch (err) { setEndError(err instanceof Error ? err.message : 'Ошибка завершения') }
    finally { setEnding(false) }
  }

  function daysLeft(endDate: string) {
    return Math.max(0, Math.ceil((new Date(endDate).getTime() - Date.now()) / 86400000))
  }
  function progress(season: AdminSeasonOut) {
    const s = new Date(season.start_date).getTime()
    const e = new Date(season.end_date).getTime()
    return Math.min(100, Math.max(0, ((Date.now() - s) / (e - s)) * 100))
  }

  return (
    <div className="space-y-6 max-w-3xl">
      <div className="flex items-start justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-white/90 tracking-tight">Сезоны</h1>
          <p className="text-white/40 text-sm mt-1">Управление игровыми сезонами</p>
        </div>
        {activeSeason && (
          <Button onClick={() => setConfirmEnd(true)}
            className="flex-shrink-0 flex items-center gap-2 rounded-xl bg-white/[0.07] text-white/75 hover:bg-white/[0.12] border border-white/[0.1] font-bold">
            <ChevronRight className="w-4 h-4" />Завершить сезон
          </Button>
        )}
      </div>

      {/* Active season banner */}
      {activeSeason && (
        <div className="bg-[#0d1c24] rounded-2xl p-5 border border-[#4fb8b2]/20 shadow-[0_0_0_1px_rgba(79,184,178,0.08),0_8px_32px_rgba(0,0,0,0.4)]">
          <div className="flex items-center gap-2 mb-3">
            <span className="w-2 h-2 rounded-full bg-[#4fb8b2] animate-pulse" />
            <span className="text-xs font-bold text-[#4fb8b2] uppercase tracking-wide">Активный сезон</span>
          </div>
          <div className="flex items-start justify-between gap-4">
            <div>
              <p className="text-xl font-bold text-white/90">{activeSeason.name}</p>
              <p className="text-sm text-white/40 mt-0.5">
                {new Date(activeSeason.start_date).toLocaleDateString('ru-RU')} — {new Date(activeSeason.end_date).toLocaleDateString('ru-RU')}
              </p>
            </div>
            <div className="text-right flex-shrink-0">
              <p className="text-2xl font-bold text-white/90 tabular-nums">{daysLeft(activeSeason.end_date)}</p>
              <p className="text-xs text-white/35">дней осталось</p>
            </div>
          </div>
          <div className="mt-3">
            <div className="h-1.5 bg-white/[0.06] rounded-full overflow-hidden">
              <div className="h-full bg-[#4fb8b2] rounded-full transition-all duration-500" style={{ width: `${progress(activeSeason)}%` }} />
            </div>
          </div>
        </div>
      )}

      {/* List */}
      {loading ? (
        <div className="flex items-center justify-center py-16">
          <Loader2 className="w-6 h-6 text-[#4fb8b2] animate-spin" />
        </div>
      ) : error ? (
        <div className="p-4 bg-red-500/10 rounded-2xl text-red-400 text-sm border border-red-500/20">{error}</div>
      ) : (
        <div className="bg-[#0d1c24] rounded-2xl border border-white/[0.07] shadow-[0_8px_32px_rgba(0,0,0,0.4)] overflow-hidden">
          <div className="px-5 py-3 bg-[#0a1620] border-b border-white/[0.06]">
            <p className="text-xs font-bold text-white/30 uppercase tracking-wide">Все сезоны ({seasons.length})</p>
          </div>
          {seasons.length === 0 ? (
            <div className="py-12 text-center text-white/25 text-sm">Сезоны не найдены</div>
          ) : (
            <div className="divide-y divide-white/[0.04]">
              {seasons.map((season) => (
                <div key={season.id} className="flex items-center gap-4 px-5 py-4 hover:bg-white/[0.02] transition-colors">
                  <div className={`w-10 h-10 rounded-xl flex items-center justify-center flex-shrink-0 ${season.is_active ? 'bg-[#4fb8b2]/10' : 'bg-white/[0.04]'}`}>
                    {season.is_active
                      ? <CheckCircle className="w-5 h-5 text-[#4fb8b2]" />
                      : <Clock className="w-5 h-5 text-white/25" />}
                  </div>
                  <div className="flex-1 min-w-0">
                    <div className="flex items-center gap-2">
                      <p className="font-bold text-white/80 truncate">{season.name}</p>
                      {season.is_active && (
                        <span className="text-xs bg-[#4fb8b2]/10 text-[#4fb8b2] font-bold px-2 py-0.5 rounded-full flex-shrink-0">Активный</span>
                      )}
                    </div>
                    <p className="text-xs text-white/30 mt-0.5">
                      {new Date(season.start_date).toLocaleDateString('ru-RU')} — {new Date(season.end_date).toLocaleDateString('ru-RU')}
                    </p>
                  </div>
                  <div className="text-right flex-shrink-0">
                    <p className="text-xs font-bold text-white/35">№{season.number}</p>
                    {season.is_active && <p className="text-xs text-[#4fb8b2] font-semibold">{daysLeft(season.end_date)} дн.</p>}
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>
      )}

      {/* Confirm dialog */}
      {confirmEnd && (
        <div className="fixed inset-0 bg-black/70 z-50 flex items-center justify-center p-4 backdrop-blur-sm">
          <div className="bg-[#0d1c24] rounded-2xl shadow-[0_32px_80px_rgba(0,0,0,0.7)] border border-white/[0.08] w-full max-w-sm p-6">
            <div className="flex items-center gap-3 mb-4">
              <div className="w-10 h-10 bg-amber-500/10 rounded-xl flex items-center justify-center">
                <AlertTriangle className="w-5 h-5 text-amber-400" />
              </div>
              <h2 className="text-lg font-bold text-white/90">Завершить сезон?</h2>
            </div>
            <p className="text-white/45 text-sm mb-2">
              Сезон <strong className="text-white/70">{activeSeason?.name}</strong> будет принудительно завершён и сразу начнётся следующий.
            </p>
            <p className="text-white/30 text-sm mb-6">Рейтинги и достижения будут зафиксированы.</p>
            {endError && (
              <div className="mb-4 p-3 bg-red-500/10 rounded-xl text-red-400 text-sm border border-red-500/20">{endError}</div>
            )}
            <div className="flex gap-2">
              <Button variant="outline" onClick={() => { setConfirmEnd(false); setEndError(null) }} disabled={ending}
                className="flex-1 rounded-xl border-white/[0.1] bg-white/[0.03] text-white/60 hover:bg-white/[0.07]">
                Отмена
              </Button>
              <Button onClick={handleEndSeason} disabled={ending}
                className="flex-1 rounded-xl bg-white/[0.09] text-white/85 hover:bg-white/[0.14] border border-white/[0.12] font-bold">
                {ending ? <Loader2 className="w-4 h-4 animate-spin mr-1" /> : null}
                Завершить
              </Button>
            </div>
          </div>
        </div>
      )}
    </div>
  )
}
