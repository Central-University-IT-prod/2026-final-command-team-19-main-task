import { useEffect, useState } from 'react'
import { createFileRoute } from '@tanstack/react-router'
import {
  adminGetRewards,
  adminCreateReward,
  adminUpdateReward,
  adminDeleteReward,
  type ClusterReward,
} from '#/lib/admin-api'
import { Button } from '#/components/ui/button'
import { Input } from '#/components/ui/input'
import { Label } from '#/components/ui/label'
import { Plus, Pencil, Trash2, X, Loader2, Trophy } from 'lucide-react'

export const Route = createFileRoute('/utils/admin/rewards')({
  component: AdminRewardsPage,
})

const CLUSTER_OPTIONS = [
  { value: 'travel_and_discovery', label: 'Путешествия', emoji: '✈️' },
  { value: 'household_and_routine', label: 'Быт и рутина', emoji: '🏠' },
  { value: 'mobility_and_auto', label: 'Мобильность и авто', emoji: '🚗' },
  { value: 'health_wellness_and_style', label: 'Здоровье и стиль', emoji: '💪' },
  { value: 'leisure_and_growth', label: 'Досуг и развитие', emoji: '📚' },
  { value: 'finance_and_administrative', label: 'Финансы', emoji: '💼' },
  { value: 'other', label: 'Другое', emoji: '🎁' },
]

const darkInput = 'bg-white/[0.06] border-white/[0.08] text-white/90 placeholder:text-white/25 focus-visible:border-[#4fb8b2]/50 focus-visible:ring-[#4fb8b2]/15'
const darkSelect = 'bg-[#0a1620] border border-white/[0.08] text-white/85 outline-none'

type FormMode = 'create' | 'edit'
interface RewardForm {
  cluster: string; rating_threshold: number; title: string; description: string; is_active: boolean
}
const EMPTY_FORM: RewardForm = {
  cluster: CLUSTER_OPTIONS[0].value, rating_threshold: 1000, title: '', description: '', is_active: true,
}

function AdminRewardsPage() {
  const [rewards, setRewards] = useState<ClusterReward[]>([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)

  const [modalOpen, setModalOpen] = useState(false)
  const [modalMode, setModalMode] = useState<FormMode>('create')
  const [editId, setEditId] = useState<number | null>(null)
  const [form, setForm] = useState<RewardForm>(EMPTY_FORM)
  const [formError, setFormError] = useState<string | null>(null)
  const [saving, setSaving] = useState(false)

  const [deleteId, setDeleteId] = useState<number | null>(null)
  const [deleting, setDeleting] = useState(false)
  const [filterCluster, setFilterCluster] = useState('')

  useEffect(() => { load() }, [])

  async function load() {
    setLoading(true); setError(null)
    try { setRewards(await adminGetRewards()) }
    catch (err) { setError(err instanceof Error ? err.message : 'Ошибка загрузки') }
    finally { setLoading(false) }
  }

  function openCreate() {
    setModalMode('create'); setEditId(null); setForm(EMPTY_FORM); setFormError(null); setModalOpen(true)
  }
  function openEdit(r: ClusterReward) {
    setModalMode('edit'); setEditId(r.id)
    setForm({ cluster: r.cluster, rating_threshold: r.rating_threshold, title: r.title, description: r.description ?? '', is_active: r.is_active })
    setFormError(null); setModalOpen(true)
  }

  async function handleSave() {
    if (!form.title.trim()) { setFormError('Введите заголовок'); return }
    setFormError(null); setSaving(true)
    try {
      if (modalMode === 'create') {
        await adminCreateReward({ cluster: form.cluster, rating_threshold: form.rating_threshold, title: form.title.trim(), description: form.description || null })
      } else if (editId !== null) {
        await adminUpdateReward(editId, { title: form.title.trim(), description: form.description || null, is_active: form.is_active })
      }
      setModalOpen(false); await load()
    } catch (err) { setFormError(err instanceof Error ? err.message : 'Ошибка сохранения') }
    finally { setSaving(false) }
  }

  async function handleDelete() {
    if (!deleteId) return
    setDeleting(true)
    try { await adminDeleteReward(deleteId); setDeleteId(null); await load() }
    catch (err) { alert(err instanceof Error ? err.message : 'Ошибка') }
    finally { setDeleting(false) }
  }

  const filtered = filterCluster ? rewards.filter((r) => r.cluster === filterCluster) : rewards
  const grouped = CLUSTER_OPTIONS.reduce((acc, c) => {
    const items = filtered.filter((r) => r.cluster === c.value).sort((a, b) => a.rating_threshold - b.rating_threshold)
    if (items.length > 0) acc.push({ ...c, rewards: items })
    return acc
  }, [] as Array<typeof CLUSTER_OPTIONS[0] & { rewards: ClusterReward[] }>)

  return (
    <div className="space-y-6 max-w-4xl">
      <div className="flex items-start justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-white/90 tracking-tight">Путь воина</h1>
          <p className="text-white/40 text-sm mt-1">Награды по кластерам и рейтингу</p>
        </div>
        <Button onClick={openCreate}
          className="flex items-center gap-2 bg-[#FFDD2A] text-black hover:bg-[#f0d000] border-0 font-bold rounded-xl shadow-[0_4px_16px_rgba(255,221,42,0.3)] flex-shrink-0">
          <Plus className="w-4 h-4" />Добавить
        </Button>
      </div>

      {/* Filter */}
      <div className="flex items-center gap-3">
        <select value={filterCluster} onChange={(e) => setFilterCluster(e.target.value)}
          className={`h-10 px-3 rounded-xl text-sm font-semibold cursor-pointer ${darkSelect}`}>
          <option value="">Все кластеры</option>
          {CLUSTER_OPTIONS.map((c) => <option key={c.value} value={c.value}>{c.emoji} {c.label}</option>)}
        </select>
        <span className="text-xs text-white/30">{filtered.length} наград</span>
      </div>

      {loading ? (
        <div className="flex items-center justify-center py-16">
          <Loader2 className="w-6 h-6 text-[#4fb8b2] animate-spin" />
        </div>
      ) : error ? (
        <div className="p-4 bg-red-500/10 rounded-2xl text-red-400 text-sm border border-red-500/20">{error}</div>
      ) : grouped.length === 0 ? (
        <div className="bg-[#0d1c24] rounded-2xl border border-white/[0.07] py-12 text-center text-white/25 text-sm">Нет наград</div>
      ) : (
        <div className="space-y-3">
          {grouped.map(({ value, label, emoji, rewards: clusterRewards }) => (
            <div key={value} className="bg-[#0d1c24] rounded-2xl border border-white/[0.07] shadow-[0_4px_16px_rgba(0,0,0,0.3)] overflow-hidden">
              <div className="flex items-center gap-3 px-5 py-3.5 bg-[#0a1620] border-b border-white/[0.06]">
                <span className="text-lg">{emoji}</span>
                <span className="font-bold text-white/75 text-sm">{label}</span>
                <span className="ml-auto text-xs text-white/30 bg-white/[0.05] px-2 py-0.5 rounded-full">{clusterRewards.length}</span>
              </div>
              <div className="divide-y divide-white/[0.04]">
                {clusterRewards.map((reward) => (
                  <div key={reward.id} className="flex items-start gap-3 px-5 py-3.5 hover:bg-white/[0.02] transition-colors">
                    <div className="w-8 h-8 bg-white/[0.04] rounded-lg flex items-center justify-center flex-shrink-0 mt-0.5">
                      <Trophy className="w-4 h-4 text-white/25" />
                    </div>
                    <div className="flex-1 min-w-0">
                      <div className="flex items-center gap-2 flex-wrap">
                        <p className="font-bold text-white/80 text-sm">{reward.title}</p>
                        <span className="text-xs bg-[#FFDD2A]/10 text-[#FFDD2A]/80 font-bold px-2 py-0.5 rounded-full tabular-nums">
                          {reward.rating_threshold}+ pts
                        </span>
                        {!reward.is_active && (
                          <span className="text-xs bg-red-500/10 text-red-400 font-bold px-2 py-0.5 rounded-full">Неактивна</span>
                        )}
                      </div>
                      {reward.description && (
                        <p className="text-xs text-white/30 mt-0.5 line-clamp-2">{reward.description}</p>
                      )}
                    </div>
                    <div className="flex items-center gap-1 flex-shrink-0">
                      <button onClick={() => openEdit(reward)}
                        className="p-1.5 rounded-lg hover:bg-[#4fb8b2]/10 text-[#4fb8b2]/40 hover:text-[#4fb8b2] transition-colors">
                        <Pencil className="w-3.5 h-3.5" />
                      </button>
                      <button onClick={() => setDeleteId(reward.id)}
                        className="p-1.5 rounded-lg hover:bg-red-500/10 text-red-500/30 hover:text-red-400 transition-colors">
                        <Trash2 className="w-3.5 h-3.5" />
                      </button>
                    </div>
                  </div>
                ))}
              </div>
            </div>
          ))}
        </div>
      )}

      {/* Modal */}
      {modalOpen && (
        <div className="fixed inset-0 bg-black/70 z-50 flex items-center justify-center p-4 backdrop-blur-sm">
          <div className="bg-[#0d1c24] rounded-2xl shadow-[0_32px_80px_rgba(0,0,0,0.7)] border border-white/[0.08] w-full max-w-md">
            <div className="flex items-center justify-between px-6 py-4 border-b border-white/[0.06]">
              <h2 className="text-lg font-bold text-white/90">
                {modalMode === 'create' ? 'Новая награда' : 'Редактировать награду'}
              </h2>
              <button onClick={() => setModalOpen(false)} className="p-1.5 rounded-lg hover:bg-white/[0.05] transition-colors">
                <X className="w-5 h-5 text-white/40" />
              </button>
            </div>

            <div className="px-6 py-5 space-y-4">
              <div className="space-y-1.5">
                <Label className="text-white/50 font-semibold text-xs uppercase tracking-wide">Кластер *</Label>
                <select value={form.cluster} onChange={(e) => setForm((f) => ({ ...f, cluster: e.target.value }))}
                  disabled={modalMode === 'edit'}
                  className={`w-full h-10 px-3 rounded-xl text-sm font-semibold disabled:opacity-50 ${darkSelect}`}>
                  {CLUSTER_OPTIONS.map((c) => <option key={c.value} value={c.value}>{c.emoji} {c.label}</option>)}
                </select>
              </div>

              <div className="space-y-1.5">
                <Label className="text-white/50 font-semibold text-xs uppercase tracking-wide">Порог рейтинга *</Label>
                <Input type="number" min={0} value={form.rating_threshold}
                  onChange={(e) => setForm((f) => ({ ...f, rating_threshold: parseInt(e.target.value) || 0 }))}
                  disabled={modalMode === 'edit'}
                  className={`rounded-xl disabled:opacity-50 ${darkInput}`} />
              </div>

              <div className="space-y-1.5">
                <Label className="text-white/50 font-semibold text-xs uppercase tracking-wide">Заголовок *</Label>
                <Input value={form.title} onChange={(e) => setForm((f) => ({ ...f, title: e.target.value }))}
                  placeholder="Название награды" className={`rounded-xl ${darkInput}`} />
              </div>

              <div className="space-y-1.5">
                <Label className="text-white/50 font-semibold text-xs uppercase tracking-wide">Описание</Label>
                <textarea value={form.description} onChange={(e) => setForm((f) => ({ ...f, description: e.target.value }))}
                  placeholder="Описание..." rows={3}
                  className="w-full px-3 py-2 rounded-xl border border-white/[0.08] bg-white/[0.06] text-sm font-semibold text-white/85 outline-none resize-none placeholder:text-white/25 focus:border-[#4fb8b2]/50 focus:ring-2 focus:ring-[#4fb8b2]/10 transition-colors" />
              </div>

              {modalMode === 'edit' && (
                <div className="flex items-center gap-2">
                  <input type="checkbox" id="reward_active" checked={form.is_active}
                    onChange={(e) => setForm((f) => ({ ...f, is_active: e.target.checked }))}
                    className="w-4 h-4 rounded accent-[#FFDD2A] cursor-pointer" />
                  <label htmlFor="reward_active" className="text-sm text-white/50 cursor-pointer font-medium">Активна</label>
                </div>
              )}

              {formError && (
                <div className="p-3 bg-red-500/10 rounded-xl text-red-400 text-sm border border-red-500/20">{formError}</div>
              )}
            </div>

            <div className="flex items-center justify-end gap-2 px-6 py-4 border-t border-white/[0.06]">
              <Button variant="outline" onClick={() => setModalOpen(false)}
                className="rounded-xl border-white/[0.1] bg-white/[0.03] text-white/60 hover:bg-white/[0.07]">
                Отмена
              </Button>
              <Button onClick={handleSave} disabled={saving}
                className="rounded-xl bg-[#FFDD2A] text-black hover:bg-[#f0d000] border-0 font-bold shadow-[0_4px_16px_rgba(255,221,42,0.25)]">
                {saving ? <Loader2 className="w-4 h-4 animate-spin mr-1" /> : null}
                {modalMode === 'create' ? 'Добавить' : 'Сохранить'}
              </Button>
            </div>
          </div>
        </div>
      )}

      {/* Delete confirm */}
      {deleteId !== null && (
        <div className="fixed inset-0 bg-black/70 z-50 flex items-center justify-center p-4 backdrop-blur-sm">
          <div className="bg-[#0d1c24] rounded-2xl shadow-[0_32px_80px_rgba(0,0,0,0.7)] border border-white/[0.08] w-full max-w-sm p-6">
            <h2 className="text-lg font-bold text-white/90 mb-2">Деактивировать награду?</h2>
            <p className="text-white/40 text-sm mb-6">Награда будет помечена как неактивная и скрыта от игроков.</p>
            <div className="flex gap-2">
              <Button variant="outline" onClick={() => setDeleteId(null)}
                className="flex-1 rounded-xl border-white/[0.1] bg-white/[0.03] text-white/60 hover:bg-white/[0.07]">
                Отмена
              </Button>
              <Button onClick={handleDelete} disabled={deleting}
                className="flex-1 rounded-xl bg-red-500 hover:bg-red-600 text-white border-0 font-bold">
                {deleting ? <Loader2 className="w-4 h-4 animate-spin mr-1" /> : null}
                Деактивировать
              </Button>
            </div>
          </div>
        </div>
      )}
    </div>
  )
}
