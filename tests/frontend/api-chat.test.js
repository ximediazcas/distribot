import { describe, it, expect, beforeEach, vi } from 'vitest'
import { sendMessage, fetchHistory } from '../../frontend/js/api/chat.js'

describe('api/chat', () => {
  beforeEach(() => {
    vi.clearAllMocks()
    global.fetch = vi.fn()
  })

  describe('sendMessage', () => {
    it('envía POST a /chat con mensajes', async () => {
      global.fetch.mockResolvedValue({ ok: true, json: async () => ({ success: true, data: 'response' }) })
      await sendMessage([{ role: 'user', content: 'Hello' }])
      expect(global.fetch).toHaveBeenCalledWith(
        expect.stringContaining('/chat'),
        expect.objectContaining({ method: 'POST' })
      )
    })

    it('maneja error de red (502/503 con HTML)', async () => {
      global.fetch.mockResolvedValue({
        ok: false, status: 502,
        text: async () => '<html>Bad Gateway</html>',
        headers: { 'content-type': 'text/html' }
      })
      await expect(sendMessage([{ role: 'user', content: 'test' }])).rejects.toThrow()
    })

    it('maneja timeout gracefully', async () => {
      global.fetch.mockRejectedValue(new Error('Timeout'))
      await expect(sendMessage([{ role: 'user', content: 'test' }])).rejects.toThrow()
    })
  })

  describe('fetchHistory', () => {
    it('obtiene historial con limit por defecto', async () => {
      global.fetch.mockResolvedValue({ ok: true, json: async () => ({ data: [] }) })
      await fetchHistory()
      expect(global.fetch).toHaveBeenCalledWith(
        expect.stringMatching(/\/chat\/history\?limit=/),
        expect.any(Object)
      )
    })

    it('respeta limit parameter', async () => {
      global.fetch.mockResolvedValue({ ok: true, json: async () => ({ data: [] }) })
      await fetchHistory(50)
      expect(global.fetch).toHaveBeenCalledWith(
        expect.stringMatching(/limit=50/),
        expect.any(Object)
      )
    })
  })
})
