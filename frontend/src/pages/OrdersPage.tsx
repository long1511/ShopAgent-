import { useCallback, useEffect, useState } from 'react'
import { api } from '../lib/api'
import { STATUS_LABEL, formatVnd } from '../lib/format'
import { useSession } from '../lib/session'
import type { Order, OrderStatus } from '../lib/types'

const NEXT: Partial<Record<OrderStatus, OrderStatus>> = { pending: 'paid', paid: 'shipped' }

export function OrdersPage() {
  const { user } = useSession()
  const [orders, setOrders] = useState<Order[]>([])
  const [error, setError] = useState('')

  const load = useCallback(() => {
    api.orders().then(setOrders).catch((err) => setError(err.message))
  }, [])
  useEffect(load, [load])

  async function act(fn: () => Promise<unknown>) {
    setError('')
    try {
      await fn()
      load()
    } catch (err) {
      setError((err as Error).message)
    }
  }

  return (
    <section className="card">
      <h1>{user?.role === 'admin' ? 'Tất cả đơn hàng' : 'Đơn hàng của tôi'}</h1>
      {error && <p className="error" role="alert">{error}</p>}
      {orders.length === 0 && <p className="muted">Chưa có đơn hàng.</p>}
      <table>
        <tbody>
          {orders.map((o) => {
            const next = NEXT[o.status]
            return (
              <tr key={o.code}>
                <td><code>{o.code}</code></td>
                <td>{o.items.map((i) => `${i.product_name} ×${i.quantity}`).join(', ')}</td>
                <td className="num">{formatVnd(o.total)}</td>
                <td><span className={`status ${o.status}`}>{STATUS_LABEL[o.status]}</span></td>
                <td className="actions">
                  {user?.role === 'admin' && next && (
                    <button onClick={() => act(() => api.setOrderStatus(o.code, next))}>→ {STATUS_LABEL[next]}</button>
                  )}
                  {(o.status === 'pending' || (user?.role === 'admin' && o.status === 'paid')) && (
                    <button onClick={() => act(() => api.cancelOrder(o.code))}>Huỷ</button>
                  )}
                </td>
              </tr>
            )
          })}
        </tbody>
      </table>
    </section>
  )
}
