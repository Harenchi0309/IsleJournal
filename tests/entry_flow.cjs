// Run against a local demo with the seed data and a temporary browser context.
const { chromium } = require('playwright')
const assert = require('node:assert/strict')
const { checkCatalog, checkBottleDetail, checkSpecialKinds } = require('./catalog_flow.cjs')
const port = Number(process.env.ISLE_PORT || 5186)
const origin = 'http://127.0.0.1:' + port

async function checkPageRequests(page, requests) {
  const cases = [
    ['/', ['home', 'stories', 'topics']],
    ['/stories?topic=2', ['stories', 'topics']],
    ['/stories/3', ['stories/3']],
    ['/makers', ['makers']],
    ['/makers/1', ['makers/1/detail']],
    ['/bottles', ['bottles/kinds', 'bottles/search']],
    ['/bottles/5', ['bottles/5/detail']]
  ]

  for (const [path, expected] of cases) {
    const start = requests.length
    await page.goto(path)
    await page.locator('footer').waitFor()
    if (path === '/bottles') {
      await page.locator('.cards .card').first().waitFor()
      await page.locator('.chips').getByText('琴酒').waitFor()
    }
    const actual = requests.slice(start).filter(url => url.startsWith(origin + '/api/'))
    assert.deepEqual(actual.sort(), expected.map(endpoint => origin + '/api/' + endpoint).sort(), path)
  }
}

async function checkHome(page, requests, view) {
  await page.emulateMedia({ reducedMotion: 'no-preference' })
  const response = path => page.waitForResponse(origin + '/api/' + path).then(r => r.json())
  const [home, stories] = await Promise.all([response('home'), response('stories'), page.goto('/')])
  await page.locator('.hero').waitFor()
  await view('home')
  const start = requests.length
  const title = page.locator('.copy h1')
  assert.equal(await page.locator('.deck .tile').count(), 5)
  assert.equal(await title.textContent(), home.makers[0].name)
  await page.locator('.tile.active + .tile').click()
  assert.equal(await title.textContent(), home.makers[1].name)
  await page.locator('.tile.active').press('ArrowLeft')
  assert.equal(await title.textContent(), home.makers[0].name)
  await page.getByRole('button', { name: '上一間' }).click()
  assert.equal(await title.textContent(), home.makers.at(-1).name)
  assert.equal(await page.locator('.copy .outline').getAttribute('href'), '/makers/' + home.makers.at(-1).id)

  const hex = page.locator('.hex')
  assert.equal(await hex.count(), 7)
  assert.equal(await hex.first().evaluate(el => getComputedStyle(el).opacity), '0')
  await page.locator('.scroll').click()
  await page.locator('.divider.show').waitFor()
  await page.locator('.grid.show').waitFor()
  await page.waitForFunction(() => [...document.querySelectorAll('.divider svg, .hex')].every(el =>
    getComputedStyle(el).opacity === '1' && getComputedStyle(el).transform === 'none'))
  await page.emulateMedia({ reducedMotion: 'reduce' })
  const paths = selector => page.locator(selector).evaluateAll(nodes => nodes.map(a => a.pathname))
  await hex.first().click()
  assert.deepEqual(await paths('.panel .featured'), stories.slice(0, 3).map(s => '/stories/' + s.id))
  const kinds = ['威士忌', null, '琴酒', '清酒', '葡萄酒', '啤酒']
  for (const [index, kind] of kinds.entries()) {
    const button = hex.nth(index + 1)
    await button.click()
    assert.equal(await button.getAttribute('aria-pressed'), 'true')
    const picks = kind ? home.byKind[kind] : home.daily
    assert.deepEqual(await paths('.panel .card'), picks.map(b => '/bottles/' + b.id))
    assert.deepEqual(await page.locator('.panel .card p').allTextContents(), picks.map(b => b.makerName + '　↗'))
    if (picks.length === 1) {
      assert.equal(await page.locator('.single small').textContent(), picks[0].english)
      assert.equal(await page.locator('.single p').textContent(), picks[0].notes)
    }
  }
  assert.deepEqual(requests.slice(start).filter(url => url.startsWith(origin + '/api/')), [])
  await page.locator('.tile.active').click()
  await page.waitForURL('/makers/' + home.makers.at(-1).id)
  await page.locator('.cover h1').waitFor()

  const empty = Object.fromEntries(Object.keys(home.byKind).map(key => [key, []]))
  await page.route('**/api/home', route => route.fulfill({
    json: { makers: [], byKind: empty, daily: [] }
  }), { times: 1 })
  await page.goto('/')
  await page.getByText('目前沒有公開的酒廠。').waitFor()
  await page.getByText('此分類暫無上架商品。').waitFor()
  await hex.nth(2).click()
  assert.equal(await page.locator('.panel .card').count(), 0)
  await page.route('**/api/home', route => route.fulfill({
    json: { ...home, byKind: { ...home.byKind, 琴酒: home.byKind.威士忌 } }
  }), { times: 1 })
  await page.reload()
  await page.getByText('資料載入失敗，請稍後再試。').waitFor()
}

async function checkStoryList(page, path) {
  const journal = page.locator('#journal')
  const chosen = journal.locator('.chips .chosen')
  const links = journal.locator('.articles a')
  const stories = await (await page.request.get('/api/stories')).json()
  const { topicId, topic } = stories[0]
  const filtered = stories.filter(story => story.topicId === topicId)
  assert(filtered.length < stories.length, 'Seed data must include more than one topic')

  async function verify(label, expected) {
    assert.equal(await chosen.textContent(), label)
    assert.deepEqual(
      await links.evaluateAll(nodes => nodes.map(node => node.pathname)),
      expected.map(story => '/stories/' + story.id)
    )
  }

  await verify('全部', stories)
  await journal.getByRole('button', { name: topic, exact: true }).click()
  const shared = origin + path + '?topic=' + topicId
  assert.equal(page.url(), shared)
  await verify(topic, filtered)
  await page.reload()
  await verify(topic, filtered)
  await journal.getByRole('button', { name: '全部', exact: true }).click()
  assert.equal(page.url(), origin + path)
  await verify('全部', stories)
  await page.goto(shared)
  await verify(topic, filtered)
}

async function checkTopicUrls(page, requests) {
  const journal = page.locator('#journal')
  const stories = await (await page.request.get('/api/stories')).json()
  const links = journal.locator('.articles a')
  const all = journal.getByRole('button', { name: '全部', exact: true })

  async function verifyReset(path) {
    await all.waitFor()
    assert.deepEqual(await links.evaluateAll(nodes => nodes.map(node => node.pathname)),
      stories.map(story => '/stories/' + story.id), 'Invalid topic should show all public stories')
    assert.equal(await journal.locator('.chosen').textContent(), '全部')
    assert.equal(page.url(), origin + path)
  }

  for (const value of ['99999', 'abc', '0', '']) {
    await page.goto('/stories?topic=' + value)
    await verifyReset('/stories')
  }

  // A real topic may have no articles. Its URL and selection must survive.
  await page.route('**/api/topics', route => route.fulfill({
    json: [{ id: 99999, name: '尚未投稿' }]
  }), { times: 1 })
  await page.goto('/stories?topic=99999')
  assert.equal(await journal.locator('.chosen').textContent(), '尚未投稿')
  assert.equal(await links.count(), 0)
  assert.equal(page.url(), origin + '/stories?topic=99999')

  // Keep the URL until a successful retry confirms that the topic is gone.
  const stale = '/?topic=99999&from=demo#journal'
  await page.route('**/api/topics', route => route.fulfill({
    status: 503, json: { traceId: 'topic:42' }
  }), { times: 1 })
  await page.goto(stale)
  const retry = journal.getByRole('button', { name: '重新載入分類' })
  await retry.waitFor()
  assert.match(await journal.innerText(), /查詢編號 topic:42/)
  assert.equal(page.url(), origin + stale)
  const start = requests.length
  await retry.click()
  await verifyReset('/?from=demo#journal')
  assert.doesNotMatch(await journal.innerText(), /topic:42/)
  assert.deepEqual(requests.slice(start).filter(url => url.startsWith(origin + '/api/')),
    [origin + '/api/topics'])

  const { topic, topicId } = stories[0]
  await journal.getByRole('button', { name: topic, exact: true }).click()
  assert.equal(page.url(), origin + '/?from=demo&topic=' + topicId + '#journal')
  await all.click()
  await verifyReset('/?from=demo#journal')
  assert.doesNotMatch(await journal.innerText(), /topic:42/)
}

async function checkTopicRetry(page, requests, basePath) {
  const stories = await (await page.request.get('/api/stories')).json()
  const { topicId, topic } = stories[0]
  const home = basePath === '/'
  const path = basePath + '?topic=' + topicId + (home ? '#journal' : '')
  const journal = page.locator('#journal')
  const retry = journal.getByRole('button', { name: '重新載入分類' })
  const articleIds = () => journal.locator('.articles a').evaluateAll(links =>
    links.map(link => Number(link.pathname.split('/').pop())))

  // Hold responses until the UI has been checked, without timing-dependent sleeps.
  const initial = Promise.withResolvers()
  const recovery = Promise.withResolvers()
  let attempts = 0
  await page.route('**/api/topics', async route => {
    attempts++
    if (attempts === 1) {
      await initial.promise
      return route.fulfill({ status: 500 })
    }
    if (attempts === 2) return route.abort('internetdisconnected')
    await recovery.promise
    return route.continue()
  }, { times: 3 })

  await page.goto(path)
  await journal.getByText('正在載入文章分類…').waitFor()
  assert.equal(page.url(), origin + path)
  if (home) {
    await page.locator('.hero h1').waitFor()
    await page.locator('.panel .card').first().waitFor()
  }
  assert.deepEqual(await articleIds(), stories.map(story => story.id))
  initial.resolve()
  await retry.waitFor()
  assert.equal(await journal.locator('.chips button').count(), 1)
  assert.equal(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth), true)
  let nextMaker
  if (home) {
    const firstMaker = await page.locator('.copy h1').textContent()
    // The mobile layout hides the arrows and keeps adjacent cards interactive.
    await page.locator('.deck .tile.active + .tile').click()
    nextMaker = await page.locator('.copy h1').textContent()
    assert.notEqual(firstMaker, nextMaker)
  }

  const start = requests.length
  const failed = page.waitForEvent('requestfailed', request => request.url() === origin + '/api/topics')
  await retry.click()
  await failed
  await journal.getByText('文章分類載入失敗，目前顯示全部文章。').waitFor()
  assert.deepEqual(await articleIds(), stories.map(story => story.id))

  await retry.click()
  await journal.getByText('正在重新載入分類…').waitFor()
  assert.equal(page.url(), origin + path)
  assert(await retry.isDisabled())
  await retry.dispatchEvent('click')
  recovery.resolve()
  assert.equal(await journal.locator('.chosen').textContent(), topic)
  assert.deepEqual(await articleIds(), stories.filter(s => s.topicId === topicId).map(s => s.id))
  assert.deepEqual(requests.slice(start).filter(url => url.startsWith(origin + '/api/')),
    [origin + '/api/topics', origin + '/api/topics'])
  if (home) assert.equal(await page.locator('.copy h1').textContent(), nextMaker)
  assert.equal(page.url(), origin + path)

  await journal.getByRole('button', { name: '全部', exact: true }).click()
  assert.deepEqual(await articleIds(), stories.map(story => story.id))
  assert.equal(page.url(), origin + basePath + (home ? '#journal' : ''))

  await page.route('**/api/stories', route => route.fulfill({ status: 500 }), { times: 1 })
  await page.goto(basePath)
  await page.locator('.loading a').waitFor()
  assert.equal(await page.locator('.loading p').textContent(), '資料載入失敗，請稍後再試。')
  assert.equal(await journal.count(), 0)
}

async function checkStoryDetail(page, requests) {
  const path = '/stories/3'
  const story = await (await page.request.get('/api' + path)).json()
  assert.notEqual(story.id, story.maker.id, 'Exercise distinct story and maker IDs')
  assert.equal(story.maker.id, story.bottle.makerId)
  await page.goto(path)
  assert.equal(await page.locator('.reading h1').textContent(), story.title)
  assert.equal(await page.locator('.prose .lead').textContent(), story.summary)
  assert.equal(await page.locator('#journal').count(), 0)
  assert.equal(await page.locator('.prose .go').getAttribute('href'), '/makers/' + story.maker.id)
  assert.equal(await page.locator('.prose .go strong').textContent(), story.maker.name)
  assert((await page.locator('.cards .card p').textContent()).includes(story.maker.name))
  assert.equal(await page.locator('.cards .card').getAttribute('href'), '/bottles/' + story.bottle.id)
  assert.equal(await page.locator('.cards .card h3').textContent(), story.bottle.name)

  // A story stays readable when its linked bottle is no longer public.
  await page.route('**/api' + path, route => route.fulfill({ json: {
    ...story,
    bottle: null,
    maker: null,
    publishedUtc: '2026-01-01T16:30:00Z',
    body: '## 小標題\r\n\r\n第一段\n<b>純文字</b>'
  }}), { times: 1 })
  const start = requests.length
  await page.reload()
  assert.match(await page.locator('.reading small').textContent(), /2026\/1\/2/)
  assert.deepEqual(requests.slice(start).filter(url => url.startsWith(origin + '/api/')), [origin + '/api' + path])
  assert.equal(await page.locator('.prose h3').textContent(), '小標題')
  assert.deepEqual(await page.locator('.prose p:not(.lead)').allTextContents(), ['第一段', '<b>純文字</b>'])
  assert.equal(await page.locator('.prose .go, main .block').count(), 0)
  await page.locator('.crumb a').last().click()
  assert.equal(await page.locator('#journal .chosen').textContent(), story.topic)
  assert.equal(page.url(), origin + '/stories?topic=' + story.topicId)
}

async function checkApiErrors(page) {
  const path = '/stories/3'
  const cases = [
    [route => route.fulfill({ status: 404 }), '此內容尚未公開或已下架。'],
    [route => route.fulfill({ status: 500, body: 'Internal details' }), '資料載入失敗，請稍後再試。'],
    [route => route.fulfill({ status: 503, contentType: 'application/problem+json',
      json: { traceId: '0ABC:01', detail: 'private diagnostic' } }), '服務暫時無法使用，請稍後再試。 查詢編號 0ABC:01'],
    [route => route.fulfill({ status: 503, body: '<html>unavailable</html>' }), '服務暫時無法使用，請稍後再試。'],
    [route => route.fulfill({ status: 503, contentType: 'application/problem+json', body: '{' }), '服務暫時無法使用，請稍後再試。'],
    [route => route.fulfill({ status: 503, json: { traceId: '<invalid>' } }), '服務暫時無法使用，請稍後再試。'],
    [route => route.abort('internetdisconnected'), '無法連線，請檢查網路後再試。'],
    [route => route.fulfill({ status: 200, body: '<html>Invalid JSON</html>' }),
      '伺服器回傳的資料格式有誤，請稍後再試。']
  ]

  for (const [respond, expected] of cases) {
    await page.route('**/api' + path, respond, { times: 1 })
    await page.goto(path)
    const status = page.getByRole('status')
    await status.getByRole('link', { name: '回首頁' }).waitFor()
    assert.equal(await status.locator('p').textContent(), expected)
    assert.equal(await page.locator('.reading').count(), 0)
  }

  await page.reload()
  await page.locator('.reading h1').waitFor()
  assert.equal(await page.locator('.loading').count(), 0)
}

async function checkMakers(page, requests) {
  const [makers, bottles, stories] = await Promise.all(
    ['makers', 'bottles', 'stories'].map(async name => (await page.request.get('/api/' + name)).json())
  )
  const paths = selector => page.locator(selector).evaluateAll(links => links.map(link => link.pathname))
  await page.goto('/makers')
  assert.equal(await page.locator('main h1').textContent(), '酒廠巡禮')
  assert.deepEqual(await paths('main .articles a'), makers.map(maker => '/makers/' + maker.id))
  assert.deepEqual(await page.locator('main .articles h3').allTextContents(), makers.map(maker => maker.name))

  const maker = makers.find(item => item.id === 1)
  const products = bottles.filter(bottle => bottle.makerId === maker.id)
  const related = stories.filter(story => products.some(bottle => bottle.id === story.bottleId))
  assert(products.length > 1 && related.length > 0 && related.length < stories.length)
  const start = requests.length
  await page.locator('main .articles a[href="/makers/1"]').click()
  assert.equal(await page.locator('.cover h1').textContent(), maker.name)
  assert.equal(await page.title(), '嶼釀｜' + maker.name)
  assert.equal(await page.locator('.prose .lead').textContent(), maker.description)
  assert.deepEqual(await paths('.cards .card'), products.map(bottle => '/bottles/' + bottle.id))
  assert.deepEqual(await paths('.prose a'), related.map(story => '/stories/' + story.id))
  assert.deepEqual(await page.locator('.prose a').allTextContents(), related.map(s => '專欄　・　' + s.title + ' ↗'))
  const main = await page.locator('main').textContent()
  for (const text of [maker.region, maker.english, maker.heading, maker.history, maker.ingredient, maker.technique]) {
    assert(main.includes(text), text)
  }
  for (const label of await page.locator('.cards .card p').allTextContents()) {
    assert(label.includes(maker.name))
  }
  assert.deepEqual(requests.slice(start).filter(url => url.startsWith(origin + '/api/')),
    [origin + '/api/makers/1/detail'])
  await page.locator('.prose a').first().click()
  assert.equal(await page.locator('.reading h1').textContent(), related[0].title)
  await page.goto('/makers/1')
  await page.locator('.cards .card').first().click()
  assert.equal(await page.locator('.product h1').textContent(), products[0].name)
  await page.locator('.product .go').click()
  assert.equal(await page.locator('.cover h1').textContent(), maker.name)

  await page.route('**/api/makers/1/detail', route => route.fulfill({
    json: { maker, bottles: [], relatedStories: [] }
  }), { times: 1 })
  await page.reload()
  assert.equal(await page.locator('.cover h1').textContent(), maker.name)
  assert.equal(await page.locator('main .block, .prose a').count(), 0)

  await page.route('**/api/makers/1/detail', route => route.fulfill({
    json: { maker, bottles: [bottles.find(b => b.makerId !== maker.id)], relatedStories: [] }
  }), { times: 1 })
  await page.reload()
  await page.getByText('資料載入失敗，請稍後再試。').waitFor()
  assert.equal(await page.locator('.cards .card').count(), 0)
  const missing = await page.goto('/makers/9999')
  assert.equal(missing.status(), 404)
  await page.getByText('此內容尚未公開或已下架。').waitFor()
  await page.goto('/makers/1')
  await page.locator('.cover h1').waitFor()
  await page.route('**/api/makers', route => route.fulfill({ json: [] }), { times: 1 })
  await page.locator('.crumb a[href="/makers"]').click()
  await page.getByText('目前沒有公開的酒廠。', { exact: true }).waitFor()
  assert.equal(await page.locator('main .articles a').count(), 0)
}

const run = async () => {
  const browser = await chromium.launch({ channel: 'chrome' })
  try {
    const context = await browser.newContext({ baseURL: origin, viewport: {width:1366,height:720} })
    const page = await context.newPage()
    page.setDefaultTimeout(5000)
    const errors = [], requests = []
    page.on('pageerror', error => errors.push(error.message))
    page.on('request', request => requests.push(request.url()))
    const button = name => page.getByRole('button', { name, exact:true })
    const view = async (name) => {
      await page.waitForFunction(() => [...document.images].every(img => img.complete && img.naturalWidth))
      await page.evaluate(() => Promise.all(document.getAnimations().filter(a=>Number.isFinite(a.effect.getTiming().iterations)).map(a=>a.finished.catch(()=>{}))))
      assert.equal(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth), true, name)
      if (process.env.ISLE_SHOTS) await page.screenshot({path: 'bin/local-audit/'+name+'.jpg', quality:88})
    }
    const product = '/bottles/5?from=demo#details'
    await page.goto(product)
    await button('未滿 18 歲').waitFor()
    await view('age-gate')
    await page.setViewportSize({width:390,height:844})
    await page.reload()
    await button('未滿 18 歲').waitFor()
    await view('age-mobile')
    assert.equal(await page.locator('.gate').count(),1)
    assert(await page.evaluate(()=>document.querySelector('.warning').getBoundingClientRect().bottom<=innerHeight))
    await page.getByRole('checkbox').check()
    await button('未滿 18 歲').click()
    await button('返回年齡確認').waitFor()
    await page.waitForSelector('.gate',{state:'detached'})
    await view('orchard-mobile')
    await page.setViewportSize({width:1366,height:720})
    await view('orchard')
    await button('聽聽〈橘子晴天〉').click()
    await button('停止播放').click()
    await button('返回年齡確認').click()
    assert.equal(await page.getByRole('checkbox').isChecked(),false)
    assert.deepEqual(requests.filter(url => !url.startsWith(origin+'/') || /^\/(api|media|images)\//.test(new URL(url).pathname)),[])
    console.log('PASS: no private content requests or external requests before confirmation, orchard and sound controls')
    await button('已滿 18 歲').click()
    await page.locator('.product').waitFor()
    assert.equal(page.url(), origin + product)
    await page.reload()
    await page.locator('.product').waitFor()
    assert.equal(await page.evaluate(()=>localStorage.getItem('isle.age18')),null)
    await button('重新確認年齡').click()
    await page.getByRole('checkbox').check()
    await button('已滿 18 歲').click()
    await page.locator('.product').waitFor()
    const left = await page.evaluate(() => Number(localStorage.getItem('isle.age18')) - Date.now())
    assert(left > 2591900000 && left <= 2592000000)
    const next = await context.newPage()
    await next.goto('/#discover')
    await next.locator('.explore').waitFor()
    await next.waitForFunction(()=>document.getElementById('discover').getBoundingClientRect().top < 5)
    await next.close()
    await page.evaluate(()=>localStorage.setItem('isle.age18','1'))
    await page.reload()
    await button('已滿 18 歲').waitFor()
    console.log('PASS: deep link, tab session, 30-day opt-in, expiry and anchors')
    await page.emulateMedia({reducedMotion:'reduce'})
    await page.setViewportSize({width:320,height:568})
    await view('age-compact')
    assert.equal(await page.evaluate(()=>document.getAnimations().length),0)
    await page.goto('/')
    await button('已滿 18 歲').click()
    await page.locator('.hero').waitFor()
    await page.setViewportSize({width:390,height:844})
    await view('home-mobile')
    await button('選單').click()
    await view('menu-mobile')
    await page.keyboard.press('Escape')
    await button('選單').click()
    await page.locator('header a[href="/stories"]').click()
    await page.locator('#journal').waitFor()
    console.log('PASS: compact screen, reduced motion, keyboard and mobile navigation')
    await checkStoryList(page, '/stories')
    await checkTopicUrls(page, requests)
    console.log('PASS: invalid topic URLs, valid empty topic, retry, other parameters and anchors')
    await checkTopicRetry(page, requests, '/')
    await checkTopicRetry(page, requests, '/stories')
    console.log('PASS: slow and failed topics, isolated retries, restored filter and required data failure on home and journal')
    await page.setViewportSize({width:1366,height:720})
    await page.route('**/api/topics', route => route.fulfill({ json: [null] }), { times: 1 })
    await page.goto('/stories')
    await page.locator('#journal .articles a').first().waitFor()
    await page.getByRole('button', { name: '重新載入分類' }).click()
    assert.equal(await page.locator('#journal .chosen').textContent(), '全部')
    assert.equal(page.url(), origin + '/stories')
    console.log('PASS: malformed topics on journal recover without a selected topic')
    await page.goto('/')
    await checkStoryList(page, '/')
    console.log('PASS: story filtering, reload, reset and shared URLs on journal and home')
    await checkPageRequests(page, requests)
    console.log('PASS: exact API requests for home and six list/detail pages')
    await checkBottleDetail(page, requests, origin)
    await checkCatalog(page, requests, origin)
    await checkStoryDetail(page, requests)
    console.log('PASS: story detail, Taipei date, text formatting, linked and hidden bottles, topic breadcrumb')
    await checkApiErrors(page)
    console.log('PASS: 404, 500, 503 trace and fallback, disconnected request, invalid JSON and recovery on reload')
    await checkMakers(page, requests)
    console.log('PASS: one maker detail request, story and bottle navigation, empty, mismatched maker and 404')
    await checkHome(page, requests, view)
    console.log('PASS: home carousel, scroll reveal, seven panels, daily, no refetch, empty and mismatched groups')
    await page.goto('/')
    await page.locator('.hero').waitFor()
    await page.locator('.scroll').click()
    await page.locator('.grid.show').waitFor()
    await page.locator('.hex').nth(3).click()
    await page.locator('.panel a[href*="kind"]').click()
    await page.locator('.chips .chosen').waitFor()
    assert.equal(await page.locator('.chips .chosen').textContent(),'琴酒')
    await page.route('**/api/home', async route => {
      const result = await route.fetch()
      const home = await result.json()
      const makers = home.makers
      makers[0].name = '霧嶺山麓海風與橡木熟成工坊'
      makers[0].description = '沿著茶園走過山林，隨著海風抵達橡木桶熟成的倉庫。'.repeat(3)
      await route.fulfill({ json: home })
    }, { times: 1 })
    await page.goto('/')
    await page.locator('.hero').waitFor()
    for(const [width,height] of [[320,568],[390,844],[1280,720],[1366,720]]) {
      await page.setViewportSize({width,height})
      await view('hero-'+width)
      assert(await page.evaluate(()=>document.querySelector('.copy .outline').getBoundingClientRect().bottom <
        document.querySelector('.deck').getBoundingClientRect().top))
    }
    await button('下一間').click()
    assert.notEqual(await page.locator('.copy h1').textContent(),'霧嶺山麓海風與橡木熟成工坊')
    await checkSpecialKinds(page)
    console.log('PASS: long hero, carousel, category escaping and favorites')
    await page.addInitScript(() => {
      for(const name of ['localStorage','sessionStorage'])
        Object.defineProperty(window,name,{get(){throw new Error('disabled')}})
    })
    await page.goto('/')
    await button('已滿 18 歲').click()
    await page.locator('.hero').waitFor()
    await page.reload()
    await button('已滿 18 歲').waitFor()
    assert.deepEqual(errors, [])
    console.log('PASS: disabled storage and no unhandled exceptions')
  } finally {
    await browser.close()
  }
}
run().catch(e=>{console.error(e);process.exitCode=1})
