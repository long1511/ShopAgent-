import { useEffect, useState } from 'react'
import { api } from '../lib/api'
import { formatVnd } from '../lib/format'
import { useSession } from '../lib/session'
import type { Category, ProductPage } from '../lib/types'

export function ProductsPage() {
  const { user, dispatchCart } = useSession()
  const [categories, setCategories] = useState<Category[]>([])
  const [q, setQ] = useState('')
  const [categoryId, setCategoryId] = useState('')
  const [sort, setSort] = useState('newest')
  const [page, setPage] = useState(1)
  const [data, setData] = useState<ProductPage | null>(null)
  const [error, setError] = useState('')

  useEffect(() => {
    api.categories().then(setCategories).catch(() => setCategories([]))
  }, [])

  useEffect(() => {
    // Debounce typing; ignore responses that arrive after a newer request started.
    let stale = false
    const timer = setTimeout(() => {
      api
        .products({ q, category_id: categoryId || undefined, sort, page, size: 9 })
        .then((res) => !stale && setData(res))
        .catch((err) => !stale && setError(err.message))
    }, 250)
    return () => {
      stale = true
      clearTimeout(timer)
    }
  }, [q, categoryId, sort, page])

  const pages = data ? Math.max(1, Math.ceil(data.total / data.size)) : 1

  return (
    <section>
      <div className="toolbar">
        <input aria-label="Tìm kiếm" placeholder="Tìm sản phẩm…" value={q} onChange={(e) => { setQ(e.target.value); setPage(1) }} />
        <select aria-label="Danh mục" value={categoryId} onChange={(e) => { setCategoryId(e.target.value); setPage(1) }}>
          <option value="">Tất cả danh mục</option>
          {categories.map((c) => (
            <option key={c.id} value={c.id}>{c.name}</option>
          ))}
        </select>
        <select aria-label="Sắp xếp" value={sort} onChange={(e) => setSort(e.target.value)}>
          <option value="newest">Mới nhất</option>
          <option value="price_asc">Giá tăng dần</option>
          <option value="price_desc">Giá giảm dần</option>
          <option value="name">Tên A–Z</option>
        </select>
      </div>
      {error && <p className="error">{error}</p>}
      <div className="grid">
        {data?.items.map((p) => (
          <article key={p.id} className="card product">
            <span className="tag">{p.category.name}</span>
            <h3>{p.name}</h3>
            <p className="price">{formatVnd(p.price)}</p>
            <p className="muted small">{p.stock > 0 ? `Còn ${p.stock}` : 'Hết hàng'} · {p.sku}</p>
            {user && (
              <button disabled={p.stock === 0} onClick={() => dispatchCart({ type: 'add', product: p })}>
                Thêm vào giỏ
              </button>
            )}
          </article>
        ))}
      </div>
      {data && data.items.length === 0 && <p className="muted">Không có sản phẩm phù hợp.</p>}
      {pages > 1 && (
        <div className="pager">
          <button disabled={page <= 1} onClick={() => setPage(page - 1)}>‹ Trước</button>
          <span>Trang {page}/{pages}</span>
          <button disabled={page >= pages} onClick={() => setPage(page + 1)}>Sau ›</button>
        </div>
      )}
    </section>
  )
}
