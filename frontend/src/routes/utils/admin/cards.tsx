import { useEffect, useRef, useState } from 'react'
import { createFileRoute } from '@tanstack/react-router'
import {
  adminGetCards,
  adminCreateCard,
  adminUpdateCard,
  adminDeleteCard,
  adminUploadImage,
  type AdminCard,
  type AdminCardCreate,
} from '#/lib/admin-api'
import { Button } from '#/components/ui/button'
import { Input } from '#/components/ui/input'
import { Label } from '#/components/ui/label'
import {
  Plus,
  Search,
  Pencil,
  Trash2,
  X,
  Upload,
  ChevronLeft,
  ChevronRight,
  Loader2,
} from 'lucide-react'

export const Route = createFileRoute('/utils/admin/cards')({
  component: AdminCardsPage,
})

type CardRarity = 'common' | 'rare' | 'epic' | 'legendary'
type CardCategory =
  | 'deposit' | 'credit' | 'investment' | 'cashback'
  | 'transfer' | 'insurance' | 'lifestyle' | 'special'

const RARITIES: CardRarity[] = ['common', 'rare', 'epic', 'legendary']
const CATEGORIES: CardCategory[] = [
  'deposit', 'credit', 'investment', 'cashback',
  'transfer', 'insurance', 'lifestyle', 'special',
]
const RARITY_LABELS: Record<CardRarity, string> = {
  common: 'Обычная', rare: 'Редкая', epic: 'Эпическая', legendary: 'Легендарная',
}
const CATEGORY_LABELS: Record<CardCategory, string> = {
  deposit: 'Вклад', credit: 'Кредит', investment: 'Инвестиции', cashback: 'Кэшбэк',
  transfer: 'Переводы', insurance: 'Страхование', lifestyle: 'Лайфстайл', special: 'Особая',
}
const RARITY_COLORS: Record<CardRarity, string> = {
  common: '#6b7280', rare: '#3b82f6', epic: '#8b5cf6', legendary: '#f59e0b',
}

const PAGE_SIZE = 20

const EMPTY_FORM: AdminCardCreate = {
  name: '', rarity: 'common', category: 'deposit',
  top: 5, right: 5, bottom: 5, left: 5,
  description: '', image_url: '', season: 1, is_promo: false,
}

// Shared dark input className
const darkInput = 'bg-white/[0.06] border-white/[0.08] text-white/90 placeholder:text-white/25 focus-visible:border-[#4fb8b2]/50 focus-visible:ring-[#4fb8b2]/15'
const darkSelect = 'bg-[#0a1620] border border-white/[0.08] text-white/85 outline-none'

function AdminCardsPage() {
  const [cards, setCards] = useState<AdminCard[]>([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const [page, setPage] = useState(0)

  const [search, setSearch] = useState('')
  const [filterRarity, setFilterRarity] = useState('')
  const [filterCategory, setFilterCategory] = useState('')
  const searchTimeout = useRef<ReturnType<typeof setTimeout> | null>(null)

  const [modalOpen, setModalOpen] = useState(false)
  const [editCard, setEditCard] = useState<AdminCard | null>(null)
  const [form, setForm] = useState<AdminCardCreate>(EMPTY_FORM)
  const [formError, setFormError] = useState<string | null>(null)
  const [saving, setSaving] = useState(false)

  const [deleteId, setDeleteId] = useState<number | null>(null)
  const [deleting, setDeleting] = useState(false)

  const fileRef = useRef<HTMLInputElement>(null)
  const [uploading, setUploading] = useState(false)

  async function fetchCards(pg = page, s = search, r = filterRarity, c = filterCategory) {
    setLoading(true)
    setError(null)
    try {
      const data = await adminGetCards({
        search: s || undefined, rarity: r || undefined,
        category: c || undefined,
        skip: pg * PAGE_SIZE, limit: PAGE_SIZE + 1,
      })
      setCards(data.slice(0, PAGE_SIZE))
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Ошибка загрузки')
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    fetchCards(0, search, filterRarity, filterCategory)
    setPage(0)
  }, [filterRarity, filterCategory])

  useEffect(() => {
    if (searchTimeout.current) clearTimeout(searchTimeout.current)
    searchTimeout.current = setTimeout(() => {
      fetchCards(0, search, filterRarity, filterCategory)
      setPage(0)
    }, 400)
    return () => { if (searchTimeout.current) clearTimeout(searchTimeout.current) }
  }, [search])

  function openCreate() {
    setEditCard(null); setForm(EMPTY_FORM); setFormError(null); setModalOpen(true)
  }
  function openEdit(card: AdminCard) {
    setEditCard(card)
    setForm({
      name: card.name, rarity: card.rarity, category: card.category,
      top: card.top, right: card.right, bottom: card.bottom, left: card.left,
      description: card.description ?? '', image_url: card.image_url ?? '',
      season: card.season, is_promo: card.is_promo,
    })
    setFormError(null); setModalOpen(true)
  }

  async function handleSave() {
    if (!form.name.trim()) { setFormError('Введите название'); return }
    setFormError(null); setSaving(true)
    try {
      const payload = { ...form, name: form.name.trim(), description: form.description || null, image_url: form.image_url || null }
      if (editCard) await adminUpdateCard(editCard.id, payload)
      else await adminCreateCard(payload)
      setModalOpen(false)
      fetchCards(page, search, filterRarity, filterCategory)
    } catch (err) {
      setFormError(err instanceof Error ? err.message : 'Ошибка сохранения')
    } finally { setSaving(false) }
  }

  async function handleDelete() {
    if (!deleteId) return
    setDeleting(true)
    try {
      await adminDeleteCard(deleteId)
      setDeleteId(null)
      fetchCards(page, search, filterRarity, filterCategory)
    } catch (err) {
      alert(err instanceof Error ? err.message : 'Ошибка удаления')
    } finally { setDeleting(false) }
  }

  async function handleImageUpload(e: React.ChangeEvent<HTMLInputElement>) {
    const file = e.target.files?.[0]
    if (!file) return
    setUploading(true)
    try {
      const { url } = await adminUploadImage(file)
      setForm((f) => ({ ...f, image_url: url }))
    } catch (err) {
      alert(err instanceof Error ? err.message : 'Ошибка загрузки')
    } finally {
      setUploading(false)
      if (fileRef.current) fileRef.current.value = ''
    }
  }

  const hasNext = cards.length === PAGE_SIZE
  const hasPrev = page > 0

  return (
    <div className="space-y-6 max-w-6xl">
      {/* Header */}
      <div className="flex items-start justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-white/90 tracking-tight">Карточки</h1>
          <p className="text-white/40 text-sm mt-1">Управление игровыми карточками</p>
        </div>
        <Button
          onClick={openCreate}
          className="flex items-center gap-2 bg-[#FFDD2A] text-black hover:bg-[#f0d000] border-0 font-bold rounded-xl shadow-[0_4px_16px_rgba(255,221,42,0.3)] flex-shrink-0"
        >
          <Plus className="w-4 h-4" />Создать
        </Button>
      </div>

      {/* Filters */}
      <div className="bg-[#0d1c24] rounded-2xl p-4 border border-white/[0.07]">
        <div className="flex flex-wrap gap-3">
          <div className="relative flex-1 min-w-48">
            <Search className="absolute left-3 top-1/2 -translate-y-1/2 w-4 h-4 text-white/30" />
            <Input
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="Поиск по названию..."
              className={`pl-9 h-10 rounded-xl ${darkInput}`}
            />
          </div>
          <select
            value={filterRarity}
            onChange={(e) => setFilterRarity(e.target.value)}
            className={`h-10 px-3 rounded-xl text-sm font-semibold cursor-pointer ${darkSelect}`}
          >
            <option value="">Все редкости</option>
            {RARITIES.map((r) => <option key={r} value={r}>{RARITY_LABELS[r]}</option>)}
          </select>
          <select
            value={filterCategory}
            onChange={(e) => setFilterCategory(e.target.value)}
            className={`h-10 px-3 rounded-xl text-sm font-semibold cursor-pointer ${darkSelect}`}
          >
            <option value="">Все категории</option>
            {CATEGORIES.map((c) => <option key={c} value={c}>{CATEGORY_LABELS[c]}</option>)}
          </select>
        </div>
      </div>

      {/* Table */}
      <div className="bg-[#0d1c24] rounded-2xl border border-white/[0.07] shadow-[0_8px_32px_rgba(0,0,0,0.4)] overflow-hidden">
        {loading ? (
          <div className="flex items-center justify-center py-16">
            <Loader2 className="w-6 h-6 text-[#4fb8b2] animate-spin" />
          </div>
        ) : error ? (
          <div className="py-12 text-center text-red-400 text-sm">{error}</div>
        ) : cards.length === 0 ? (
          <div className="py-12 text-center text-white/30 text-sm">Карточки не найдены</div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead>
                <tr className="border-b border-white/[0.06] bg-[#0a1620]">
                  {['ID', 'Название', 'Редкость', 'Категория', 'Стороны', 'Сезон', ''].map((h, i) => (
                    <th
                      key={i}
                      className={`text-left px-4 py-3 font-bold text-white/35 text-xs uppercase tracking-wide ${
                        i === 2 ? 'hidden md:table-cell' :
                        i === 3 ? 'hidden lg:table-cell' :
                        i === 4 ? 'hidden lg:table-cell' :
                        i === 5 ? 'hidden sm:table-cell' : ''
                      } ${i === 6 ? 'text-right' : ''}`}
                    >
                      {h}
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {cards.map((card, idx) => (
                  <tr
                    key={card.id}
                    className={`border-b border-white/[0.04] hover:bg-white/[0.02] transition-colors ${idx === cards.length - 1 ? 'border-b-0' : ''}`}
                  >
                    <td className="px-4 py-3 text-white/30 tabular-nums font-mono text-xs">{card.id}</td>
                    <td className="px-4 py-3">
                      <div className="flex items-center gap-2">
                        {card.image_url && (
                          <img src={card.image_url} alt={card.name} className="w-7 h-7 rounded-lg object-cover flex-shrink-0 opacity-80" />
                        )}
                        <div>
                          <p className="font-bold text-white/85">{card.name}</p>
                          {card.is_promo && <span className="text-xs text-[#FFDD2A] font-bold">PROMO</span>}
                        </div>
                      </div>
                    </td>
                    <td className="px-4 py-3 hidden md:table-cell">
                      <span
                        className="inline-flex items-center px-2 py-0.5 rounded-full text-xs font-bold text-white"
                        style={{ backgroundColor: RARITY_COLORS[card.rarity as CardRarity] + '99' }}
                      >
                        {RARITY_LABELS[card.rarity as CardRarity] ?? card.rarity}
                      </span>
                    </td>
                    <td className="px-4 py-3 text-white/45 hidden lg:table-cell">
                      {CATEGORY_LABELS[card.category as CardCategory] ?? card.category}
                    </td>
                    <td className="px-4 py-3 text-center hidden lg:table-cell">
                      <span className="font-mono text-xs text-[#4fb8b2] font-bold">
                        {card.top}/{card.right}/{card.bottom}/{card.left}
                      </span>
                    </td>
                    <td className="px-4 py-3 text-center hidden sm:table-cell">
                      <span className="text-white/30 text-xs">{card.season}</span>
                    </td>
                    <td className="px-4 py-3">
                      <div className="flex items-center justify-end gap-1">
                        <button
                          onClick={() => openEdit(card)}
                          className="p-1.5 rounded-lg hover:bg-[#4fb8b2]/10 text-[#4fb8b2]/60 hover:text-[#4fb8b2] transition-colors"
                        >
                          <Pencil className="w-3.5 h-3.5" />
                        </button>
                        <button
                          onClick={() => setDeleteId(card.id)}
                          className="p-1.5 rounded-lg hover:bg-red-500/10 text-red-500/40 hover:text-red-400 transition-colors"
                        >
                          <Trash2 className="w-3.5 h-3.5" />
                        </button>
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}

        {/* Pagination */}
        {!loading && !error && (hasPrev || hasNext) && (
          <div className="flex items-center justify-between px-4 py-3 border-t border-white/[0.06] bg-[#0a1620]">
            <span className="text-xs text-white/30">Страница {page + 1}</span>
            <div className="flex gap-2">
              <button
                onClick={() => { const p = page - 1; setPage(p); fetchCards(p, search, filterRarity, filterCategory) }}
                disabled={!hasPrev}
                className="p-1.5 rounded-lg hover:bg-white/[0.05] disabled:opacity-30 transition-colors"
              >
                <ChevronLeft className="w-4 h-4 text-white/60" />
              </button>
              <button
                onClick={() => { const p = page + 1; setPage(p); fetchCards(p, search, filterRarity, filterCategory) }}
                disabled={!hasNext}
                className="p-1.5 rounded-lg hover:bg-white/[0.05] disabled:opacity-30 transition-colors"
              >
                <ChevronRight className="w-4 h-4 text-white/60" />
              </button>
            </div>
          </div>
        )}
      </div>

      {/* Card modal */}
      {modalOpen && (
        <div className="fixed inset-0 bg-black/70 z-50 flex items-center justify-center p-4 overflow-y-auto backdrop-blur-sm">
          <div className="bg-[#0d1c24] rounded-2xl shadow-[0_32px_80px_rgba(0,0,0,0.7)] border border-white/[0.08] w-full max-w-xl my-4">
            <div className="flex items-center justify-between px-6 py-4 border-b border-white/[0.06]">
              <h2 className="text-lg font-bold text-white/90">
                {editCard ? 'Редактировать карточку' : 'Создать карточку'}
              </h2>
              <button onClick={() => setModalOpen(false)} className="p-1.5 rounded-lg hover:bg-white/[0.05] transition-colors">
                <X className="w-5 h-5 text-white/40" />
              </button>
            </div>

            <div className="px-6 py-5 space-y-4 overflow-y-auto max-h-[calc(100vh-200px)]">
              {/* Name */}
              <div className="space-y-1.5">
                <Label className="text-white/50 font-semibold text-xs uppercase tracking-wide">Название *</Label>
                <Input value={form.name} onChange={(e) => setForm((f) => ({ ...f, name: e.target.value }))}
                  placeholder="Название карточки" className={`rounded-xl ${darkInput}`} maxLength={128} />
              </div>

              {/* Rarity + Category */}
              <div className="grid grid-cols-2 gap-3">
                <div className="space-y-1.5">
                  <Label className="text-white/50 font-semibold text-xs uppercase tracking-wide">Редкость *</Label>
                  <select value={form.rarity} onChange={(e) => setForm((f) => ({ ...f, rarity: e.target.value as CardRarity }))}
                    className={`w-full h-9 px-3 rounded-xl text-sm font-semibold ${darkSelect}`}>
                    {RARITIES.map((r) => <option key={r} value={r}>{RARITY_LABELS[r]}</option>)}
                  </select>
                </div>
                <div className="space-y-1.5">
                  <Label className="text-white/50 font-semibold text-xs uppercase tracking-wide">Категория *</Label>
                  <select value={form.category} onChange={(e) => setForm((f) => ({ ...f, category: e.target.value as CardCategory }))}
                    className={`w-full h-9 px-3 rounded-xl text-sm font-semibold ${darkSelect}`}>
                    {CATEGORIES.map((c) => <option key={c} value={c}>{CATEGORY_LABELS[c]}</option>)}
                  </select>
                </div>
              </div>

              {/* Sides */}
              <div className="space-y-1.5">
                <Label className="text-white/50 font-semibold text-xs uppercase tracking-wide">Стороны (1–10) *</Label>
                <div className="grid grid-cols-4 gap-2">
                  {(['top', 'right', 'bottom', 'left'] as const).map((side) => (
                    <div key={side} className="space-y-1">
                      <p className="text-xs text-white/30 text-center font-medium">
                        {side === 'top' ? '↑' : side === 'right' ? '→' : side === 'bottom' ? '↓' : '←'}
                      </p>
                      <Input
                        type="number" min={1} max={10} value={form[side]}
                        onChange={(e) => setForm((f) => ({ ...f, [side]: Math.min(10, Math.max(1, parseInt(e.target.value) || 1)) }))}
                        className={`text-center rounded-xl font-bold ${darkInput}`}
                      />
                    </div>
                  ))}
                </div>
              </div>

              {/* Season + Promo */}
              <div className="grid grid-cols-2 gap-3">
                <div className="space-y-1.5">
                  <Label className="text-white/50 font-semibold text-xs uppercase tracking-wide">Сезон</Label>
                  <Input type="number" min={1} value={form.season}
                    onChange={(e) => setForm((f) => ({ ...f, season: Math.max(1, parseInt(e.target.value) || 1) }))}
                    className={`rounded-xl ${darkInput}`} />
                </div>
                <div className="space-y-1.5">
                  <Label className="text-white/50 font-semibold text-xs uppercase tracking-wide">Промо</Label>
                  <div className="flex items-center gap-2 h-9">
                    <input type="checkbox" id="is_promo" checked={form.is_promo}
                      onChange={(e) => setForm((f) => ({ ...f, is_promo: e.target.checked }))}
                      className="w-4 h-4 rounded accent-[#FFDD2A] cursor-pointer" />
                    <label htmlFor="is_promo" className="text-sm text-white/50 cursor-pointer">Промо-карточка</label>
                  </div>
                </div>
              </div>

              {/* Image */}
              <div className="space-y-1.5">
                <Label className="text-white/50 font-semibold text-xs uppercase tracking-wide">Изображение</Label>
                <div className="flex gap-2">
                  <Input value={form.image_url ?? ''} onChange={(e) => setForm((f) => ({ ...f, image_url: e.target.value }))}
                    placeholder="https://..." className={`rounded-xl flex-1 ${darkInput}`} />
                  <input ref={fileRef} type="file" accept="image/jpeg,image/png,image/gif,image/webp" onChange={handleImageUpload} className="hidden" />
                  <Button type="button" variant="outline" onClick={() => fileRef.current?.click()} disabled={uploading}
                    className="rounded-xl border-white/[0.1] bg-white/[0.04] text-white/60 hover:bg-white/[0.08] flex-shrink-0">
                    {uploading ? <Loader2 className="w-4 h-4 animate-spin" /> : <Upload className="w-4 h-4" />}
                  </Button>
                </div>
                {form.image_url && (
                  <img src={form.image_url} alt="preview"
                    className="mt-2 w-16 h-16 rounded-xl object-cover border border-white/[0.08] opacity-80"
                    onError={(e) => { (e.target as HTMLImageElement).style.display = 'none' }} />
                )}
              </div>

              {/* Description */}
              <div className="space-y-1.5">
                <Label className="text-white/50 font-semibold text-xs uppercase tracking-wide">Описание</Label>
                <textarea value={form.description ?? ''} onChange={(e) => setForm((f) => ({ ...f, description: e.target.value }))}
                  placeholder="Описание карточки..." rows={3}
                  className="w-full px-3 py-2 rounded-xl border border-white/[0.08] bg-white/[0.06] text-sm font-semibold text-white/85 outline-none resize-none placeholder:text-white/25 focus:border-[#4fb8b2]/50 focus:ring-2 focus:ring-[#4fb8b2]/10 transition-colors" />
              </div>

              {formError && (
                <div className="p-3 rounded-xl bg-red-500/10 border border-red-500/20 text-red-400 text-sm font-medium">{formError}</div>
              )}
            </div>

            <div className="flex items-center justify-end gap-2 px-6 py-4 border-t border-white/[0.06]">
              <Button variant="outline" onClick={() => setModalOpen(false)}
                className="rounded-xl border-white/[0.1] bg-white/[0.03] text-white/60 hover:bg-white/[0.07]">
                Отмена
              </Button>
              <Button onClick={handleSave} disabled={saving}
                className="rounded-xl bg-[#FFDD2A] text-black hover:bg-[#f0d000] border-0 font-bold shadow-[0_4px_16px_rgba(255,221,42,0.25)]">
                {saving ? <Loader2 className="w-4 h-4 animate-spin mr-2" /> : null}
                {editCard ? 'Сохранить' : 'Создать'}
              </Button>
            </div>
          </div>
        </div>
      )}

      {/* Delete confirm */}
      {deleteId !== null && (
        <div className="fixed inset-0 bg-black/70 z-50 flex items-center justify-center p-4 backdrop-blur-sm">
          <div className="bg-[#0d1c24] rounded-2xl shadow-[0_32px_80px_rgba(0,0,0,0.7)] border border-white/[0.08] w-full max-w-sm p-6">
            <h2 className="text-lg font-bold text-white/90 mb-2">Удалить карточку?</h2>
            <p className="text-white/45 text-sm mb-6">
              Это действие нельзя отменить. Карточка будет удалена из всех коллекций игроков.
            </p>
            <div className="flex gap-2">
              <Button variant="outline" onClick={() => setDeleteId(null)}
                className="flex-1 rounded-xl border-white/[0.1] bg-white/[0.03] text-white/60 hover:bg-white/[0.07]">
                Отмена
              </Button>
              <Button onClick={handleDelete} disabled={deleting}
                className="flex-1 rounded-xl bg-red-500 hover:bg-red-600 text-white border-0 font-bold">
                {deleting ? <Loader2 className="w-4 h-4 animate-spin mr-1" /> : null}
                Удалить
              </Button>
            </div>
          </div>
        </div>
      )}
    </div>
  )
}
