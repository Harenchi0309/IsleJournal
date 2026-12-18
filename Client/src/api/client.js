export class ApiError extends Error {
  constructor(message, { status = null, cause } = {}) {
    super(message, { cause })
    this.name = 'ApiError'
    this.status = status
  }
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
