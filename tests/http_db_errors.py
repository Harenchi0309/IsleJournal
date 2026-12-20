"""Exercise editor write failures using real HTTP and disposable SQLite."""
import html
import http.cookiejar
import json
import os
import re
import sqlite3
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory
from time import monotonic
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import Request, build_opener, ProxyHandler, HTTPRedirectHandler, HTTPCookieProcessor

import local_flow as flow


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


class Editor:
    def __init__(self):
        self.client = build_opener(ProxyHandler({}), HTTPCookieProcessor(http.cookiejar.CookieJar()), NoRedirect())
        self.token = self.read_token('/desk/login')
        assert self.send('/desk/login', {})[0] == 302
        self.token = self.read_token('/desk/edit')

    def topic_versions(self):
        with self.client.open(flow.BASE + '/desk/topics', timeout=10) as response:
            return flow.topic_versions(response.read().decode())

    def creation_key(self, path):
        with self.client.open(flow.BASE + path, timeout=10) as response:
            return flow.creation_key(response.read().decode())

    def read_token(self, path):
        with self.client.open(flow.BASE + path, timeout=10) as response:
            return re.search('name="__RequestVerificationToken"[^>]*value="([^"]+)"',
                             response.read().decode())[1]

    def send(self, path, form):
        fields = dict(form, __RequestVerificationToken=self.token)
        if fields.pop('upload_image', False):
            boundary = 'IsleTestBoundary'
            parts = [f'--{boundary}\r\nContent-Disposition: form-data; name="{k}"\r\n\r\n{v}\r\n'.encode()
                     for k, v in fields.items()]
            parts.extend([f'--{boundary}\r\nContent-Disposition: form-data; name="Upload"; filename="test.jpg"\r\nContent-Type: image/jpeg\r\n\r\n'.encode(),
                          (flow.ROOT/'wwwroot/images/journal.jpg').read_bytes(), f'\r\n--{boundary}--\r\n'.encode()])
            request = Request(flow.BASE + path, b''.join(parts),
                              {'Content-Type': 'multipart/form-data; boundary='+boundary})
        else:
            request = Request(flow.BASE + path, urlencode(fields, doseq=True).encode())
        try:
            response = self.client.open(request, timeout=60)
        except HTTPError as error:
            response = error
        with response:
            self.headers = response.headers
            return response.code, response.headers.get('Location'), response.read().decode()

    def post(self, case, path, form):
        start = monotonic()
        status, location, body = self.send(path, form)
        chain = str(status)
        if status == 302:
            assert location.startswith('/desk')
            with self.client.open(flow.BASE + location, timeout=10) as response:
                chain += f' -> {response.status}'
                body = response.read().decode()
        notice = re.search(r'role="status">([^<]+)', html.unescape(body))
        message = notice[1] if notice else ''
        print(case, path, chain, round(monotonic()-start, 2), 's', len(body), 'chars', message)
        assert not any(s in body for s in ('SqliteException', 'DbUpdateException', 'lab_failure'))
        return status, message, html.unescape(body)


def run(folder):
    (folder/'wwwroot').symlink_to(flow.ROOT/'wwwroot', target_is_directory=True)
    log = folder/'server.jsonl'
    with log.open('w') as output, flow.server(folder, sql_log=output), \
            closing(sqlite3.connect(folder/'App_Data/journal.db')) as db:
        def snapshot():
            return [db.execute('SELECT * FROM '+table+' ORDER BY Id').fetchall()
                    for table in ('Topics','Stories','Bottles','Makers','Images')] + [db.execute('SELECT * FROM CreateReceipts').fetchall()]

        original = snapshot()
        rev = db.execute('SELECT Revision FROM Bottles WHERE Id=5').fetchone()[0]
        topic, story, bottle = Editor(), Editor(), Editor()
        version, revisions = topic.topic_versions()
        cases = [
            (topic, '/desk/topic', dict(id=1, name='新的測試分類', revision=revisions['1'], active='true')),
            (story, '/desk/save', dict(Title='測試文章', Summary='摘要', Body='測試內文',
                                      TopicId=1, Photo=1, actionType='draft')),
            (bottle, '/desk/bottles/listing', dict(id=5, revision=rev, listed='false'))]
        order = [row[0] for row in db.execute('SELECT Id FROM Topics ORDER BY Position DESC, Id DESC')]
        maker_rev = db.execute('SELECT Revision FROM Makers WHERE Id=1').fetchone()[0]
        story_id, story_rev = db.execute('SELECT Id,Revision FROM Stories WHERE Stage=2 LIMIT 1').fetchone()
        cases.extend([
            (Editor(), '/desk/reorder', dict(ids=order, listVersion=version)),
            (Editor(), '/desk/topic', dict(name='新增測試', position=9, active='true')),
            (Editor(), '/desk/bottles/save', dict(Name='測試商品', Description='保留介紹', MakerId=1,
                                                Kind='琴酒', Volume=700, Abv=43, Listed='true')),
            (Editor(), '/desk/makers/save', dict(Id=1, Revision=maker_rev, Name='測試酒廠',
                                                 Description='保留酒廠介紹', Region='山區', upload_image=True)),
            (Editor(), '/desk/withdraw', dict(id=story_id, revision=story_rev))])
        for client, index, path in [(story, 1, '/desk/edit'), (cases[5][0], 5, '/desk/bottles/edit')]:
            cases[index][2]['IdempotencyKey'] = client.creation_key(path)
        duplicate = db.execute('SELECT Name FROM Topics WHERE Id=2').fetchone()[0]
        assert '唯一' in topic.post('duplicate', cases[0][1], dict(cases[0][2], name=duplicate))[1]
        assert '資料已變動' in bottle.post('stale', cases[2][1], dict(cases[2][2], revision=rev+1))[1]
        assert snapshot() == original

        def check_failures(results, expected):
            for i, (status, message, body) in enumerate(results):
                assert status == (302 if i in (2, 7) else 200) and expected in message, (i,status,message)
                assert '重複' not in message
                if expected == '儲存失敗':
                    assert re.search(r'查詢編號 \S+', message)
            pages = [result[2] for result in results]
            for index in (1, 5):
                assert flow.creation_key(pages[index]) == cases[index][2]['IdempotencyKey']
            assert 'value="新的測試分類"' in pages[0]
            assert all(value in pages[1] for value in ('測試文章','摘要','測試內文'))
            assert re.findall(r'data-id="(\d+)"', pages[3]) == list(map(str, order))
            assert 'value="新增測試"' in pages[4]
            assert all(value in pages[5] for value in ('測試商品','保留介紹','value="43"','value="700"'))
            assert all(value in pages[6] for value in ('測試酒廠','保留酒廠介紹','請重新選擇上傳圖片'))
            assert re.search(fr'name="Revision"[^>]*value="{maker_rev}"', pages[6])
            assert snapshot() == original

        db.execute('BEGIN IMMEDIATE')
        try:
            with ThreadPoolExecutor(max_workers=len(cases)) as pool:
                pending = [pool.submit(client.post, 'busy', path, form) for client, path, form in cases]
                results = [future.result() for future in pending]
        finally:
            db.rollback()
        check_failures(results, "忙碌")
        failures = [('Topics','UPDATE'), ('Topics','INSERT'), ('Stories','INSERT'), ('Stories','UPDATE'),
                    ('Bottles','UPDATE'), ('Bottles','INSERT'), ('Makers','UPDATE')]
        for table, event in failures:
            db.execute(f"""CREATE TRIGGER fail_{table}_{event} BEFORE {event} ON {table}
                           BEGIN SELECT RAISE(ABORT,'lab_failure'); END""")
        check_failures([client.post('abort', path, form) for client, path, form in cases], '儲存失敗')
        for action in ('publish', 'schedule'):
            form = dict(cases[1][2], actionType=action)
            if action == 'schedule':
                form['Schedule'] = '2099-01-01T12:30'
            status, message, body = story.post(action, '/desk/save', form)
            assert status == 200 and '儲存失敗' in message
            assert f'value="{action}" selected' in body
            if action == 'schedule':
                assert form['Schedule'] in body
        assert snapshot() == original
        for table, event in failures:
            db.execute(f'DROP TRIGGER fail_{table}_{event}')
        for client, path, form in cases:
            if path == '/desk/reorder':
                # The earlier successful rename invalidates the previous order snapshot.
                form = dict(form, listVersion=client.topic_versions()[0])
            assert client.post('manual retry', path, form)[0] == 302
        assert db.execute('SELECT Name FROM Topics WHERE Id=1').fetchone() == ('新的測試分類',)
        assert db.execute('SELECT COUNT(*) FROM Stories WHERE Title=?', ('測試文章',)).fetchone() == (1,)
        assert db.execute('SELECT Listed,Revision FROM Bottles WHERE Id=5').fetchone() == (0, rev+1)

        assert db.execute('SELECT COUNT(*) FROM Bottles WHERE Name="測試商品"').fetchone() == (1,)
        assert db.execute('SELECT Stage,Revision FROM Stories WHERE Id=?',(story_id,)).fetchone() == (3,story_rev+1)
        assert db.execute('SELECT Revision,Name FROM Makers WHERE Id=1').fetchone() == (maker_rev+1,'測試酒廠')
        editor, path, form = cases[6]
        status, message, body = editor.post('stale retry', path, dict(form, Name='未儲存內容', upload_image=False))
        assert status == 200 and '資料已變動' in message and '未儲存內容' in body
        assert re.search(fr'name="Revision"[^>]*value="{maker_rev}"', body)
        assert db.execute('SELECT Revision,Name FROM Makers WHERE Id=1').fetchone() == (maker_rev+1,'測試酒廠')

    observed = set()
    for line in log.read_text().splitlines():
        event = json.loads(line)
        for scope in event.get('Scopes', []):
            for marker in ('SQLite Error 5:', 'SQLite Error 19:'):
                if marker in line and scope.get('RequestPath'):
                    observed.add((scope['RequestPath'], marker))
    print('HTTP log evidence', sorted(observed))
    for _, path, _ in cases:
        for marker in ('SQLite Error 5:', 'SQLite Error 19:'):
            assert (path, marker) in observed
    print('PASS failed writes unchanged, manual resubmission persisted exactly once')


if __name__ == '__main__':
    if not __debug__:
        raise RuntimeError('Run with assertions enabled')
    os.environ.update(ASPNETCORE_ENVIRONMENT='Production', DOTNET_ENVIRONMENT='Production')
    with TemporaryDirectory() as tmp:
        run(Path(tmp))
