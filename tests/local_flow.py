"""Integration smoke test for a Release build. Uses only temporary data."""
import http.cookiejar
import html
import json
import os
import re
import socket
import sqlite3
import subprocess
import tempfile
import time
import urllib.error
import urllib.parse
import urllib.request
from contextlib import closing, contextmanager
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
with socket.socket() as probe:
    probe.bind(('127.0.0.1', 0))
    HOST = probe.getsockname()
BASE = f'http://127.0.0.1:{HOST[1]}'
LOCAL = ROOT / 'bin/local-runtime/dotnet'
DLL = ROOT / 'bin/Release/net10.0/IsleJournal.dll'
cookies = http.cookiejar.CookieJar()
agent = urllib.request.build_opener(urllib.request.ProxyHandler({}),
                                    urllib.request.HTTPCookieProcessor(cookies))


def request(path, form=None, status=200):
    data = urllib.parse.urlencode(form, doseq=True).encode() if form is not None else None
    try:
        with agent.open(BASE+path, data, timeout=8) as r:
            assert r.status == status, (path, r.status, status)
            text = r.read().decode()
            return text if path.startswith('/api/') else html.unescape(text)
    except urllib.error.HTTPError as e:
        assert e.code == status, (path, e.code, status)
        return ''


def api(path):
    return json.loads(request('/api/'+path))


@contextmanager
def server(folder, demo=True, keep_session=False, sql_log=None):
    if not keep_session:
        cookies.clear()
    with socket.socket() as sock:
        if not sock.connect_ex(HOST):
            raise RuntimeError('測試連接埠被占用，請重新執行。')
    env = {**os.environ, 'ISLE_DEMO': '1' if demo else '0', 'ISLE_PORT': str(HOST[1]),
           'Logging__LogLevel__Default': 'Error'}
    if sql_log is not None:
        env.update({
            'Logging__Console__LogLevel__Microsoft.EntityFrameworkCore.Database.Command': 'Information',
            'Logging__Console__FormatterName': 'json',
            'Logging__Console__FormatterOptions__IncludeScopes': 'true'
        })
    process = subprocess.Popen([str(LOCAL) if LOCAL.exists() else 'dotnet', str(DLL),
                                '--contentRoot', str(folder)], cwd=folder, env=env, stdout=sql_log)
    try:
        for _ in range(450):
            assert process.poll() is None, 'server stopped'
            try:
                if 'app/assets/' in request('/'):
                    break
            except urllib.error.URLError:
                time.sleep(.1)
        else:
            raise RuntimeError('server not ready')
        yield
    finally:
        if process.poll() is None:
            process.terminate()
        process.wait(timeout=10)


def sql_by_request(log, path):
    """Exclude startup and background jobs by grouping EF commands by HTTP request."""
    commands = {}
    for line in log.read_text().splitlines():
        event = json.loads(line)
        if event.get('EventId') != 20101:  # EF Core CommandExecuted
            continue
        for scope in event.get('Scopes', []):
            if scope.get('RequestPath') == path:
                commands.setdefault(scope['RequestId'], []).append(event['State']['commandText'])
    return commands


def home_flow(folder):
    folder.mkdir()
    (folder / 'wwwroot').symlink_to(ROOT / 'wwwroot', target_is_directory=True)
    log = folder / 'commands.jsonl'
    kinds = ('威士忌', '琴酒', '清酒', '葡萄酒', '啤酒')
    expected_counts = []

    def check():
        # Reproduce the original Vue selection using the legacy public lists.
        makers = api('makers')
        maker_names = {m['id']: m['name'] for m in makers}
        maker_fields = ('id', 'name', 'english', 'description', 'photo', 'imageId')
        fields = ('id', 'name', 'kind', 'abv', 'photo', 'label', 'imageId', 'english', 'notes')
        cards = [{**{key: b[key] for key in fields}, 'makerName': maker_names[b['makerId']]}
                 for b in api('bottles')]
        day = int((time.time() + 8 * 3600) // 86400)
        home = api('home')
        last_day = int((time.time() + 8 * 3600) // 86400)
        assert set(home) == {'makers', 'byKind', 'daily'}
        assert home['makers'] == [{key: m[key] for key in maker_fields} for m in makers[:5]]
        assert home['byKind'] == {kind: [b for b in cards if b['kind'] == kind][:2] for kind in kinds}
        count = len(cards)
        # A request may cross midnight in Taiwan.
        assert any(home['daily'] == [cards[(d + i) % count] for i in range(min(2, count))]
                   for d in (day, last_day))
        expected_counts.append(3 if not count else 5 if count > 1 and home['daily'][-1] == cards[0] else 4)
        return home

    with log.open('w') as output, server(folder, demo=False, sql_log=output):
        assert len(check()['makers']) == 5
        with closing(sqlite3.connect(folder / 'App_Data/journal.db')) as db:
            with db:
                db.execute("UPDATE Bottles SET Kind = '琴酒', MakerId = 1, ImageId = 'test-image' WHERE Id = 1")
            promoted = check()
            assert promoted['byKind']['琴酒'][0]['id'] == 1
            assert 1 not in [m['id'] for m in promoted['makers']]
            with db:
                db.execute('UPDATE Bottles SET Listed = 0 WHERE Id NOT IN (1, 3)')
                db.execute("UPDATE Bottles SET Kind = '自訂' WHERE Id = 3")
            assert {b['id'] for b in check()['daily']} == {1, 3}
            with db:
                db.execute('UPDATE Bottles SET Listed = 0 WHERE Id = 1')
            single = check()
            assert [b['id'] for b in single['daily']] == [3] and not any(single['byKind'].values())
            with db:
                db.execute('UPDATE Makers SET Listed = 0 WHERE Id = 1')
            assert check()['daily'] == []
            with db:
                db.execute('UPDATE Makers SET Listed = 0')
            assert check()['makers'] == []

    commands = list(sql_by_request(log, '/api/home').values())
    assert [len(group) for group in commands] == expected_counts
    for makers, groups, count, *daily in commands:
        assert 'LIMIT' in makers and 'ORDER BY' in makers
        assert 'ROW_NUMBER() OVER(PARTITION BY' in groups and '"row" <= 2' in groups
        assert 'COUNT(*)' in count
        assert all('LIMIT' in sql and 'ORDER BY' in sql for sql in daily)
        assert not daily or 'OFFSET' in daily[0]
        for sql in [makers, groups, *daily]:
            assert not any(field in sql for field in ('"Revision"', '"Process"', '"History"', '"Bytes"'))
    print('PASS: home slides, five top-two groups, daily rotation, custom, hidden, single and empty, bounded SQL')


def story_detail_flow(folder):
    folder.mkdir()
    (folder / 'wwwroot').symlink_to(ROOT / 'wwwroot', target_is_directory=True)
    log = folder / 'commands.jsonl'
    cases = [(1, 1), (1, 0), (0, 1), (0, 0)]
    with log.open('w') as output, server(folder, demo=False, sql_log=output):
        with closing(sqlite3.connect(folder / 'App_Data/journal.db')) as db:
            bottle_id = db.execute('SELECT BottleId FROM Stories WHERE Id = 3').fetchone()[0]
            bottle = api(f'bottles/{bottle_id}')
            maker = api(f'makers/{bottle["makerId"]}')
            bottle_fields = ('id', 'name', 'kind', 'abv', 'photo', 'label', 'imageId', 'makerId')
            maker_fields = ('id', 'name', 'photo', 'imageId')
            for maker_up, bottle_up in cases:
                with db:
                    db.execute('UPDATE Makers SET Listed = ? WHERE Id = ?', (maker_up, maker['id']))
                    db.execute('UPDATE Bottles SET Listed = ? WHERE Id = ?', (bottle_up, bottle_id))
                story = api('stories/3')
                assert story['id'] == 3 and story['title'] and story['body']
                assert set(story) == {'id', 'title', 'summary', 'body', 'photo', 'publishedUtc',
                                      'topicId', 'topic', 'bottle', 'maker'}
                if maker_up and bottle_up:
                    assert story['bottle'] == {key: bottle[key] for key in bottle_fields}
                    assert story['maker'] == {key: maker[key] for key in maker_fields}
                else:
                    assert story['bottle'] is None and story['maker'] is None
                print(f'PASS: maker={maker_up} bottle={bottle_up} article=200 visible={bool(story["bottle"])}')

            with db:
                db.execute('UPDATE Stories SET BottleId = NULL WHERE Id = 3')
            unlinked = api('stories/3')
            assert unlinked['bottle'] is None and unlinked['maker'] is None

    commands = sql_by_request(log, '/api/stories/3')
    assert len(commands) == len(cases) + 1, commands
    for statements in commands.values():
        assert len(statements) == 1, statements
        sql = statements[0]
        assert 'LEFT JOIN' in sql and '"Makers"' in sql and '"Bottles"' in sql
        assert not any(field in sql for field in ('"Revision"', '"Process"', '"Nose"', '"History"'))
    print('PASS: unlinked story and one projected SQL command per article request')


def maker_detail_flow(folder):
    folder.mkdir()
    (folder / 'wwwroot').symlink_to(ROOT / 'wwwroot', target_is_directory=True)
    log = folder / 'commands.jsonl'
    expected_sql = {}

    def detail(maker_id, status=200):
        path = f'/api/makers/{maker_id}/detail'
        expected_sql.setdefault(path, []).append(3 if status == 200 else 1)
        body = request(path, status=status)
        return json.loads(body) if status == 200 else None

    with log.open('w') as output, server(folder, demo=False, sql_log=output):
        makers = api('makers')
        bottles = api('bottles')
        stories = api('stories')
        cards = {b['id']: b for b in api('bottles/search?pageSize=100')['items']}
        fields = ('id', 'name', 'english', 'region', 'photo', 'imageId', 'description',
                  'heading', 'history', 'ingredient', 'technique')
        for maker in makers:
            # Compare both lists against the original Vue filtering and ordering.
            ids = [b['id'] for b in bottles if b['makerId'] == maker['id']]
            assert detail(maker['id']) == {
                'maker': {key: maker[key] for key in fields},
                'bottles': [cards[i] for i in ids],
                'relatedStories': [{'id': s['id'], 'title': s['title']}
                                   for s in stories if s['bottleId'] in ids]
            }
        detail(9999, status=404)

        def check(bottle_ids, story_ids):
            data = detail(1)
            assert data['maker']['id'] == 1
            assert [b['id'] for b in data['bottles']] == bottle_ids, data
            assert [s['id'] for s in data['relatedStories']] == story_ids, data

        with closing(sqlite3.connect(folder / 'App_Data/journal.db')) as db:
            with db:
                db.execute('UPDATE Makers SET Listed = 0 WHERE Id = 1')
            detail(1, status=404)
            with db:
                db.execute('UPDATE Makers SET Listed = 1 WHERE Id = 1')
                db.execute("UPDATE Bottles SET ImageId = 'test-image' WHERE Id = 3")
                db.execute('UPDATE Stories SET PublishedUtc = (SELECT PublishedUtc FROM Stories WHERE Id = 1) WHERE Id = 3')
            check([3, 1], [3, 1])
            with db:
                db.execute('UPDATE Topics SET Active = 0 WHERE Id = 1')
            check([3, 1], [3])
            with db:
                db.execute('UPDATE Topics SET Active = 1 WHERE Id = 1')
                db.execute('UPDATE Stories SET Stage = 0 WHERE Id = 3')
            check([3, 1], [1])
            with db:
                db.execute('UPDATE Stories SET Stage = 2, BottleId = NULL WHERE Id = 3')
            check([3, 1], [1])
            with db:
                db.execute('UPDATE Bottles SET Listed = 0 WHERE Id = 1')
            check([3], [])
            with db:
                db.execute('UPDATE Bottles SET Listed = 0 WHERE Id = 3')
            check([], [])

            # 100 public bottles, 50 articles all linked to the same bottle.
            with db:
                db.executemany("""
                    INSERT INTO Bottles (Id, Name, Kind, Notes, Photo, MakerId, Listed, Revision,
                        English, Process, Nose, Palate, Finish, Pairing, Abv, Volume)
                    SELECT ?, Name, Kind, Notes, Photo, 1, 1, Revision,
                        English, Process, Nose, Palate, Finish, Pairing, Abv, Volume
                    FROM Bottles WHERE Id = 1
                """, [(i,) for i in range(101, 201)])
                db.executemany("""
                    INSERT INTO Stories (Id, Title, Summary, Body, Photo, TopicId, BottleId,
                        Stage, PublishedUtc, Revision)
                    SELECT ?, Title, Summary, Body, Photo, TopicId, 101, Stage, PublishedUtc, Revision
                    FROM Stories WHERE Id = 1
                """, [(i,) for i in range(101, 151)])
            check(list(range(101, 201)), list(range(150, 100, -1)))

    for path, expected in expected_sql.items():
        commands = sql_by_request(log, path)
        assert list(map(len, commands.values())) == expected, path
        for statements in commands.values():
            assert '"Makers"' in statements[0] and 'JOIN' not in statements[0]
            if len(statements) == 1:
                continue
            _, cards_sql, stories_sql = statements
            assert '"Stories"' not in cards_sql and '"Process"' not in cards_sql
            assert cards_sql.split('FROM', 1)[0].count(',') == 8
            assert '"Topics"' in stories_sql and '"BottleId"' in stories_sql
            assert stories_sql.split('FROM', 1)[0].count(',') == 1 and '"Body"' not in stories_sql
            for sql in (cards_sql, stories_sql):
                assert '"MakerId" = @' in sql and 'ORDER BY' in sql and 'CROSS JOIN' not in sql
    print('PASS: maker DTO, visibility, 100 bottles + 50 stories without duplicates, 3 SQL on 200 / 1 on 404')


def bottle_detail_flow(folder):
    folder.mkdir()
    (folder / 'wwwroot').symlink_to(ROOT / 'wwwroot', target_is_directory=True)
    log = folder / 'commands.jsonl'
    bottle_fields = ('id', 'name', 'english', 'kind', 'notes', 'photo', 'label', 'imageId',
                     'abv', 'volume', 'process', 'nose', 'palate', 'finish', 'pairing')
    maker_fields = ('id', 'name', 'region', 'photo', 'imageId')
    with log.open('w') as output, server(folder, demo=False, sql_log=output):
        bottles = api('bottles')
        makers = {m['id']: m for m in api('makers')}
        cards = {b['id']: b for b in api('bottles/search?pageSize=100')['items']}
        for bottle in bottles:
            maker = makers[bottle['makerId']]
            # Compare against the original Vue rule, preserving the legacy order within each group.
            others = [b for b in bottles if b['id'] != bottle['id']]
            others.sort(key=lambda b: b['kind'] != bottle['kind'])
            detail = api(f'bottles/{bottle["id"]}/detail')
            assert detail == {
                'bottle': {key: bottle[key] for key in bottle_fields},
                'maker': {key: maker[key] for key in maker_fields},
                'recommendations': [cards[b['id']] for b in others[:3]]
            }, detail

        request('/api/bottles/9999/detail', status=404)
        with closing(sqlite3.connect(folder / 'App_Data/journal.db')) as db:
            for maker_up, bottle_up in [(1, 0), (0, 1), (0, 0), (1, 1)]:
                with db:
                    db.execute('UPDATE Makers SET Listed = ? WHERE Id = 3', (maker_up,))
                    db.execute('UPDATE Bottles SET Listed = ? WHERE Id = 5', (bottle_up,))
                request('/api/bottles/5/detail', status=200 if maker_up and bottle_up else 404)

            def check(expected):
                detail = api('bottles/5/detail')
                assert [b['id'] for b in detail['recommendations']] == expected, detail

            with db:
                db.execute("UPDATE Bottles SET ImageId = 'uploaded' WHERE Id IN (3, 8)")
            check([3, 10, 1])
            with db:
                db.execute('UPDATE Makers SET Listed = 0 WHERE Id = 1')
                db.execute('UPDATE Bottles SET Listed = 0 WHERE Id = 10')
            check([8, 6, 7])
            with db:
                db.execute('UPDATE Bottles SET Listed = 0 WHERE Id NOT IN (5, 6)')
            check([6])
            with db:
                db.execute('UPDATE Bottles SET Listed = 0 WHERE Id = 6')
            check([])

    for bottle in bottles:
        commands = sql_by_request(log, f'/api/bottles/{bottle["id"]}/detail')
        expected_counts = [1] * 3 + [2] * 6 if bottle['id'] == 5 else [2]
        assert sorted(map(len, commands.values())) == expected_counts, commands
        for statements in commands.values():
            main = statements[0]
            assert 'INNER JOIN' in main and '"Region"' in main and '"Process"' in main
            assert '"History"' not in main and '"Revision"' not in main
            if len(statements) == 2:
                cards_sql = statements[1]
                assert 'ORDER BY' in cards_sql and 'LIMIT' in cards_sql and '<>' in cards_sql
                assert 'INNER JOIN' in cards_sql and '"Process"' not in cards_sql
                assert cards_sql.split('FROM', 1)[0].count(',') == 8
    missing = sql_by_request(log, '/api/bottles/9999/detail')
    assert list(map(len, missing.values())) == [1]
    print('PASS: bottle details, maker summaries, recommendation order and fallback, 2 SQL on 200 / 1 on 404')


def bottle_search_flow(folder):
    folder.mkdir()
    (folder / 'wwwroot').symlink_to(ROOT / 'wwwroot', target_is_directory=True)
    log = folder / 'commands.jsonl'
    successes = 0

    def search(**params):
        nonlocal successes
        result = api('bottles/search?' + urllib.parse.urlencode(params))
        successes += 1
        return result

    def ids(**params):
        return [item['id'] for item in search(**params)['items']]

    with log.open('w') as output, server(folder, demo=False, sql_log=output):
        legacy = api('bottles')
        makers = {m['id']: m['name'] for m in api('makers')}
        fields = ('id', 'name', 'kind', 'abv', 'photo', 'label', 'imageId', 'makerId')
        cards = [{**{key: b[key] for key in fields}, 'makerName': makers[b['makerId']]}
                 for b in legacy]
        assert len(legacy) == 10 and 'process' in legacy[0]
        assert search() == dict(items=cards[:6], totalCount=10, page=1, pageSize=6, totalPages=2)
        assert search(page=2)['items'] == cards[6:]
        assert search(page=3) == dict(items=[], totalCount=10, page=3, pageSize=6, totalPages=2)
        assert search(q='  ', kind='', sort='', pageSize=100)['items'] == cards
        assert search(kind='不存在') == dict(items=[], totalCount=0, page=1, pageSize=6, totalPages=0)

        # Include matches outside the first page and fields absent from the card DTO.
        for term, expected in [
            ('潮汐', [1]), ('威士忌', [5, 10, 1, 3]), ('  fiRST TidE  ', [1]),
            ('烤吐司', [3]), ('紫羅蘭', [6]), ('溫潤堅果', [1]), ('薄荷涼感', [4]),
            ('初填橡木桶', [1]), ('潮嶼蒸餾所', [1, 3]), ('茶園坡地', [2, 4]),
            ('初桶 威士忌', [1]), ('焦糖布丁', []), ('%', [7]), ('_', [])
        ]:
            assert ids(q=term) == expected, term
        assert ids(q='桶', kind='琴酒') == []
        assert ids(kind='威士') == []
        assert search(q='桶', kind='威士忌', sort='desc', page=2, pageSize=3) == dict(
            items=[next(c for c in cards if c['id'] == 1)], totalCount=4, page=2, pageSize=3, totalPages=2)

        # Python's stable sort mirrors the existing UI when alcohol levels tie.
        for sort in ('asc', 'desc'):
            expected = sorted(cards, key=lambda b: b['abv'], reverse=sort == 'desc')
            actual = [item for page in range(1, 11)
                      for item in search(sort=sort, page=page, pageSize=1)['items']]
            assert actual == expected, sort

        with closing(sqlite3.connect(folder / 'App_Data/journal.db')) as db:
            with db:
                db.execute("UPDATE Bottles SET Kind = '收藏', Process = ? WHERE Id = 1", ("Oak &+#_%'",))
                db.execute("UPDATE Bottles SET Kind = '全部' WHERE Id = 2")
                db.execute("UPDATE Bottles SET Abv = 40, Label = NULL, ImageId = NULL")
                db.execute("UPDATE Bottles SET Label = 1 WHERE Id = 9")
                db.execute("UPDATE Bottles SET ImageId = 'test-image' WHERE Id = 10")
            assert ids(kind='收藏', q="&+#_%'") == [1] and ids(kind='全部') == [2]
            for sort in ('', 'asc', 'desc'):
                assert ids(sort=sort, pageSize=3) == [10, 9, 1]
                assert ids(sort=sort, pageSize=3, page=2) == [2, 3, 4]
            for maker_up, bottle_up in [(1, 1), (1, 0), (0, 0), (0, 1), (1, 1)]:
                with db:
                    db.execute('UPDATE Makers SET Listed = ? WHERE Id = 1', (maker_up,))
                    db.execute('UPDATE Bottles SET Listed = ? WHERE Id = 1', (bottle_up,))
                result = search(q='潮汐')
                visible = bool(maker_up and bottle_up)
                assert result['totalCount'] == result['totalPages'] == int(visible)
                assert [b['id'] for b in result['items']] == ([1] if visible else [])
                assert any(b['id'] == 1 for b in api('bottles')) == visible

        invalid = ['page=0', 'page=-1', 'page=x', 'pageSize=0', 'pageSize=-1', 'pageSize=101',
                   'pageSize=1.5', 'sort=invalid', 'page=2147483648', 'page=2147483647&pageSize=100']
        for params in invalid:
            request('/api/bottles/search?' + params, status=400)
        print(f'PASS: bottle search {successes} valid, {len(invalid)} invalid, DTO, filters, ties and visibility')

    verify_bottle_sql(sql_by_request(log, '/api/bottles/search'), successes)


def verify_bottle_sql(commands, successes):
    assert len(commands) == successes, len(commands)
    for count, page in commands.values():
        assert 'COUNT(*)' in count and 'LIMIT' not in count and 'ORDER BY' not in count
        assert 'ORDER BY' in page and 'LIMIT' in page and 'OFFSET' in page
        for sql in (count, page):
            assert sql.count('"Makers"') == 1 and 'INNER JOIN' in sql
        projection = page.split('FROM', 1)[0]
        assert projection.count(',') == 8 and '"Process"' not in projection
        assert ('instr(' in count) == ('instr(' in page)
    assert any('instr(' in count and '"Process"' in page and '"Region"' in page
               and '"Kind" = @' in page and 'lower(@' in page and '"Abv" DESC' in page
               for count, page in commands.values())
    print('PASS: 2 SQL commands per successful search, filtered count and paged 9-column projection')


def bottle_kinds_flow(folder):
    folder.mkdir()
    (folder / 'wwwroot').symlink_to(ROOT / 'wwwroot', target_is_directory=True)
    log = folder / 'commands.jsonl'
    requests = 0

    def check(expected, suffix=''):
        nonlocal requests
        actual = api('bottles/kinds' + suffix)
        requests += 1
        assert actual == expected, (actual, expected)

    with log.open('w') as output, server(folder, demo=False, sql_log=output):
        kinds = ['啤酒', '威士忌', '清酒', '琴酒', '葡萄酒']
        check(kinds)
        check(kinds, '?q=missing&kind=missing&sort=desc&page=2&pageSize=1')

        with closing(sqlite3.connect(folder / 'App_Data/journal.db')) as db:
            # Two makers share a kind. Hiding one must not hide the other's bottle.
            with db:
                db.execute('UPDATE Bottles SET Listed = Id IN (1, 2, 5, 6)')
                db.execute("UPDATE Bottles SET Kind = '全部' WHERE Id = 2")
                db.execute("UPDATE Bottles SET Kind = '收藏' WHERE Id = 6")
            check(['全部', '威士忌', '收藏'])
            with db:
                db.execute('UPDATE Makers SET Listed = 0 WHERE Id = 3')
            check(['全部', '威士忌', '收藏'])
            with db:
                db.execute('UPDATE Bottles SET Listed = 0 WHERE Id = 1')
            check(['全部', '收藏'])
            with db:
                db.execute('UPDATE Makers SET Listed = 1 WHERE Id = 3')
            check(['全部', '威士忌', '收藏'])
            with db:
                db.execute('UPDATE Bottles SET Listed = 0')
            check([])

    commands = sql_by_request(log, '/api/bottles/kinds')
    assert len(commands) == requests, len(commands)
    for statements in commands.values():
        assert len(statements) == 1, statements
        sql = statements[0]
        assert re.search(r'SELECT DISTINCT "[^"]+"\."Kind"\s+FROM', sql), sql
        assert re.search(r'ORDER BY "[^"]+"\."Kind"', sql), sql
        assert 'LIMIT' not in sql and 'OFFSET' not in sql
    print(f'PASS: {requests} kind requests, public visibility, distinct names, ordering, one SQL each')


def bottle_ids_flow(folder):
    folder.mkdir()
    (folder / 'wwwroot').symlink_to(ROOT / 'wwwroot', target_is_directory=True)
    log = folder / 'commands.jsonl'
    path = '/api/bottles/by-ids'
    queries = 0

    def lookup(payload, status=200):
        nonlocal queries
        req = urllib.request.Request(BASE + path, data=json.dumps(payload).encode(),
                                     headers={'Content-Type': 'application/json'})
        try:
            with agent.open(req, timeout=8) as response:
                assert response.status == status, payload
                if payload['ids']:
                    queries += 1
                return json.load(response)
        except urllib.error.HTTPError as error:
            assert error.code == status, (payload, error.code, status)

    with log.open('w') as output, server(folder, demo=False, sql_log=output):
        cards = {b['id']: b for b in api('bottles/search?pageSize=100')['items']}
        assert lookup({'ids': [5, 1, 5, 9999]}) == [cards[1], cards[5]]
        assert lookup({'ids': [9999]}) == []
        assert lookup({'ids': [1, 5], 'q': ' 初填橡木桶 '}) == [cards[1]]
        assert lookup({'ids': [1, 5], 'q': '宜蘭'}) == [cards[5]]
        assert lookup({'ids': [5], 'q': '初填橡木桶'}) == []
        assert lookup({'ids': list(range(1, 101))}) == [cards[i] for i in sorted(cards)]
        assert lookup({'ids': [5] * 100}) == [cards[5]]
        assert lookup({'ids': []}) == []
        invalid = [{}, {'ids': None}, {'ids': '5'}, {'ids': [True]}, {'ids': ['5']},
                   {'ids': [1, 0]}, {'ids': [-1]}, {'ids': [1.5]}, {'ids': [2147483648]},
                   {'ids': [1] * 101}, {'ids': list(range(1, 102))}, {'ids': [1], 'q': []}]
        for payload in invalid:
            lookup(payload, status=400)
        with closing(sqlite3.connect(folder / 'App_Data/journal.db')) as db:
            for maker_up, bottle_up in [(1, 1), (1, 0), (0, 0), (0, 1), (1, 1)]:
                with db:
                    db.execute('UPDATE Makers SET Listed = ? WHERE Id = 3', (maker_up,))
                    db.execute('UPDATE Bottles SET Listed = ? WHERE Id = 5', (bottle_up,))
                expected = [cards[1], cards[5]] if maker_up and bottle_up else [cards[1]]
                assert lookup({'ids': [5, 1, 5]}) == expected

    commands = sql_by_request(log, path)
    assert len(commands) == queries, len(commands)
    for statements in commands.values():
        assert len(statements) == 1, statements
        sql = statements[0]
        assert 'INNER JOIN' in sql and sql.count('"Listed"') == 2, sql
        assert sql.split('FROM', 1)[0].count(',') == 8, sql
        assert 'ORDER BY' in sql and 'COUNT(' not in sql and 'LIMIT' not in sql
    assert any(' IN (' in sql and '@' in sql and '9999' not in sql for sql, in commands.values())
    assert any('instr(' in sql and '"Process"' in sql for sql, in commands.values())
    print(f'PASS: by-ids {queries} single-query batches, 1 empty and {len(invalid)} invalid without SQL')


def creation_key(page):
    return re.search('name="IdempotencyKey"[^>]*value="([^"]+)"', page)[1]


def topic_versions(page):
    version = re.search(r'name="listVersion" value="([^"]*)"', page)[1]
    revisions = dict(re.findall(r'name="id" value="(\d+)"\s*/?>\s*<input type="hidden" name="revision" value="(\d+)"', page))
    return version, revisions


def editor_flow():
    assert len(api('bottles')) == 10 and len(api('makers')) == 7
    assert api('bottles/5')['volume']==700 and api('makers/3')['english']=='MIST RIDGE'
    assert len(api('stories')) == 7
    assert all(s['topicId']==1 for s in api('stories?topic=1')) and api('stories?topic=1')
    assert api('stories?topic=9999') == []
    request('/api/stories?topic=invalid',status=400)
    for path in ['bottles/5','makers/3']:
        assert 'revision' not in api(path)
    request('/api/bottles/12345',status=404)
    request('/desk/login',{},400)
    def token(page):
        return re.search('name="__RequestVerificationToken"[^>]*value="([^"]+)"', page)[1]
    desk=request('/desk/login',{'__RequestVerificationToken':token(request('/desk'))})
    assert '內容管理' in desk and 'bootstrap.min.css' in desk
    csrf={'__RequestVerificationToken':token(request('/desk/edit'))}
    request('/desk/reorder',{**csrf,'ids':[3,2,1], 'listVersion':topic_versions(request('/desk/topics'))[0]})
    assert [t['id'] for t in api('topics')]==[3,2,1]
    request('/desk/reorder',{**csrf,'ids':[1,1,2], 'listVersion':topic_versions(request('/desk/topics'))[0]},409)
    assert [t['id'] for t in api('topics')]==[3,2,1]
    payload=dict(csrf,IdempotencyKey=creation_key(request('/desk/edit')),Title='測試甲',Summary='摘要',Body='## 小標\n測試內文',Photo=7,
                 TopicId=1,BottleId=5,actionType='draft')
    assert '/desk/edit/8' in request('/desk/save',payload)
    request('/api/stories/8',status=404)
    payload.update(Id=8,Revision=1,actionType='schedule',Schedule='2020-01-01T10:00')
    assert 'validation-summary-errors' in request('/desk/save',payload)
    payload['Schedule']=(datetime.now(timezone.utc)+timedelta(hours=8,seconds=4)).strftime('%Y-%m-%dT%H:%M:%S')
    request('/desk/save',payload)
    request('/api/stories/8',status=404)
    for _ in range(15):
        if len(api('stories'))==8:
            break
        time.sleep(1)
    story=api('stories/8')
    assert story['bottle']['id']==5 and story['title']=='測試甲'
    payload.update(Title='舊版',Revision=2,actionType='publish')
    request('/desk/save',payload)
    assert api('stories/8')==story
    payload.update(Title='更新',Revision=3)
    request('/desk/save',payload)
    assert api('stories/8')['title']=='更新' and api('stories/8')['publishedUtc']==story['publishedUtc']
    topic=dict(csrf,id=1,name='測試分類',revision=topic_versions(request('/desk/topics'))[1]['1'])
    request('/desk/topic',topic)
    request('/api/stories/8',status=404)
    request('/desk/topic',dict(topic,active='true',revision=topic_versions(request('/desk/topics'))[1]['1']))
    assert api('stories/8')['title']=='更新'
    request('/desk/withdraw',dict(csrf,id=8,revision=4))
    request('/api/stories/8',status=404)
    print('PASS: CSRF, catalog, reorder, draft, schedule, stale edit, publish, hide/restore, withdraw')


def catalog_flow():
    import uuid
    def token(path):
        page=request(path)
        val=re.search('name="__RequestVerificationToken"[^>]*value="([^"]+)"',page)[1]
        return {'__RequestVerificationToken':val}
    def upload(path, values, name, image):
        boundary=uuid.uuid4().hex
        parts=[f'--{boundary}\r\nContent-Disposition: form-data; name="{k}"\r\n\r\n{v}\r\n'.encode() for k,v in values.items()]
        parts.append(f'--{boundary}\r\nContent-Disposition: form-data; name="Upload"; filename="{name}"\r\nContent-Type: image/png\r\n\r\n'.encode())
        parts.extend([image,f'\r\n--{boundary}--\r\n'.encode()])
        req=urllib.request.Request(BASE+path,data=b''.join(parts),
              headers={'Content-Type':'multipart/form-data; boundary='+boundary})
        with agent.open(req,timeout=15) as r:
            text = r.read().decode()
            return text if path.startswith('/api/') else html.unescape(text)
    def check_photo(key):
        with agent.open(BASE+'/media/'+key,timeout=5) as r:
            assert r.headers.get_content_type()=='image/jpeg'
            assert r.read().startswith(b'\xff\xd8')
    assert '示範編輯' in request('/desk/bottles')
    request('/desk/login',token('/desk/login'))
    assert '酒廠管理' in request('/desk/makers')
    csrf=token('/desk/makers/edit')
    maker=dict(csrf,IdempotencyKey=creation_key(request('/desk/makers/edit')),Name='山城酒廠',Description='測試介紹',Region='山城',Listed='true')
    image=(ROOT/'wwwroot/images/journal.jpg').read_bytes()
    for filename,data in [('bad.png',b'not a png'),('bad.svg',image),('bad.png',image),('big.jpg',bytes(5242881))]:
        assert 'validation-summary-errors' in upload('/desk/makers/save',maker,filename,data)
    assert len(api('makers'))==7
    assert '山城酒廠' in upload('/desk/makers/save',maker,'cover.jpg',image)
    m=api('makers/8')
    assert m['name']=='山城酒廠'
    check_photo(m['imageId'])
    maker.update(Id=8,Revision=1,Name='山城新酒廠')
    request('/desk/makers/save',maker)
    assert api('makers/8')['name']=='山城新酒廠'
    assert '山城新酒廠' in request('/desk/makers/edit/8')
    product=dict(csrf,IdempotencyKey=creation_key(request('/desk/bottles/edit')),Name='測試酒',Kind='清酒',Volume=720,Abv='12.5',Description='介紹',MakerId=8,Listed='false')
    assert 'validation-summary-errors' in request('/desk/bottles/save',dict(product,MakerId=9999))
    assert '測試酒' in upload('/desk/bottles/save',product,'bottle.png',(ROOT/'wwwroot/images/bottles.png').read_bytes())
    request('/api/bottles/11',status=404)
    request('/bottles/11',status=404)
    assert '測試酒' in request('/desk/bottles/edit/11')
    def set_status(group,n,rev,listed):
        return request('/desk/'+group+'/listing',dict(csrf,id=n,revision=rev,listed=str(listed)))
    set_status('bottles',11,1,True)
    b=api('bottles/11')
    assert b['abv']==12.5 and b['makerId']==8
    check_photo(b['imageId'])
    product.update(Id=11,Revision=2,Listed='true',Name='新版酒名')
    upload('/desk/bottles/save',product,'new.jpg',image)
    updated=api('bottles/11')
    assert updated['name']=='新版酒名' and updated['imageId']!=b['imageId']
    request('/media/'+b['imageId'],status=404)
    set_status('bottles',11,1,False)
    assert api('bottles/11')==updated
    set_status('makers',8,2,False)
    for path in ['/api/makers/8','/makers/8','/api/bottles/11','/bottles/11',
                 '/media/'+m['imageId'],'/media/'+updated['imageId']]:
        request(path,status=404)
    assert len(api('bottles'))==10
    set_status('makers',8,3,True)
    assert api('bottles/11')==updated
    set_status('bottles',11,3,False)
    request('/media/'+updated['imageId'],status=404)
    set_status('makers',8,4,False)
    set_status('makers',8,5,True)
    request('/api/bottles/11',status=404)
    set_status('makers',3,0,False)
    assert re.search(r'value="5" data-visible="no"[^>]*>[^<]*酒廠已下架',request('/desk/edit/5'))
    assert api('stories/5')['bottle'] is None
    assert next(x for x in api('stories') if x['id']==5)['bottleId'] is None
    set_status('makers',3,1,True)
    assert 'value="5" data-visible="yes"' in request('/desk/edit/5')
    assert api('stories/5')['bottle']['id']==5
    request('/desk/makers/save',dict(maker,Revision=6,ResetImage=True))
    assert api('makers/8')['imageId'] is None
    request('/media/'+m['imageId'],status=404)
    print('PASS: editor authorization, new/edit, jpg/png upload and replacement, invalid images, listing, hidden media, story references')


def old_schema(seed, folder, version):
    """Build disposable V1/V2/V3/V4 fixtures entirely from the test's own seed."""
    (folder/'App_Data').mkdir(parents=True)
    (folder/'wwwroot').symlink_to(ROOT/'wwwroot',target_is_directory=True)
    target = folder/'App_Data/journal.db'
    with closing(sqlite3.connect(seed)) as source, closing(sqlite3.connect(target)) as db:
        source.backup(db)
        db.execute('ALTER TABLE Topics DROP COLUMN Revision')
        if version < 4:
            db.execute('DROP TABLE CreateReceipts')
        if version < 3:
            db.execute('DROP TABLE Images')
        fields = {'Makers': ['Listed','ImageId','Revision'],
                  'Bottles': ['Listed','ImageId','Revision']}
        if version >= 3:
            fields = {}
        if version == 1:
            db.executescript("""
                DELETE FROM Stories WHERE Id > 4;
                DELETE FROM Bottles WHERE Id > 4;
                DELETE FROM Makers WHERE Id > 2;
                UPDATE sqlite_sequence SET seq=4 WHERE name='Stories';
            """)
            fields['Makers'] += ['English','Heading','History','Technique','Ingredient']
            fields['Bottles'] += ['English','Process','Nose','Palate','Finish','Pairing','Label','Abv','Volume']
        for table, columns in fields.items():
            for column in columns:
                db.execute(f'ALTER TABLE {table} DROP COLUMN "{column}"')
        db.execute(f'PRAGMA user_version={version}')
        db.execute("UPDATE Stories SET Title='保留自訂標題' WHERE Id=1")
        db.commit()
        original = {}
        for table in ['Stories','Topics','Makers','Bottles']:
            columns = ','.join('"'+r[1]+'"' for r in db.execute(f'PRAGMA table_info({table})'))
            query = f'SELECT {columns} FROM {table} ORDER BY Id'
            original[query] = db.execute(query).fetchall()
    with server(folder):
        assert len(api('stories')) == 7 and len(api('makers')) == 7 and len(api('bottles')) == 10
        assert api('stories/1')['title'] == '保留自訂標題'
    with closing(sqlite3.connect(target)) as db:
        assert db.execute('PRAGMA user_version').fetchone() == (5,)
        assert db.execute('SELECT DISTINCT Revision FROM Topics').fetchall() == [(0,)]
        assert db.execute('SELECT count(*) FROM CreateReceipts').fetchone() == (0,)
        assert not db.execute('PRAGMA foreign_key_check').fetchall()
        for query, rows in original.items():
            assert db.execute(query).fetchmany(len(rows)) == rows, query
    print(f'PASS: generated V{version} to V5 migration preserved original records')


def future_schema(seed, folder):
    """A newer file must be refused even before EnsureCreated or the first Topics read."""
    (folder/'App_Data').mkdir(parents=True)
    (folder/'wwwroot').symlink_to(ROOT/'wwwroot', target_is_directory=True)
    path = folder/'App_Data/journal.db'
    for populated in (False, True):
        with closing(sqlite3.connect(path)) as db:
            if populated:
                with closing(sqlite3.connect(seed)) as source:
                    source.backup(db)
                db.execute('ALTER TABLE Topics RENAME TO FutureTopics')
            db.execute('PRAGMA user_version=6')
            db.commit()
            before = list(db.iterdump())
        contents = path.read_bytes()
        run = subprocess.run([str(LOCAL) if LOCAL.exists() else 'dotnet', str(DLL),
                              '--contentRoot', str(folder)], cwd=folder, timeout=15,
                             env={**os.environ, 'ISLE_DEMO':'0', 'ISLE_PORT':str(HOST[1]),
                                  'Logging__LogLevel__Default':'Critical'},
                             capture_output=True, text=True)
        assert run.returncode == 1 and '資料庫版本 V6' in run.stdout+run.stderr, run.returncode
        assert path.read_bytes() == contents
        with closing(sqlite3.connect(path.as_uri()+'?mode=ro', uri=True)) as db:
            assert db.execute('PRAGMA user_version').fetchone() == (6,)
            assert list(db.iterdump()) == before
    print('PASS unsupported V6 stopped before table creation or reads, database unchanged')


def main():
    if not __debug__:
        raise RuntimeError('Tests require Python assertions enabled')
    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp)
        home_flow(folder / 'home')
        story_detail_flow(folder / 'story-detail')
        maker_detail_flow(folder / 'maker-detail')
        bottle_detail_flow(folder / 'bottle-detail')
        bottle_search_flow(folder / 'bottle-search')
        bottle_kinds_flow(folder / 'bottle-kinds')
        bottle_ids_flow(folder / 'bottle-ids')
        fresh = folder/'fresh'
        fresh.mkdir()
        (fresh/'wwwroot').symlink_to(ROOT/'wwwroot',target_is_directory=True)
        with server(fresh, demo=False):
            assert '編輯功能已關閉' in request('/desk')
            assert 'bootstrap.min.css' in request('/desk/login')
            assert 'Bootstrap' in request('/app/bootstrap/bootstrap.min.css')
            assert len(api('makers')) == 7
        print('PASS: demo disabled and Bootstrap available')
        seed = fresh/'App_Data/journal.db'
        future_schema(seed, folder/'future')
        old_schema(seed, folder/'v1', 1)
        old_schema(seed, folder/'v3', 3)
        old_schema(seed, folder/'v4', 4)
        latest = folder/'v2'
        old_schema(seed, latest, 2)
        with server(latest):
            catalog_flow()
        with server(latest):
            assert api('makers/8')['name']=='山城新酒廠'
            request('/api/bottles/11',status=404)
            assert len(api('makers'))==8
        print('PASS: restart preserved listing and edits')
        with server(fresh):
            editor_flow()
        assert any(c.name == 'isle.editor' for c in cookies)
        with server(fresh, demo=False, keep_session=True):
            for path in ['/desk','/desk/bottles','/desk/makers']:
                assert '編輯功能已關閉' in request(path)
        print('PASS: previous editor cookie rejected when demo is off')


if __name__ == '__main__':
    main()
