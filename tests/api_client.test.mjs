import assert from 'node:assert/strict'
import test from 'node:test'
import { ApiError, getJson, postJson, traceHint } from '../Client/src/api/client.js'

test('503 exposes only the trace hint for GET and POST', async t => {
  t.mock.method(globalThis, 'fetch', async () => Response.json(
    { traceId: 'ABC:0123', detail: 'internal diagnostic' },
    { status: 503, headers: { 'Content-Type': 'application/problem+json; charset=utf-8' } }
  ))
  for (const request of [() => getJson('topics'), () => postJson('bottles/by-ids', { ids: [1] })]) {
    await assert.rejects(request, error => {
      assert.ok(error instanceof ApiError)
      assert.equal(error.status, 503)
      assert.equal(error.message + traceHint(error), '服務暫時無法使用，請稍後再試。 查詢編號 ABC:0123')
      return true
    })
  }
})

test('unusable or unrelated error bodies do not leak text or stale request IDs', async t => {
  const responses = [
    new Response(null, { status: 503 }),
    new Response('<html>private</html>', { status: 503 }),
    new Response('{', { status: 503, headers: { 'Content-Type': 'application/problem+json' } }),
    ...[null, {}, 42, 'a'.repeat(65), 'private content', '<b>'].map(traceId =>
      Response.json({ traceId }, { status: 503 })),
    Response.json({ traceId: 'discard' }, { status: 500 })
  ]
  const fetch = t.mock.method(globalThis, 'fetch')
  for (const response of responses) {
    fetch.mock.mockImplementation(async () => response)
    await assert.rejects(getJson('topics'), error => {
      assert.equal(error.status, response.status)
      assert.equal(traceHint(error), '')
      assert.doesNotMatch(error.message, /private|discard/)
      return true
    })
  }
})
