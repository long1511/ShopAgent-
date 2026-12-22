import type { Product } from './types'

export interface CartLine {
  product: Product
  quantity: number
}

export type CartAction =
  | { type: 'add'; product: Product }
  | { type: 'set'; productId: number; quantity: number }
  | { type: 'clear' }

/** Pure reducer: quantities never exceed stock and lines at 0 are removed. */
export function cartReducer(lines: CartLine[], action: CartAction): CartLine[] {
  switch (action.type) {
    case 'add': {
      const existing = lines.find((l) => l.product.id === action.product.id)
      if (!existing) return action.product.stock > 0 ? [...lines, { product: action.product, quantity: 1 }] : lines
      return cartReducer(lines, { type: 'set', productId: action.product.id, quantity: existing.quantity + 1 })
    }
    case 'set':
      return lines
        .map((l) =>
          l.product.id === action.productId ? { ...l, quantity: Math.max(0, Math.min(action.quantity, l.product.stock)) } : l,
        )
        .filter((l) => l.quantity > 0)
    case 'clear':
      return []
  }
}

export const cartTotal = (lines: CartLine[]) => lines.reduce((sum, l) => sum + l.product.price * l.quantity, 0)
