import { fireEvent, render, screen } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { ChatPage } from './ChatPage'

afterEach(() => vi.unstubAllGlobals())

describe('ChatPage', () => {
  it('shows the answer and which tools the agent used', async () => {
    const reply = {
      answer: '- Redmi Note 13: 4.690.000đ',
      steps: 2,
      tool_calls: [{ name: 'search_products', arguments: { max_price: 5000000 }, ok: true }],
    }
    const fetchMock = vi.fn().mockResolvedValue(new Response(JSON.stringify(reply), { status: 200 }))
    vi.stubGlobal('fetch', fetchMock)

    render(<ChatPage />)
    fireEvent.change(screen.getByLabelText('Câu hỏi'), { target: { value: 'Điện thoại dưới 5 triệu' } })
    fireEvent.click(screen.getByText('Gửi'))

    expect(await screen.findByText(/Redmi Note 13/)).toBeInTheDocument()
    expect(screen.getByText(/search_products/)).toBeInTheDocument()
    const body = JSON.parse(fetchMock.mock.calls[0][1].body)
    expect(body).toEqual({ message: 'Điện thoại dưới 5 triệu', history: [] })
  })

  it('shows API errors', async () => {
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue(new Response(JSON.stringify({ detail: 'Bạn hỏi nhanh quá' }), { status: 429 })))
    render(<ChatPage />)
    fireEvent.click(screen.getByText('Laptop được bảo hành bao lâu?'))
    expect(await screen.findByRole('alert')).toHaveTextContent('Bạn hỏi nhanh quá')
  })
})
