import { useState, type FormEvent } from 'react'
import { api } from '../lib/api'
import type { ChatTurn, ToolCall } from '../lib/types'

interface Message extends ChatTurn {
  tools?: ToolCall[]
}

const SUGGESTIONS = ['Có điện thoại nào dưới 5 triệu không?', 'Chuột MX còn hàng không?', 'Laptop được bảo hành bao lâu?']

export function ChatPage() {
  const [messages, setMessages] = useState<Message[]>([])
  const [input, setInput] = useState('')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')

  async function send(text: string) {
    const question = text.trim()
    if (!question || busy) return
    const history: ChatTurn[] = messages.map(({ role, content }) => ({ role, content })).slice(-10)
    setMessages((m) => [...m, { role: 'user', content: question }])
    setInput('')
    setBusy(true)
    setError('')
    try {
      const reply = await api.chat(question, history)
      setMessages((m) => [...m, { role: 'assistant', content: reply.answer, tools: reply.tool_calls }])
    } catch (err) {
      setError((err as Error).message)
    } finally {
      setBusy(false)
    }
  }

  function submit(e: FormEvent) {
    e.preventDefault()
    void send(input)
  }

  return (
    <section className="card chat">
      <h1>Trợ lý bán hàng AI</h1>
      <p className="muted small">Trợ lý tra cứu sản phẩm, tồn kho và đơn hàng của bạn bằng các công cụ của hệ thống.</p>
      <div className="messages" aria-live="polite">
        {messages.length === 0 && (
          <div className="suggestions">
            {SUGGESTIONS.map((s) => (
              <button key={s} onClick={() => void send(s)}>{s}</button>
            ))}
          </div>
        )}
        {messages.map((m, i) => (
          <div key={i} className={`bubble ${m.role}`}>
            <p>{m.content}</p>
            {m.tools && m.tools.length > 0 && (
              <ul className="tools" aria-label="Công cụ đã dùng">
                {m.tools.map((t, j) => (
                  <li key={j} className={t.ok ? 'ok' : 'fail'} title={JSON.stringify(t.arguments)}>
                    {t.ok ? '✓' : '✗'} {t.name}
                  </li>
                ))}
              </ul>
            )}
          </div>
        ))}
        {busy && <div className="bubble assistant muted">Đang trả lời…</div>}
      </div>
      {error && <p className="error" role="alert">{error}</p>}
      <form onSubmit={submit} className="composer">
        <input aria-label="Câu hỏi" value={input} maxLength={1000} onChange={(e) => setInput(e.target.value)} placeholder="Hỏi về sản phẩm, tồn kho, đơn hàng…" />
        <button className="primary" disabled={busy || !input.trim()}>Gửi</button>
      </form>
    </section>
  )
}
