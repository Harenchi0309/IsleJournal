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

  async function checkInvalidAbv(saved, value) {
    const endpoint = saved ? 'bottles/by-ids' : 'bottles/search'
    await page.route('**/api/' + endpoint, async route => {
      const data = await (await route.fetch()).json()
      const card = saved ? data[0] : data.items[0]
      if (value === undefined) delete card.abv
      else card.abv = value
      await route.fulfill({ json: data })
    }, { times: 1 })
    await page.goto(saved ? '/bottles?view=saved' : '/bottles')
    const retry = button('重新載入酒款')
    await retry.or(cards.first()).first().waitFor()
    assert.equal(await cards.count(), 0, endpoint + ' accepted abv=' + String(value))
    await page.getByText('酒款載入失敗，請稍後再試。').waitFor()
    await button('威士忌').waitFor()
    const beforeRetry = requests.length
    await retry.click()
    await verify(saved ? [5] : [5, 6, 7, 8, 9, 10])
    assert.match(await cards.first().locator('small').textContent(), /46%$/)
    assert.deepEqual(calls(beforeRetry), [endpoint])
  }
  for (const value of [undefined, '46', null, -1, 101]) await checkInvalidAbv(false, value)
  console.log('PASS: missing, nonnumeric and out-of-range abv rejected, search retry restores 46%')

  await page.goto('/bottles/1')
  await page.locator('.star').click()
  await button('已收藏').waitFor()
  const batches = []
  function recordBatch(request) {
    if (request.url() === origin + '/api/bottles/by-ids') {
      batches.push({ method: request.method(), ...request.postDataJSON() })
    }
  }
  page.on('request', recordBatch)
  const store = ids => page.evaluate(values =>
    localStorage.setItem('isle.favorites', JSON.stringify(values)), ids)
  const stored = () => page.evaluate(() => JSON.parse(localStorage.getItem('isle.favorites')))
  const mixed = [1, 5, 9999, 5, 0, -1, 1.5, '5', null, 2147483648]
  await store(mixed)
  start = requests.length
  await page.goto('/bottles?view=saved')
  await verify([5, 1])
  await sort.selectOption('asc')
  await verify([1, 5])
  await input.fill('初填橡木桶')
  await verify([1])
  assert.deepEqual(calls(start).sort(), ['bottles/by-ids', 'bottles/by-ids', 'bottles/kinds'])
  assert.deepEqual(batches, [
    { method: 'POST', ids: [1, 5, 9999], q: '' },
    { method: 'POST', ids: [1, 5, 9999], q: '初填橡木桶' }
  ])
  assert.deepEqual(await stored(), mixed)
  await page.evaluate(() => localStorage.removeItem('isle.favorites'))
  start = requests.length
  await page.reload()
  await page.getByText('目前沒有符合條件的酒款。').waitFor()
  assert.deepEqual(calls(start), ['bottles/kinds'])
  console.log('PASS: saved IDs cleaned in memory, process search, no full catalog or empty POST')

  // Spread the ten public bottles across three batches, with a tie across batch boundaries.
  const ids = Array.from({ length: 300 }, (_, i) => 1000 + i)
  ids.splice(0, 3, 1, 2, 3)
  ids.splice(100, 3, 4, 5, 6)
  ids.splice(200, 4, 7, 8, 9, 10)
  const raw = [...ids, 1, 5, 10]
  await store(raw)
  batches.length = 0
  start = requests.length
  await page.goto('/bottles?view=saved')
  await verify([5, 6, 7, 8, 9, 10])
  await button('2').click()
  await verify([1, 2, 3, 4])
  await sort.selectOption('desc')
  await verify([10, 3, 5, 1, 9, 2])
  await button('2').click()
  await verify([4, 7, 6, 8])
  assert.deepEqual(batches.map(b => b.ids.length), [100, 100, 100])
  assert.deepEqual(batches.flatMap(b => b.ids), ids)
  assert.deepEqual(calls(start).sort(), ['bottles/by-ids', 'bottles/by-ids', 'bottles/by-ids', 'bottles/kinds'])
  assert.deepEqual(await stored(), raw)
  console.log('PASS: 303 stored / 300 unique / 3 POSTs, global sort and paging without re-fetch')

  // A failed second batch must not publish or cache a partial result.
  await store([...ids.slice(0, 100), 10])
  let attempt = 0
  await page.route('**/api/bottles/by-ids', route =>
    ++attempt === 2 ? route.fulfill({ status: 500 }) : route.continue(), { times: 2 })
  batches.length = 0
  await page.goto('/bottles?view=saved')
  await button('重新載入酒款').waitFor()
  assert.equal(await cards.count(), 0)
  assert.equal(await page.getByText('目前沒有符合條件的酒款。').count(), 0)
  await button('重新載入酒款').click()
  await verify([10, 1, 2, 3])
  assert.deepEqual(batches.map(b => b.ids.length), [100, 1, 100, 1])
  assert.deepEqual(await stored(), [...ids.slice(0, 100), 10])
  await button('全部').click()
  await verify([5, 6, 7, 8, 9, 10])
  await button('收藏').click()
  await verify([10, 1, 2, 3])
  assert.equal(batches.length, 6)
  console.log('PASS: failed second batch, retry from scratch, reload after leaving saved view')

  // A 200 response containing an incomplete card must not poison the retry cache.
  await store([5])
  await page.route('**/api/bottles/by-ids', route => route.fulfill({ json: [{ id: 5 }] }), { times: 1 })
  batches.length = 0
  await page.goto('/bottles?view=saved')
  await button('重新載入酒款').click()
  await verify([5])
  assert.equal(batches.length, 2)
  await checkInvalidAbv(true, undefined)
  await checkInvalidAbv(true, '46')
  assert.deepEqual(await stored(), [5])
  page.off('request', recordBatch)
  await page.evaluate(() => localStorage.removeItem('isle.favorites'))
  console.log('PASS: malformed favorite card discarded before caching, retry succeeds')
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

async function checkBottleDetail(page, requests, origin) {
  const endpoint = '/api/bottles/5/detail'
  const detail = await (await page.request.get(endpoint)).json()
  const { bottle, maker, recommendations } = detail
  const start = requests.length
  await page.goto('/bottles/5')
  await page.locator('.product h1').waitFor()
  assert.equal(await page.title(), '嶼釀｜' + bottle.name)
  assert.equal(await page.locator('.product h1').textContent(), bottle.name)
  assert.equal(await page.locator('.product .go').getAttribute('href'), '/makers/' + maker.id)
  assert.equal(await page.locator('.product .go strong').textContent(), maker.name)
  const main = await page.locator('main').textContent()
  for (const value of [bottle.english, bottle.notes, bottle.process, bottle.nose, bottle.palate,
    bottle.finish, bottle.pairing, maker.region, bottle.volume + ' mL', bottle.abv + '% vol.']) {
    assert(main.includes(value), value)
  }
  assert.deepEqual(await page.locator('.cards .card').evaluateAll(nodes => nodes.map(n => n.pathname)),
    ['/bottles/10', '/bottles/1', '/bottles/3'])
  const labels = await page.locator('.cards .card p').allTextContents()
  assert.deepEqual(labels, recommendations.map(b => b.makerName + '　↗'))
  await page.getByRole('button', { name: '放大圖片' }).click()
  await page.locator('dialog[open] img').waitFor()
  const dialog = page.getByRole('dialog', { name: bottle.name })
  await dialog.getByRole('button', { name: '關閉', exact: true }).click()
  await dialog.waitFor({ state: 'hidden' })
  assert.deepEqual(requests.slice(start).filter(url => url.startsWith(origin + '/api/')), [origin + endpoint])
  await page.locator('.cards .card').first().click()
  await page.getByRole('heading', { name: recommendations[0].name, exact: true }).waitFor()

  await page.route('**' + endpoint, route => route.fulfill({
    json: { ...detail, recommendations: [] }
  }), { times: 1 })
  await page.goto('/bottles/5')
  await page.locator('.product h1').waitFor()
  assert.equal(await page.getByText('延伸探索').count(), 0)
  const missing = await page.goto('/bottles/9999')
  assert.equal(missing.status(), 404)
  await page.getByText('此內容尚未公開或已下架。').waitFor()
  assert.equal(await page.locator('.product, .cards, .tools').count(), 0)
  await page.route('**' + endpoint, route => route.fulfill({ json: { bottle } }), { times: 1 })
  await page.goto('/bottles/5')
  await page.getByText('資料載入失敗，請稍後再試。').waitFor()
  console.log('PASS: one bottle detail request, tasting notes, maker, zoom, recommendations, empty, 404 and malformed data')
}

async function checkSpecialKinds(page) {
  const button = name => page.getByRole('button', { name, exact: true })
  const { items: bottles } = await (await page.request.get('/api/bottles/search?pageSize=100')).json()
  const names = new Map([[5, 'Gin & Tonic + #'], [1, '收藏'], [2, '全部']])
  for (const bottle of bottles) if (names.has(bottle.id)) bottle.kind = names.get(bottle.id)
  await page.route('**/api/bottles/5/detail', async route => {
    const detail = await (await route.fetch()).json()
    detail.bottle.kind = names.get(5)
    await route.fulfill({ json: detail })
  }, { times: 1 })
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

module.exports = { checkCatalog, checkBottleDetail, checkSpecialKinds }
