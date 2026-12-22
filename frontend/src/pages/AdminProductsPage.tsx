import { useCallback, useEffect, useState } from 'react'
import { api } from '../lib/api'
import { formatVnd } from '../lib/format'
import type { Product, ProductContent } from '../lib/types'

export function AdminProductsPage() {
  const [products, setProducts] = useState<Product[]>([])
  const [selected, setSelected] = useState<Product | null>(null)
  const [suggestion, setSuggestion] = useState<ProductContent | null>(null)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')

  const load = useCallback(() => {
    api.products({ size: 50 }).then((p) => setProducts(p.items)).catch((err) => setError(err.message))
  }, [])
  useEffect(load, [load])

  async function suggest(product: Product) {
    setSelected(product)
    setSuggestion(null)
    setBusy(true)
    setError('')
    try {
      setSuggestion(await api.productContent(product.id, false))
    } catch (err) {
      setError((err as Error).message)
    } finally {
      setBusy(false)
    }
  }

  async function apply() {
    if (!selected || !suggestion) return
    setBusy(true)
    try {
      // Save exactly what the admin reviewed, not a fresh (different) generation.
      await api.updateProduct(selected.id, { description: suggestion.description, image_alt: suggestion.image_alt })
      setSelected(null)
      setSuggestion(null)
      load()
    } catch (err) {
      setError((err as Error).message)
    } finally {
      setBusy(false)
    }
  }

  async function saveStock(product: Product, stock: number) {
    if (Number.isNaN(stock) || stock === product.stock) return
    try {
      await api.updateProduct(product.id, { stock })
      load()
    } catch (err) {
      setError((err as Error).message)
    }
  }

  return (
    <section className="card">
      <h1>Quản lý sản phẩm</h1>
      {error && <p className="error" role="alert">{error}</p>}
      <table>
        <thead>
          <tr><th>SKU</th><th>Tên</th><th className="num">Giá</th><th>Tồn</th><th>Alt ảnh</th><th /></tr>
        </thead>
        <tbody>
          {products.map((p) => (
            <tr key={p.id}>
              <td><code>{p.sku}</code></td>
              <td>{p.name}</td>
              <td className="num">{formatVnd(p.price)}</td>
              <td>
                <input key={`${p.id}-${p.stock}`} type="number" min={0} defaultValue={p.stock} aria-label={`Tồn kho ${p.name}`} onBlur={(e) => saveStock(p, Number(e.target.value))} />
              </td>
              <td className="small">{p.image_alt ?? <span className="muted">chưa có</span>}</td>
              <td><button onClick={() => suggest(p)} disabled={busy}>AI gợi ý</button></td>
            </tr>
          ))}
        </tbody>
      </table>

      {selected && (
        <div className="panel" role="dialog" aria-label="Gợi ý từ AI">
          <h2>Gợi ý cho {selected.name}</h2>
          {!suggestion && busy && <p className="muted">Đang tạo nội dung…</p>}
          {suggestion && (
            <>
              <label>
                Mô tả
                <textarea rows={4} value={suggestion.description} onChange={(e) => setSuggestion({ ...suggestion, description: e.target.value })} />
              </label>
              <label>
                Alt ảnh ({suggestion.image_alt.length}/125)
                <input value={suggestion.image_alt} maxLength={125} onChange={(e) => setSuggestion({ ...suggestion, image_alt: e.target.value })} />
              </label>
              <div className="actions">
                <button className="primary" onClick={apply} disabled={busy}>Lưu nội dung</button>
                <button onClick={() => setSelected(null)}>Bỏ qua</button>
              </div>
            </>
          )}
        </div>
      )}
    </section>
  )
}
