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
  } finally { db.close() }
}

async function outage(page) {
  await story(page)
  // Block opens only in this throwaway root. Keep its keys and static files available.
  fs.renameSync(file, file+'.saved')
  try {
    fs.mkdirSync(file)
    const session = await page.context().newCDPSession(page)
    await session.send('Network.enable')
    let status
    session.on('Network.responseReceivedExtraInfo', info => { if (info.statusCode >= 400) status = info.statusCode })
    try {
      status = await submit(page, '#submitStory')
    } catch (error) {
      // Chrome substitutes a built-in error page for an empty 500 response.
      if (!error.message.includes('ERR_HTTP_RESPONSE_CODE_FAILURE')) throw error
      await page.waitForFunction(() => document.documentURI.startsWith('chrome-error:'))
    }
    const editor = await page.locator('#editor').count()
    console.log('outage POST', status, 'editor count', editor, 'browser text', (await page.locator('body').innerText()).slice(0,120))
    assert.equal(status, 500)
    assert.equal(editor, 0)
    for (const route of ['/desk/edit','/api/topics','/desk/login']) {
      const response = await page.request.get(base+route)
      console.log(route, response.status(), (await response.body()).length, 'bytes')
      assert.equal(response.status(), route === '/desk/login' ? 200 : 500)
    }
  } finally {
    if (fs.statSync(file, {throwIfNoEntry:false})?.isDirectory()) fs.rmdirSync(file)
    fs.renameSync(file+'.saved', file)
  }
  assert.equal((await page.goto(base+'/desk/edit')).status(), 200)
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
    const page = await browser.newPage()
    page.setDefaultTimeout(10000)
    await page.route('**/*', route => route.request().url().startsWith(base+'/') ? route.continue() : route.abort())
    await page.goto(base+'/desk/login')
    await submit(page, 'form[action="/desk/login"] button')
    await (mode === 'write' ? writes(page) : outage(page))
  } finally { await browser.close() }
}
main().catch(error => { console.error(error); process.exitCode = 1 })
