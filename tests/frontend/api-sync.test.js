import { describe, it, expect, beforeEach, vi } from 'vitest'
import { fetchAgentStatus } from '../../frontend/js/api/sync.js'

describe('api/sync', () => {
  beforeEach(() => {
    vi.clearAllMocks()
    global.fetch = vi.fn()
  })

  describe('fetchAgentStatus', () => {
    it('obtiene estado del agente sync', async () => {
      global.fetch.mockResolvedValue({
        ok: true,
        json: async () => ({ status: 'running', last_sync: '2026-05-04T10:30:00Z', items_processed: 150 })
      })
      const result = await fetchAgentStatus()
      expect(global.fetch).toHaveBeenCalledWith(expect.stringMatching(/\/sync\/status/), expect.any(Object))
      expect(result.status).toBe('running')
    })

    it('lanza error si respuesta no-ok', async () => {
      global.fetch.mockResolvedValue({ ok: false, status: 500, json: async () => ({ error: 'Server error' }) })
      await expect(fetchAgentStatus()).rejects.toThrow()
    })

    it('maneja timeout', async () => {
      global.fetch.mockRejectedValue(new Error('Timeout'))
      await expect(fetchAgentStatus()).rejects.toThrow('Timeout')
    })

    it('retorna estructura esperada', async () => {
      global.fetch.mockResolvedValue({ ok: true, json: async () => ({ status: 'idle', last_sync: null, items_processed: 0 }) })
      const result = await fetchAgentStatus()
      expect(result).toHaveProperty('status')
      expect(['running', 'idle', 'error']).toContain(result.status)
    })
  })
})
