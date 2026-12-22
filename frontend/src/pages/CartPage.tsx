import { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { api } from '../lib/api'
import { cartTotal } from '../lib/cart'
import { formatVnd } from '../lib/format'
import { useSession } from '../lib/session'

export function CartPage() {
  const { cart, dispatchCart } = useSession()
  const navigate = useNavigate()
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)

  async function checkout() {
    setBusy(true)
    setError('')
    try {
      await api.placeOrder(cart.map((l) => ({ product_id: l.product.id, quantity: l.quantity })))
      dispatchCart({ type: 'clear' })
      navigate('/orders')
    } catch (err) {
      setError((err as Error).message)
    } finally {
      setBusy(false)
    }
  }

  if (cart.length === 0) return <p className="muted">Giỏ hàng trống.</p>

  return (
    <section className="card">
      <h1>Giỏ hàng</h1>
      <table>
        <tbody>
          {cart.map((l) => (
            <tr key={l.product.id}>
              <td>{l.product.name}</td>
              <td>
                <input
                  type="number"
                  min={0}
                  max={l.product.stock}
                  value={l.quantity}
                  aria-label={`Số lượng ${l.product.name}`}
                  onChange={(e) => dispatchCart({ type: 'set', productId: l.product.id, quantity: Number(e.target.value) })}
                />
              </td>
              <td className="num">{formatVnd(l.product.price * l.quantity)}</td>
            </tr>
          ))}
        </tbody>
      </table>
      <p className="total">Tổng: {formatVnd(cartTotal(cart))}</p>
      {error && <p className="error" role="alert">{error}</p>}
      <button className="primary" disabled={busy} onClick={checkout}>
        {busy ? 'Đang đặt…' : 'Đặt hàng'}
      </button>
    </section>
  )
}
