import type { ReactNode } from 'react'
import { NavLink, Navigate, Route, Routes } from 'react-router-dom'
import { useSession } from './lib/session'
import { AdminProductsPage } from './pages/AdminProductsPage'
import { CartPage } from './pages/CartPage'
import { ChatPage } from './pages/ChatPage'
import { LoginPage } from './pages/LoginPage'
import { OrdersPage } from './pages/OrdersPage'
import { ProductsPage } from './pages/ProductsPage'

function RequireUser({ admin = false, children }: { admin?: boolean; children: ReactNode }) {
  const { user, loading } = useSession()
  if (loading) return <p className="muted">Đang tải…</p>
  if (!user) return <Navigate to="/login" replace />
  if (admin && user.role !== 'admin') return <Navigate to="/" replace />
  return children
}

export default function App() {
  const { user, logout, cart } = useSession()
  const count = cart.reduce((n, l) => n + l.quantity, 0)

  return (
    <>
      <header className="topbar">
        <NavLink to="/" className="brand">ShopAgent</NavLink>
        <nav>
          <NavLink to="/" end>Sản phẩm</NavLink>
          {user && <NavLink to="/assistant">Trợ lý AI</NavLink>}
          {user && <NavLink to="/orders">Đơn hàng</NavLink>}
          {user?.role === 'admin' && <NavLink to="/admin/products">Quản trị</NavLink>}
          {user && <NavLink to="/cart">Giỏ ({count})</NavLink>}
        </nav>
        <div className="who">
          {user ? (
            <>
              <span className="muted small">{user.full_name}</span>
              <button onClick={logout}>Đăng xuất</button>
            </>
          ) : (
            <NavLink to="/login">Đăng nhập</NavLink>
          )}
        </div>
      </header>
      <main className="container">
        <Routes>
          <Route path="/" element={<ProductsPage />} />
          <Route path="/login" element={<LoginPage />} />
          <Route path="/cart" element={<RequireUser><CartPage /></RequireUser>} />
          <Route path="/orders" element={<RequireUser><OrdersPage /></RequireUser>} />
          <Route path="/assistant" element={<RequireUser><ChatPage /></RequireUser>} />
          <Route path="/admin/products" element={<RequireUser admin><AdminProductsPage /></RequireUser>} />
          <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
      </main>
    </>
  )
}
