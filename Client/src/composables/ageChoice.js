const key = 'isle.age18'
const lifetime = 30 * 24 * 60 * 60 * 1000

// Storage may be disabled independently for the tab and the browser.
function read(storage) {
  try { return window[storage].getItem(key) } catch { return null }
}

function write(storage, value) {
  try {
    if (value === null) window[storage].removeItem(key)
    else window[storage].setItem(key, value)
    return true
  } catch { return false }
}

export function hasConfirmation() {
  if (read('sessionStorage') === 'confirmed') return true
  const saved = read('localStorage')
  if (!saved) return false
  const remaining = Number(saved) - Date.now()
  if (remaining > 0 && remaining <= lifetime) return true
  write('localStorage', null)
  return false
}

export function clearConfirmation() {
  write('sessionStorage', null)
  write('localStorage', null)
}

export function confirmAge(remember) {
  clearConfirmation()
  if (remember && write('localStorage', String(Date.now() + lifetime))) return
  write('sessionStorage', 'confirmed')
}
