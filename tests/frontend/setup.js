import { vi } from 'vitest'

const _store = {}
const localStorageMock = {
  getItem:    (key)       => Object.prototype.hasOwnProperty.call(_store, key) ? _store[key] : null,
  setItem:    (key, val)  => { _store[key] = String(val) },
  removeItem: (key)       => { delete _store[key] },
  clear:      ()          => { Object.keys(_store).forEach(k => delete _store[k]) },
  key:        (n)         => Object.keys(_store)[n] ?? null,
  get length()            { return Object.keys(_store).length },
}

Object.defineProperty(globalThis, 'localStorage', {
  value:        localStorageMock,
  writable:     true,
  configurable: true,
})

Object.defineProperty(globalThis, 'sessionStorage', {
  value:        { ..._store, getItem: () => null, setItem: vi.fn(), removeItem: vi.fn(), clear: vi.fn() },
  writable:     true,
  configurable: true,
})

if (typeof globalThis.fetch === 'undefined') {
  globalThis.fetch = vi.fn()
}
if (typeof globalThis.window !== 'undefined' && typeof globalThis.window.fetch === 'undefined') {
  globalThis.window.fetch = vi.fn()
}
