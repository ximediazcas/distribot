import { describe, it, expect } from 'vitest'
import { planAlMenos, PLANES, PLANES_ORDEN } from '../../frontend/js/data/planes.js'

describe('planAlMenos', () => {
  it('cada plan se alcanza a sí mismo', () => {
    PLANES_ORDEN.forEach(slug => {
      expect(planAlMenos(slug, slug)).toBe(true)
    })
  })

  it('un plan alcanza a todos los que están por debajo', () => {
    expect(planAlMenos('professional', 'starter')).toBe(true)
    expect(planAlMenos('professional', 'comercial')).toBe(true)
    expect(planAlMenos('empresarial', 'professional')).toBe(true)
  })

  it('un plan no alcanza a los que están por encima', () => {
    expect(planAlMenos('starter', 'comercial')).toBe(false)
    expect(planAlMenos('comercial', 'professional')).toBe(false)
    expect(planAlMenos('professional', 'empresarial')).toBe(false)
  })

  it('un slug desconocido no abre nada', () => {
    // Los slugs viejos del gating de 3 niveles entran por aquí: si un JWT
    // rancio trae 'pro' o 'basico', se trata como plan sin permisos.
    expect(planAlMenos('pro', 'starter')).toBe(false)
    expect(planAlMenos('basico', 'starter')).toBe(false)
    expect(planAlMenos(undefined, 'starter')).toBe(false)
  })

  it('el gating de reportes coincide con lo que promete la grilla', () => {
    // Starter tiene reportes, pero no filtros: el bug que esto cierra le
    // negaba la página entera.
    expect(planAlMenos('starter', 'comercial')).toBe(false)
    expect(PLANES.starter.limites.sedes).toBe(1)   // un filtro por sede no le aporta nada
  })
})
