// Invoked only by browser_db_errors.py from its disposable content root.
const { chromium } = require('playwright')
const { DatabaseSync } = require('node:sqlite')
const fs = require('node:fs')
const path = require('node:path')
const assert = require('node:assert/strict')
const [base, mode] = process.argv.slice(2)
assert.match(base, /^http:\/\/127\.0\.0\.1:\d+$/)
assert.match(process.cwd(), /\/isle-browser-[^/]+\/(write|outage)$/)
assert.equal(path.basename(process.cwd()), mode)
const file = 'App_Data/journal.db'
assert.equal(fs.realpathSync(file), path.resolve(file))

async function submit(page, button) {
  const [response] = await Promise.all([
    page.waitForNavigation({ waitUntil: 'domcontentloaded' }),
    page.locator(button).click()
  ])
  return response.status()
}

async function story(page) {
  await page.goto(base + '/desk/edit')
  const fields = {Title:'尚未儲存的文章', Summary:'測試摘要', Body:'第一行\n第二行 <文字> & 記號'}
  for (const [id, text] of Object.entries(fields)) await page.fill('#'+id, text)
  await page.selectOption('#Photo', '3')
  await page.selectOption('#actionType', 'schedule')
  await page.fill('#Schedule', '2099-01-01T12:30')
  return {...fields, Photo:'3', actionType:'schedule', Schedule:'2099-01-01T12:30',
          TopicId:await page.inputValue('#TopicId'), Revision:await page.inputValue('#Revision')}
}

async function notice(page, text) {
  const alert = page.locator('[role="status"]').filter({hasText:text})
  await alert.waitFor({state:'visible'})
  assert.doesNotMatch(await page.locator('body').innerText(), /SqliteException|lab_failure|DbUpdateException/)
}

async function writes(page) {
  const db = new DatabaseSync(file)
  try {
    const fields = await story(page)
    const count = () => db.prepare('SELECT count(*) AS n FROM Stories WHERE Title=?').get(fields.Title).n
    db.exec('BEGIN IMMEDIATE')
    try {
      assert.equal(await submit(page, '#submitStory'), 200)
      await notice(page, '資料庫忙碌')
      for (const [key, value] of Object.entries(fields)) assert.equal(await page.inputValue('#'+key), value, key)
      assert.ok(await page.isVisible('#Schedule'))
      assert.equal(count(), 0)
    } finally { db.exec('ROLLBACK') }
    await submit(page, '#submitStory')
    await notice(page, '文章已儲存')
    assert.equal(count(), 1)
    console.log('PASS busy, story fields, scheduled time, resubmit once')

    await page.goto(base + '/desk/makers/edit/1')
    const revision = await page.inputValue('#Revision')
    await page.fill('#Name', '酒廠新名稱')
    await page.fill('#Description', '保留酒廠介紹')
    await page.setInputFiles('#Upload', 'wwwroot/images/journal.jpg')
    db.exec("CREATE TRIGGER fail BEFORE UPDATE ON Makers BEGIN SELECT RAISE(ABORT,'lab_failure'); END")
    assert.equal(await submit(page, '#catalogEditor button[type=submit]'), 200)
    await notice(page, '查詢編號')
    assert.ok(await page.getByText('請重新選擇上傳圖片。').isVisible())
    assert.equal(await page.inputValue('#Upload'), '')
    assert.equal(await page.inputValue('#Name'), '酒廠新名稱')
    assert.equal(await page.inputValue('#Description'), '保留酒廠介紹')
    assert.equal(await page.inputValue('#Revision'), revision)
    assert.equal(db.prepare('SELECT Revision FROM Makers WHERE Id=1').get().Revision, Number(revision))
    console.log('PASS abort, upload prompt, text and revision')

    await page.goto(base + '/desk/topics')
    const names = page.locator('.topic-form input[name=name]')
    const duplicate = await names.nth(1).inputValue()
    await names.first().fill(duplicate)
    await submit(page, '.topic-row:first-child form button')
    await notice(page, '分類名稱需唯一')
    assert.equal(await names.first().inputValue(), duplicate)
    console.log('PASS duplicate and retained topic')

    const older = await page.context().newPage()
    await older.goto(base + '/desk/topics')
    await page.goto(base + '/desk/topics')
    const first = '.topic-row:first-child form'
    await page.uncheck(first+' input[name=active]')
    await submit(page, first+' button')
    await older.fill(first+' input[name=name]', '舊頁輸入')
    assert.equal(await submit(older, first+' button'), 409)
    assert.match(await older.getByRole('alert').innerText(), /舊頁輸入/)
    assert.equal(await older.isChecked(first+' input[name=active]'), false)
    assert.notEqual(await older.inputValue(first+' input[name=name]'), '舊頁輸入')
    await page.click('.topic-row:first-child [data-shift="1"]')
    await submit(page, '#order button')
    assert.equal(await page.locator('.topic-row:first-child').getAttribute('data-id'), '2')
    await older.click('.topic-row:last-child [data-shift="-1"]')
    assert.equal(await submit(older, '#order button'), 409)
    assert.match(await older.getByRole('alert').innerText(), /未儲存的分類編號順序/)
    assert.equal(await older.locator('.topic-row:first-child').getAttribute('data-id'), '2')
    await older.close()
    console.log('PASS topic conflict shows pending input separately and current checkbox/order')
  } finally { db.close() }
}

async function outage(page) {
  const fields = await story(page)
  const maker = await page.context().newPage()
  await maker.goto(base+'/desk/makers/edit/1')
  const revision = await maker.inputValue('#Revision')
  await maker.fill('#Name', '暫存酒廠')
  await maker.setInputFiles('#Upload', 'wwwroot/images/journal.jpg')
  const catalog = await page.context().newPage()
  catalog.setDefaultTimeout(10000)
  let attempts = 0
  page.on('request', req => { if (req.method() === 'POST') attempts++ })
  // Block opens only in this throwaway root. Keep its keys and static files available.
  fs.renameSync(file, file+'.saved')
  try {
    fs.mkdirSync(file)
    const [response, cancelled] = await Promise.all([
      page.waitForNavigation({waitUntil:'domcontentloaded'}),
      page.evaluate(() => {
        const form = document.querySelector('#editor')
        let blocked = false
        window.addEventListener('submit', e => { blocked = e.defaultPrevented })
        form.requestSubmit()
        form.requestSubmit()
        return blocked
      })
    ])
    assert.ok(cancelled)
    assert.equal(response.status(), 503)
    assert.match(response.headers()['cache-control'], /no-store/)
    assert.ok(await page.isVisible('#recovery'))
    for (const [key, value] of Object.entries(fields)) {
      assert.equal(await page.inputValue('#'+key), value, key)
      assert.ok(await page.locator('#'+key).evaluate(el => el.readOnly))
    }
    assert.equal(await page.locator('form,button').count(), 0)
    assert.doesNotMatch(await page.content(), /RequestVerificationToken|SqliteException|journal.db/)
    assert.equal(await submit(maker, '#catalogEditor button[type=submit]'), 503)
    assert.equal(await maker.inputValue('#Name'), '暫存酒廠')
    assert.equal(await maker.inputValue('#Revision'), revision)
    assert.match(await maker.locator('body').innerText(), /重新選擇圖片/)
    assert.equal((await maker.goto(base+'/desk/edit')).status(), 503)
    assert.match(await maker.getByRole('alert').innerText(), /資料庫暫時無法使用/)
    assert.equal(await maker.locator('#recovery').count(), 0)
    const api = await page.request.get(base+'/api/topics')
    assert.equal(api.status(), 503)
    assert.match(api.headers()['content-type'], /application\/problem\+json/)
    assert.match(api.headers()['cache-control'], /no-store/)
    const problem = await api.json()
    assert.equal(problem.status, 503)
    assert.ok(problem.traceId && problem.title)
    assert.doesNotMatch(JSON.stringify(problem), /SqliteException|journal.db|App_Data/)
    assert.equal((await page.request.get(base+'/desk/login')).status(), 200)
    await catalog.goto(base+'/bottles')
    const responses = ['kinds', 'search'].map(part => catalog.waitForResponse(base+'/api/bottles/'+part))
    await catalog.getByRole('button', {name:'已滿 18 歲', exact:true}).click()
    for (const response of await Promise.all(responses)) {
      assert.equal(response.status(), 503)
      const {traceId} = await response.json()
      assert.ok(traceId)
      await catalog.getByText('查詢編號 ' + traceId).waitFor()
    }
    console.log('PASS 503 recovery, double submit guard, maker, HTML and ProblemDetails')
  } finally {
    if (fs.statSync(file, {throwIfNoEntry:false})?.isDirectory()) fs.rmdirSync(file)
    fs.renameSync(file+'.saved', file)
  }
  await catalog.getByRole('button', {name:'重新載入分類'}).click()
  await catalog.getByRole('button', {name:'重新載入酒款'}).click()
  await catalog.locator('.cards .card').first().waitFor()
  await catalog.locator('.chips').getByText('琴酒').waitFor()
  assert.doesNotMatch(await catalog.locator('body').innerText(), /查詢編號/)
  console.log('PASS real 503 trace IDs for kinds and search, cleared after recovery')
  const [list] = await Promise.all([page.context().waitForEvent('page', {timeout:10000}), page.getByRole('link', {name:'另開列表確認'}).click()])
  await list.waitForLoadState()
  assert.equal(list.url(), base+'/desk')
  assert.equal(await page.inputValue('#Body'), fields.Body)
  assert.equal(attempts, 1)
  assert.equal((await page.request.get(base+'/api/topics')).status(), 200)
  const db = new DatabaseSync(file, {readOnly:true})
  try {
    assert.equal(db.prepare('SELECT count(*) AS n FROM Stories WHERE Title=?').get('尚未儲存的文章').n, 0)
  } finally { db.close() }
  console.log('PASS restored database, no unintended story')
}

async function main() {
  const browser = await chromium.launch({channel:'chrome', headless:true})
  try {
    console.log('Chrome', browser.version(), mode)
    const context = await browser.newContext()
    const page = await context.newPage()
    page.setDefaultTimeout(10000)
    await context.route('**/*', route => route.request().url().startsWith(base+'/') ? route.continue() : route.abort())
    await page.goto(base+'/desk/login')
    await submit(page, 'form[action="/desk/login"] button')
    await (mode === 'write' ? writes(page) : outage(page))
  } finally { await browser.close() }
}
main().catch(error => { console.error(error); process.exitCode = 1 })
