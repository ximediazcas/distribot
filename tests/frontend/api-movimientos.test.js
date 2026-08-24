import { describe, it, expect, beforeEach, vi } from 'vitest'
import {
  fetchEntradas, fetchSalidas, crearEntrada, crearSalida,
  fetchProductos, fetchProveedores, fetchSedes, crearTransferencia
} from '../../frontend/js/api/movimientos.js'

describe('api/movimientos', () => {
  beforeEach(() => {
    vi.clearAllMocks()
    global.fetch = vi.fn()
  })

  describe('fetchEntradas', () => {
    it('obtiene entradas con parámetros de sede', async () => {
      global.fetch.mockResolvedValue({ ok: true, json: async () => ({ data: [{ id: 1, cantidad: 10 }] }) })
      await fetchEntradas(1)
      expect(global.fetch).toHaveBeenCalledWith(
        expect.stringMatching(/\/movimientos\/entradas.*sede_id=1/),
        expect.any(Object)
      )
    })

    it('filtra por rango de fechas si se proporciona', async () => {
      global.fetch.mockResolvedValue({ ok: true, json: async () => ({ data: [] }) })
      await fetchEntradas(1, { desde: '2026-01-01', hasta: '2026-05-01' })
      const call = global.fetch.mock.calls[0][0]
      expect(call).toContain('desde=2026-01-01')
      expect(call).toContain('hasta=2026-05-01')
    })
  })

  describe('crearEntrada', () => {
    it('POST nueva entrada', async () => {
      global.fetch.mockResolvedValue({ ok: true, json: async () => ({ success: true, data: { id: 1 } }) })
      const result = await crearEntrada({ producto_id: 5, cantidad: 20, sede_id: 1 })
      expect(global.fetch).toHaveBeenCalledWith(
        expect.stringMatching(/\/movimientos\/entradas/),
        expect.objectContaining({ method: 'POST' })
      )
      expect(result.success).toBe(true)
    })
  })

  describe('crearSalida', () => {
    it('POST nueva salida', async () => {
      global.fetch.mockResolvedValue({ ok: true, json: async () => ({ success: true, data: { id: 2 } }) })
      await crearSalida({ producto_id: 5, cantidad: 3, sede_id: 1 })
      expect(global.fetch).toHaveBeenCalledWith(
        expect.stringMatching(/\/movimientos\/salidas/),
        expect.objectContaining({ method: 'POST' })
      )
    })
  })

  describe('crearTransferencia', () => {
    it('POST transferencia entre sedes', async () => {
      global.fetch.mockResolvedValue({ ok: true, json: async () => ({ success: true }) })
      await crearTransferencia({ producto_id: 5, cantidad: 10, origen_id: 1, destino_id: 2 })
      expect(global.fetch).toHaveBeenCalledWith(
        expect.stringMatching(/\/movimientos\/transferencias/),
        expect.objectContaining({ method: 'POST' })
      )
    })
  })
})
