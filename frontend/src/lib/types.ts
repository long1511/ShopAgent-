export interface Category {
  id: number
  name: string
  slug: string
}

export interface Product {
  id: number
  sku: string
  name: string
  description: string
  image_url: string | null
  image_alt: string | null
  price: number
  stock: number
  is_active: boolean
  category: Category
}

export interface ProductPage {
  items: Product[]
  total: number
  page: number
  size: number
}

export interface User {
  id: number
  email: string
  full_name: string
  role: 'admin' | 'customer'
}

export interface OrderItem {
  product_id: number
  product_name: string
  sku: string
  unit_price: number
  quantity: number
  line_total: number
}

export type OrderStatus = 'pending' | 'paid' | 'shipped' | 'cancelled'

export interface Order {
  code: string
  status: OrderStatus
  total: number
  created_at: string
  items: OrderItem[]
}

export interface ToolCall {
  name: string
  arguments: Record<string, unknown>
  ok: boolean
}

export interface ChatReply {
  answer: string
  tool_calls: ToolCall[]
  steps: number
}

export interface ChatTurn {
  role: 'user' | 'assistant'
  content: string
}

export interface ProductContent {
  description: string
  image_alt: string
  applied: boolean
}
