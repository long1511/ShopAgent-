import { describe, expect, it } from 'vitest'
import { cartReducer, cartTotal } from './cart'
import type { Product } from './types'

const product = (id: number, stock: number, price = 100): Product => ({
  id, stock, price, sku: `SKU-${id}`, name: `P${id}`, description: '', image_url: null, image_alt: null, is_active: true,
  category: { id: 1, name: 'C', slug: 'c' },
})

describe('cartReducer', () => {
  it('adds and increments a line', () => {
    let cart = cartReducer([], { type: 'add', product: product(1, 5) })
    cart = cartReducer(cart, { type: 'add', product: product(1, 5) })
    expect(cart).toHaveLength(1)
    expect(cart[0].quantity).toBe(2)
  })

  it('never exceeds stock and ignores out-of-stock products', () => {
    let cart = cartReducer([], { type: 'add', product: product(1, 1) })
    cart = cartReducer(cart, { type: 'add', product: product(1, 1) })
    expect(cart[0].quantity).toBe(1)
    expect(cartReducer([], { type: 'add', product: product(2, 0) })).toEqual([])
  })

  it('removes a line set to zero and computes totals', () => {
    let cart = cartReducer([], { type: 'add', product: product(1, 5, 1000) })
    cart = cartReducer(cart, { type: 'add', product: product(2, 5, 250) })
    cart = cartReducer(cart, { type: 'set', productId: 2, quantity: 4 })
    expect(cartTotal(cart)).toBe(2000)
    cart = cartReducer(cart, { type: 'set', productId: 1, quantity: 0 })
    expect(cart.map((l) => l.product.id)).toEqual([2])
  })
})
