import { AxiosError, type AxiosAdapter, type AxiosResponse, type InternalAxiosRequestConfig } from 'axios'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import api, { mensajeDeError, refreshClient } from './api'
import { onSessionExpired, tokenStore } from './tokenStore'

type Peticion = { url?: string; authorization?: string; withCredentials?: boolean }

/** Construye una respuesta del adaptador falso (rechaza si status >= 400, como axios). */
function responder(config: InternalAxiosRequestConfig, status: number, data: unknown = {}) {
  const response: AxiosResponse = { status, statusText: '', data, headers: {}, config }
  if (status >= 400) {
    return Promise.reject(new AxiosError(`HTTP ${status}`, 'ERR_BAD_REQUEST', config, null, response))
  }
  return Promise.resolve(response)
}

let peticionesApi: Peticion[]
let peticionesRefresh: Peticion[]
const adaptadorOriginalApi = api.defaults.adapter
const adaptadorOriginalRefresh = refreshClient.defaults.adapter

/**
 * Backend simulado: /api/v1/protegido solo acepta "Bearer nuevo-token";
 * /auth/refresh responde según `refreshOk`.
 */
function simularBackend({ refreshOk }: { refreshOk: boolean }) {
  const adaptadorApi: AxiosAdapter = (config) => {
    const authorization = config.headers.Authorization as string | undefined
    peticionesApi.push({ url: config.url, authorization })
    if (config.url?.endsWith('/auth/login')) return responder(config, 401)
    return authorization === 'Bearer nuevo-token'
      ? responder(config, 200, { ok: true })
      : responder(config, 401, { detail: 'Token inválido o expirado' })
  }
  const adaptadorRefresh: AxiosAdapter = async (config) => {
    peticionesRefresh.push({ url: config.url, withCredentials: config.withCredentials })
    await new Promise((r) => setTimeout(r, 10)) // latencia para probar concurrencia
    return refreshOk
      ? responder(config, 200, { access_token: 'nuevo-token', token_type: 'bearer', expires_in: 1800 })
      : responder(config, 401, { detail: 'Sesión expirada' })
  }
  api.defaults.adapter = adaptadorApi
  refreshClient.defaults.adapter = adaptadorRefresh
}

describe('Interceptor de auto-refresh', () => {
  beforeEach(() => {
    peticionesApi = []
    peticionesRefresh = []
    tokenStore.set('token-expirado')
  })

  afterEach(() => {
    api.defaults.adapter = adaptadorOriginalApi
    refreshClient.defaults.adapter = adaptadorOriginalRefresh
    onSessionExpired(null)
    tokenStore.clear()
  })

  it('ante un 401 renueva con la cookie y reintenta la petición original', async () => {
    simularBackend({ refreshOk: true })

    const resp = await api.get('/api/v1/protegido')

    expect(resp.data).toEqual({ ok: true })
    expect(peticionesRefresh).toEqual([{ url: '/api/v1/auth/refresh', withCredentials: true }])
    expect(peticionesApi.map((p) => p.authorization)).toEqual([
      'Bearer token-expirado',
      'Bearer nuevo-token',
    ])
    expect(tokenStore.get()).toBe('nuevo-token')
  })

  it('varias peticiones con 401 simultáneo comparten un único refresh', async () => {
    simularBackend({ refreshOk: true })

    const respuestas = await Promise.all([
      api.get('/api/v1/protegido'),
      api.get('/api/v1/protegido'),
      api.get('/api/v1/protegido'),
    ])

    expect(respuestas.every((r) => r.status === 200)).toBe(true)
    expect(peticionesRefresh).toHaveLength(1)
  })

  it('si el refresh falla, limpia el token y notifica sesión expirada', async () => {
    simularBackend({ refreshOk: false })
    const sesionExpirada = vi.fn()
    onSessionExpired(sesionExpirada)

    await expect(api.get('/api/v1/protegido')).rejects.toMatchObject({
      response: { status: 401 },
    })
    expect(sesionExpirada).toHaveBeenCalledOnce()
    expect(tokenStore.get()).toBeNull()
  })

  it('un 401 del login no dispara refresh', async () => {
    simularBackend({ refreshOk: true })
    await expect(api.post('/api/v1/auth/login', {})).rejects.toBeInstanceOf(AxiosError)
    expect(peticionesRefresh).toHaveLength(0)
  })

  it('no reintenta más de una vez la misma petición', async () => {
    simularBackend({ refreshOk: true })
    // El backend rechaza incluso el token renovado
    api.defaults.adapter = (config) => {
      peticionesApi.push({ url: config.url })
      return responder(config, 401)
    }
    await expect(api.get('/api/v1/protegido')).rejects.toBeInstanceOf(AxiosError)
    expect(peticionesApi).toHaveLength(2) // original + un único reintento
    expect(peticionesRefresh).toHaveLength(1)
  })
})

describe('Errores de descargas (responseType blob)', () => {
  afterEach(() => {
    api.defaults.adapter = adaptadorOriginalApi
  })

  it('convierte el cuerpo JSON del error para que mensajeDeError muestre el detalle', async () => {
    const cuerpo = new Blob([JSON.stringify({ detail: 'El archivo del comprobante ya no está disponible en el servidor' })], {
      type: 'application/json',
    })
    api.defaults.adapter = (config) => responder(config, 404, cuerpo)
    const error = await api.get('/api/v1/archivo', { responseType: 'blob' }).catch((e: unknown) => e)
    expect(mensajeDeError(error, 'genérico')).toBe('El archivo del comprobante ya no está disponible en el servidor')
  })
})
