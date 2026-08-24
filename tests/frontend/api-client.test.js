import { describe, it, expect, beforeEach, vi } from 'vitest'
import { buildQS, apiGet, apiPost, apiPatch, apiDelete } from '../../frontend/js/api/client.js'

describe('api/client', () => {
  beforeEach(() => {
    vi.clearAllMocks()
    global.fetch = vi.fn()
  })

  describe('buildQS', () => {
    it('construye query string válido', () => {
      expect(buildQS({ search: 'laptop', limit: 10 })).toBe('?search=laptop&limit=10')
    })

    it('filtra valores null y vacíos', () => {
      const qs = buildQS({ a: 'value', b: null, c: '', d: 0 })
      expect(qs).not.toContain('b=')
      expect(qs).not.toContain('c=')
      expect(qs).toContain('d=0')
    })

    it('retorna string vacío si no hay params válidos', () => {
      expect(buildQS({ a: null, b: '' })).toBe('')
    })
  })

  describe('apiGet', () => {
    it('llama fetch con URL correcta', async () => {
      global.fetch.mockResolvedValue({ ok: true, json: async () => ({ data: 'value' }) })
      await apiGet('/test')
      expect(global.fetch).toHaveBeenCalledWith(
        expect.stringContaining('/test'),
        expect.any(Object)
      )
    })

    it('retorna respuesta ok del servidor', async () => {
      global.fetch.mockResolvedValue({ ok: true, json: async () => ({ success: true, data: 'test' }) })
      const result = await apiGet('/test')
      expect(result.ok).toBe(true)
    })
  })

  describe('apiPost', () => {
    it('llama fetch con método POST y body serializado', async () => {
      global.fetch.mockResolvedValue({ ok: true, json: async () => ({ success: true }) })
      const body = { name: 'John' }
      await apiPost('/test', body)
      expect(global.fetch).toHaveBeenCalledWith(
        expect.stringContaining('/test'),
        expect.objectContaining({ method: 'POST', body: JSON.stringify(body) })
      )
    })
  })

  describe('apiPatch', () => {
    it('llama fetch con método PATCH', async () => {
      global.fetch.mockResolvedValue({ ok: true, json: async () => ({}) })
      await apiPatch('/test', { status: 'updated' })
      expect(global.fetch).toHaveBeenCalledWith(
        expect.stringContaining('/test'),
        expect.objectContaining({ method: 'PATCH' })
      )
    })
  })

  describe('apiDelete', () => {
    it('llama fetch con método DELETE', async () => {
      global.fetch.mockResolvedValue({ ok: true, json: async () => ({}) })
      await apiDelete('/test/123')
      expect(global.fetch).toHaveBeenCalledWith(
        expect.stringContaining('/test/123'),
        expect.objectContaining({ method: 'DELETE' })
      )
    })
  })

  describe('error handling', () => {
    it('retorna respuesta con ok=false si el servidor falla', async () => {
      global.fetch.mockResolvedValue({ ok: false, status: 401, json: async () => ({ error: 'Unauthorized' }) })
      const res = await apiGet('/test')
      expect(res.ok).toBe(false)
      expect(res.status).toBe(401)
    })

    it('maneja errores de red', async () => {
      global.fetch.mockRejectedValue(new Error('Network error'))
      await expect(apiGet('/test')).rejects.toThrow('Network error')
    })
  })
})
