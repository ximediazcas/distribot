import { describe, it, expect, beforeEach, vi } from 'vitest'
import { fetchResumen, fetchStock, fetchPrecioHistorial, fetchSedes } from '../../frontend/js/api/stock.js'

describe('api/stock', () => {
  beforeEach(() => {
    vi.clearAllMocks()
    global.fetch = vi.fn()
  })

  describe('fetchResumen', () => {
    it('obtiene resumen de stock por sede', async () => {
      global.fetch.mockResolvedValue({ ok: true, json: async () => ({ data: { total_productos: 150, stock_bajo: 5 } }) })
      const result = await fetchResumen(1)
      expect(global.fetch).toHaveBeenCalledWith(expect.stringMatching(/\/stock\/resumen/), expect.any(Object))
      expect(result.data.total_productos).toBe(150)
    })

    it('filtra por sede_id en parámetros', async () => {
      global.fetch.mockResolvedValue({ ok: true, json: async () => ({ data: {} }) })
      await fetchResumen(2)
      expect(global.fetch.mock.calls[0][0]).toContain('sede_id=2')
    })
  })

  describe('fetchStock', () => {
    it('obtiene lista de productos en stock', async () => {
      global.fetch.mockResolvedValue({ ok: true, json: async () => ({ data: [{ id: 1, nombre: 'Laptop', cantidad: 10 }] }) })
      const result = await fetchStock(1)
      expect(Array.isArray(result.data)).toBe(true)
    })

    it('incluye sede_id en los parámetros', async () => {
      global.fetch.mockResolvedValue({ ok: true, json: async () => ({ data: [] }) })
      await fetchStock(1)
      expect(global.fetch.mock.calls[0][0]).toContain('sede_id=1')
    })
  })

  describe('fetchPrecioHistorial', () => {
    it('obtiene historial de precios de producto', async () => {
      global.fetch.mockResolvedValue({ ok: true, json: async () => ({ data: [{ fecha: '2026-01-01', precio: 100 }] }) })
      const result = await fetchPrecioHistorial(5)
      expect(global.fetch).toHaveBeenCalledWith(expect.stringMatching(/\/stock\/5\/precio-historial/), expect.any(Object))
      expect(result.data.length).toBe(1)
    })
  })

  describe('fetchSedes', () => {
    it('obtiene lista de sedes', async () => {
      global.fetch.mockResolvedValue({ ok: true, json: async () => ({ data: [{ id: 1, nombre: 'Lima' }] }) })
      const result = await fetchSedes()
      expect(global.fetch).toHaveBeenCalledWith(expect.stringMatching(/\/sedes/), expect.any(Object))
      expect(result.data.length).toBe(1)
    })
  })

  describe('error handling', () => {
    it('maneja error 404', async () => {
      global.fetch.mockResolvedValue({ ok: false, status: 404, json: async () => ({ error: 'Sede no encontrada' }) })
      const result = await fetchResumen(999)
      expect(result).toMatchObject({ error: 'Sede no encontrada' })
    })
  })
})
