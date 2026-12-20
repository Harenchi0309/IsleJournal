export class ApiError extends Error {
  constructor(message, { status = null, traceId = null, cause } = {}) {
    super(message, { cause })
    this.name = 'ApiError'
    this.status = status
    this.traceId = traceId
  }
}

// Only expose the server request ID. The response may also be a proxy's HTML page.
async function readTraceId(response) {
  if (response.status !== 503) return null
  const type = response.headers.get('content-type')?.split(';')[0].trim().toLowerCase()
  if (type !== 'application/problem+json' && type !== 'application/json') return null
  try {
    const id = (await response.json())?.traceId
    return typeof id === 'string' && /^[a-z0-9:_-]{1,64}$/i.test(id) ? id : null
  } catch {
    return null
  }
}

export function traceHint(error) {
  return error instanceof ApiError && error.traceId ? ' 查詢編號 ' + error.traceId : ''
}

export function getJson(path, { signal } = {}) {
  return requestJson(path, { signal })
}

export function postJson(path, data, { signal } = {}) {
  return requestJson(path, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(data),
    signal
  })
}

async function requestJson(path, options) {
  let response
  try {
    response = await fetch('/api/' + path, options)
  } catch (cause) {
    throw new ApiError('無法連線，請檢查網路後再試。', { cause })
  }

  // fetch 收到 404 或 500 時仍會回傳 Response。
  if (!response.ok) {
    if (response.status === 503) {
      const traceId = await readTraceId(response)
      throw new ApiError('服務暫時無法使用，請稍後再試。', { status: 503, traceId })
    }
    const message = response.status === 404
      ? '此內容尚未公開或已下架。'
      : '資料載入失敗，請稍後再試。'
    throw new ApiError(message, { status: response.status })
  }

  try {
    return await response.json()
  } catch (cause) {
    const message = cause instanceof SyntaxError
      ? '伺服器回傳的資料格式有誤，請稍後再試。'
      : '資料讀取中斷，請稍後再試。'
    throw new ApiError(message, { status: response.status, cause })
  }
}
