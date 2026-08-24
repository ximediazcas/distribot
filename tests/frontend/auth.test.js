import { describe, it, expect, beforeEach, afterEach, vi } from 'vitest'
import {
  getToken, getHeaders, logout, decodeJwtPayload, getPlan, guardAuth, applyRoleUI
} from '../../frontend/js/auth.js'
import { PLANES_ORDEN } from '../../frontend/js/data/planes.js'

describe('auth', () => {
  beforeEach(() => {
    localStorage.clear()
    vi.clearAllMocks()
  })

  afterEach(() => {
    localStorage.clear()
  })

  describe('getToken', () => {
    it('retorna null (token en httpOnly cookie)', () => {
      expect(getToken()).toBeNull()
    })
  })

  describe('getHeaders', () => {
    it('incluye Content-Type y x-tenant-id', () => {
      localStorage.setItem('distribot_tenant', 'tenant_123')
      const headers = getHeaders()
      expect(headers['Content-Type']).toBe('application/json')
      expect(headers['x-tenant-id']).toBe('tenant_123')
    })

    it('retorna null tenant-id si no existe', () => {
      localStorage.clear()
      const headers = getHeaders()
      expect(headers['x-tenant-id']).toBeNull()
    })
  })

  describe('decodeJwtPayload', () => {
    it('decodifica payload JWT válido', () => {
      const token = 'header.eyJzdWIiOiJ1c2VyMTIzIiwicm9sIjoiYWRtaW4ifQ.signature'
      const result = decodeJwtPayload(token)
      expect(result.sub).toBe('user123')
      expect(result.rol).toBe('admin')
    })

    it('retorna objeto vacío si decodificación falla', () => {
      const result = decodeJwtPayload('invalid.token')
      expect(typeof result).toBe('object')
    })
  })

  describe('getPlan', () => {
    it('sin token en cache cae al plan de entrada', () => {
      // Es el default seguro: el backend valida igual, así que lo peor que
      // pasa es esconder una feature contratada, nunca abrir una que no lo está.
      expect(getPlan()).toBe('starter')
    })

    it('devuelve siempre un slug del catálogo vigente', () => {
      expect(PLANES_ORDEN).toContain(getPlan())
    })
  })

  describe('guardAuth', () => {
    it('redirige a /login si sin tenant', () => {
      localStorage.clear()
      const oldLocation = window.location
      delete window.location
      window.location = { href: '' }
      guardAuth()
      expect(window.location.href).toBe('/login')
      window.location = oldLocation
    })

    it('no redirige si tenant existe', () => {
      localStorage.setItem('distribot_tenant', 'tenant_123')
      const oldLocation = window.location
      delete window.location
      window.location = { href: 'http://localhost' }
      guardAuth()
      expect(window.location.href).toBe('http://localhost')
      window.location = oldLocation
    })
  })

  describe('applyRoleUI', () => {
    it('muestra elementos .admin-only si rol es admin', () => {
      document.body.innerHTML = '<div class="admin-only" style="display:none">Admin Content</div>'
      const token = 'h.eyJyb2wiOiJhZG1pbiJ9.s'
      applyRoleUI(token)
      expect(document.querySelector('.admin-only').style.display).not.toBe('none')
    })

    it('oculta elementos .admin-only si rol no es admin', () => {
      document.body.innerHTML = '<div class="admin-only" style="display:block">Admin Content</div>'
      const token = 'h.eyJyb2wiOiJ2ZW50YXMifQ.s'
      applyRoleUI(token)
      expect(document.querySelector('.admin-only').style.display).toBe('none')
    })
  })

  describe('logout', () => {
    it('limpia localStorage y redirige a /login', async () => {
      localStorage.setItem('distribot_tenant', 'tenant_123')
      localStorage.setItem('distribot_username', 'admin')
      global.fetch = vi.fn(() =>
        Promise.resolve({ ok: true, json: async () => ({ success: true }) })
      )
      const oldLocation = window.location
      delete window.location
      window.location = { href: 'http://localhost' }
      await logout()
      expect(localStorage.getItem('distribot_tenant')).toBeNull()
      expect(window.location.href).toBe('/login')
      window.location = oldLocation
    })
  })
})
