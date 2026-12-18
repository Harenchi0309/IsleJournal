// Run from entry_flow.cjs after age confirmation, against the temporary seed data.
const assert = require('node:assert/strict')

async function checkCatalog(page, requests, origin) {
  const button = name => page.getByRole('button', { name, exact: true })
  const input = page.getByRole('searchbox', { name: '搜尋酒款' })
  const sort = page.getByLabel('排序', { exact: true })
  const params = () => new URL(page.url()).searchParams
  const calls = start => requests.slice(start)
    .filter(url => url.startsWith(origin + '/api/')).map(url => url.slice(origin.length + 5))
  const cards = page.locator('main .cards .card')
  async function verify(ids) {
    await page.waitForFunction(expected => {
      const links = document.querySelectorAll('main .cards .card')
      return links.length === expected.length &&
        expected.every((id, i) => links[i].pathname === '/bottles/' + id)
    }, ids)
  }

  await page.setViewportSize({ width: 320, height: 640 })
  await page.goto('/bottles?from=demo#list')
  await verify([5, 6, 7, 8, 9, 10])
  await button('威士忌').waitFor()
  assert.match(await cards.first().locator('p').textContent(), /霧嶺蒸餾所/)
  assert(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth))
  let start = requests.length
  await button('2').click()
  await verify([1, 2, 3, 4])
  assert.equal(params().get('page'), '2')
  await sort.selectOption('desc')
  await verify([10, 3, 5, 1, 9, 2])
  assert.equal(params().get('page'), null)
  await button('威士忌').click()
  await verify([10, 3, 5, 1])
  assert.deepEqual(calls(start), ['bottles/search?page=2', 'bottles/search?sort=desc',
    'bottles/search?kind=' + encodeURIComponent('威士忌') + '&sort=desc'])
  await page.setViewportSize({ width: 1366, height: 720 })

  start = requests.length
  await input.fill('初')
  await input.fill('初填')
  await input.fill('初填橡木桶')
  await verify([1])
  const expected = new URLSearchParams({ kind: '威士忌', q: '初填橡木桶', sort: 'desc' })
  assert.deepEqual(calls(start), ['bottles/search?' + expected])
  assert.equal(params().get('from'), 'demo')
  assert.equal(new URL(page.url()).hash, '#list')
  await page.reload()
  await verify([1])
  assert.equal(await input.inputValue(), '初填橡木桶')
  assert.equal(await sort.inputValue(), 'desc')
  await button('清除篩選').click()
  await verify([5, 6, 7, 8, 9, 10])
  assert.equal(page.url(), origin + '/bottles?from=demo#list')
  await page.goto('/bottles?page=999')
  await verify([1, 2, 3, 4])
  assert.equal(params().get('page'), '2')
  console.log('PASS: mobile catalog, server paging, sort, filter, 3 inputs / 1 search, reload and page bounds')

  await checkRace(page, input)
  let releaseKinds
  const holdKinds = new Promise(resolve => { releaseKinds = resolve })
  await page.route('**/api/bottles/kinds', async route => {
    await holdKinds
    await route.continue()
  }, { times: 1 })
  await page.goto('/bottles?kind=' + encodeURIComponent('清酒'))
  await verify([7])
  await button('全部').click()
  await verify([5, 6, 7, 8, 9, 10])
  releaseKinds()
  await button('清酒').waitFor()
  assert.equal(await button('全部').getAttribute('aria-pressed'), 'true')
  assert.equal(params().has('kind'), false)

  await page.route('**/api/bottles/kinds', route => route.fulfill({ status: 500 }), { times: 1 })
  await page.goto('/bottles?kind=' + encodeURIComponent('威士忌'))
  await verify([5, 10, 1, 3])
  assert.equal(params().get('kind'), '威士忌')
  await button('重新載入分類').waitFor()
  start = requests.length
  await button('重新載入分類').click()
  await button('威士忌').waitFor()
  assert.equal(await button('威士忌').getAttribute('aria-pressed'), 'true')
  assert.deepEqual(calls(start), ['bottles/kinds'])

  await page.route('**/api/bottles/search*', route => route.fulfill({ status: 500 }), { times: 1 })
  await button('琴酒').click()
  await button('重新載入酒款').waitFor()
  assert.equal(await page.getByText('目前沒有符合條件的酒款。').count(), 0)
  start = requests.length
  await button('重新載入酒款').click()
  await verify([9, 2, 4])
  assert.deepEqual(calls(start), ['bottles/search?kind=' + encodeURIComponent('琴酒')])
  await input.fill('no result &+#')
  await page.getByText('目前沒有符合條件的酒款。').waitFor()
  assert.equal(params().get('q'), 'no result &+#')
  assert.equal(await button('重新載入酒款').count(), 0)

  await page.goto('/bottles?kind=missing&from=demo#list')
  await verify([5, 6, 7, 8, 9, 10])
  assert.equal(page.url(), origin + '/bottles?from=demo#list')
  await page.route('**/api/bottles/kinds', route => route.fulfill({ json: [] }), { times: 1 })
  await page.goto('/bottles')
  await page.getByText('目前尚無酒款分類。').waitFor()
  assert.equal(await button('重新載入分類').count(), 0)
  console.log('PASS: independent kind and search retries, invalid kind recovery, empty states')

  await page.goto('/bottles/1')
  await page.locator('.star').click()
  await button('已收藏').waitFor()
  await page.evaluate(() => localStorage.setItem('isle.favorites', '[1,5,9999]'))
  start = requests.length
  await page.goto('/bottles?view=saved')
  await verify([5, 1])
  await sort.selectOption('asc')
  await verify([1, 5])
  await input.fill('初填橡木桶')
  await verify([1])
  assert.deepEqual(calls(start).sort(), ['bottles', 'bottles/kinds', 'makers'])
  assert.equal(await page.evaluate(() => localStorage.getItem('isle.favorites')), '[1,5,9999]')
  await page.evaluate(() => localStorage.removeItem('isle.favorites'))
  start = requests.length
  await page.reload()
  await page.getByText('目前沒有符合條件的酒款。').waitFor()
  assert.deepEqual(calls(start), ['bottles/kinds'])
  console.log('PASS: saved bottles across pages, hidden IDs, lazy legacy fetch and empty favorites')
}

async function checkRace(page, input) {
  await page.goto('/bottles')
  await page.locator('.cards .card').first().waitFor()
  // Deliberately finish parsing an old response even after abort, as a non-cooperative transport might.
  await page.evaluate(() => {
    const original = window.fetch
    window.fetch = async (url, options) => {
      const q = new URL(url, location.href).searchParams.get('q')
      if (q !== 'old') return original(url, options)
      return {
        ok: true,
        json: () => new Promise((resolve, reject) => {
          window.pendingSearch = {
            signal: options.signal,
            finish: fail => fail ? reject(new Error('late error')) :
              resolve({ items: [], page: 1, pageSize: 6, totalCount: 0, totalPages: 0 })
          }
        })
      }
    }
  })
  for (const fail of [false, true]) {
    await input.fill('old')
    await page.waitForFunction(() => !!window.pendingSearch)
    await input.fill('紫羅蘭')
    await page.locator('.cards a[href="/bottles/6"]').waitFor()
    assert(await page.evaluate(() => window.pendingSearch.signal.aborted))
    await page.evaluate(async fail => {
      window.pendingSearch.finish(fail)
      delete window.pendingSearch
      await new Promise(resolve => requestAnimationFrame(resolve))
    }, fail)
    assert.equal(await page.locator('.cards .card').count(), 1)
    assert.equal(await page.getByText('重新載入酒款').count(), 0)
    assert.equal(new URL(page.url()).searchParams.get('q'), '紫羅蘭')
  }
  // Unmounting the catalog must stop in-flight work before the age screen returns.
  await input.fill('old')
  await page.waitForFunction(() => !!window.pendingSearch)
  await page.getByRole('button', { name: '重新確認年齡' }).click()
  await page.getByRole('button', { name: '已滿 18 歲' }).waitFor()
  assert(await page.evaluate(() => window.pendingSearch.signal.aborted))
  await page.evaluate(() => window.pendingSearch.finish(false))
  await page.getByRole('button', { name: '已滿 18 歲' }).click()
  await page.locator('#inner').waitFor()
  console.log('PASS: stale success, stale failure and cleanup on age reset')
}

async function checkSpecialKinds(page) {
  const button = name => page.getByRole('button', { name, exact: true })
  const bottles = (await (await page.request.get('/api/bottles')).json())
  const names = new Map([[5, 'Gin & Tonic + #'], [1, '收藏'], [2, '全部']])
  for (const bottle of bottles) if (names.has(bottle.id)) bottle.kind = names.get(bottle.id)
  await page.route('**/api/bottles', route => route.fulfill({ json: bottles }), { times: 1 })
  await page.route('**/api/bottles/kinds', route => route.fulfill({ json: [...names.values()] }), { times: 1 })
  await page.route('**/api/bottles/search*', route => {
    const kind = new URL(route.request().url()).searchParams.get('kind')
    const items = bottles.filter(b => b.kind === kind)
    return route.fulfill({ json: { items, page: 1, pageSize: 6, totalCount: items.length, totalPages: items.length } })
  }, { times: 3 })
  await page.goto('/bottles/5')
  await page.locator('.crumb a').last().click()
  await page.locator('.cards a[href="/bottles/5"]').waitFor()
  assert.equal(new URL(page.url()).searchParams.get('kind'), 'Gin & Tonic + #')
  await button('收藏').click()
  await page.getByText('目前沒有符合條件的酒款。').waitFor()
  await button('類別・收藏').click()
  await page.locator('.cards a[href="/bottles/1"]').waitFor()
  await button('類別・全部').click()
  await page.locator('.cards a[href="/bottles/2"]').waitFor()
}

module.exports = { checkCatalog, checkSpecialKinds }
