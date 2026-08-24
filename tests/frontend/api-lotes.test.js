import { describe, it, expect, beforeEach, vi } from 'vitest'
import { fetchLotes, fetchVencimientos, crearLote, actualizarLote } from '../../frontend/js/api/lotes.js'

describe('api/lotes', () => {
  beforeEach(() => {
    vi.clearAllMocks()
    global.fetch = vi.fn()
  })

  describe('fetchLotes', () => {
    it('obtiene lotes de una sede', async () => {
      global.fetch.mockResolvedValue({ ok: true, json: async () => ({ data: [{ id: 1, numero: 'LOT001', cantidad: 100 }] }) })
      const result = await fetchLotes(1)
      expect(global.fetch).toHaveBeenCalledWith(expect.stringMatching(/\/lotes/), expect.any(Object))
      expect(result.data.length).toBe(1)
    })

    it('filtra por parámetros opcionales', async () => {
      global.fetch.mockResolvedValue({ ok: true, json: async () => ({ data: [] }) })
      await fetchLotes(1, { producto_id: 5, estado: 'activo' })
      const url = global.fetch.mock.calls[0][0]
      expect(url).toContain('producto_id=5')
      expect(url).toContain('estado=activo')
    })
  })

  describe('fetchVencimientos', () => {
    it('obtiene lotes próximos a vencer (default 30 días)', async () => {
      global.fetch.mockResolvedValue({ ok: true, json: async () => ({ data: [] }) })
      await fetchVencimientos()
      expect(global.fetch).toHaveBeenCalledWith(expect.stringMatching(/\/lotes\/vencimientos.*dias=30/), expect.any(Object))
    })

    it('respeta parámetro de días personalizado', async () => {
      global.fetch.mockResolvedValue({ ok: true, json: async () => ({ data: [] }) })
      await fetchVencimientos(7)
      expect(global.fetch.mock.calls[0][0]).toContain('dias=7')
    })
  })

  describe('crearLote', () => {
    it('POST nuevo lote', async () => {
      global.fetch.mockResolvedValue({ ok: true, json: async () => ({ success: true, data: { id: 1 } }) })
      const result = await crearLote({ numero: 'LOT-NEW-001', producto_id: 5, cantidad: 100 })
      expect(global.fetch).toHaveBeenCalledWith(expect.stringMatching(/\/lotes/), expect.objectContaining({ method: 'POST' }))
      expect(result.success).toBe(true)
    })
  })

  describe('actualizarLote', () => {
    it('PATCH lote existente', async () => {
      global.fetch.mockResolvedValue({ ok: true, json: async () => ({ success: true }) })
      await actualizarLote(1, { estado: 'vencido' })
      expect(global.fetch).toHaveBeenCalledWith(expect.stringMatching(/\/lotes\/1/), expect.objectContaining({ method: 'PATCH' }))
    })
  })
})
