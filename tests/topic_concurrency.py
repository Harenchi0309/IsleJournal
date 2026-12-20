"""Two editor sessions against a disposable SQLite database and the Release server."""
import html
import sqlite3
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Barrier

import local_flow as flow
from http_db_errors import Editor


def race(editors, route, forms):
    start = Barrier(2, timeout=10)

    def send(i):
        start.wait()
        return editors[i].send(route, forms[i])[0]

    with ThreadPoolExecutor(max_workers=2) as pool:
        return list(pool.map(send, range(2)))


def run(folder):
    (folder/'wwwroot').symlink_to(flow.ROOT/'wwwroot', target_is_directory=True)
    log = folder/'server.log'
    with log.open('w') as output, flow.server(folder, sql_log=output), \
            closing(sqlite3.connect(folder/'App_Data/journal.db')) as db:
        def rows():
            return db.execute('SELECT Id,Position,Revision,Active,Name FROM Topics ORDER BY Position,Id').fetchall()

        def visible():
            return sum(s['topicId'] == 1 for s in flow.api('stories'))

        def order():
            result = rows()
            assert [r[1] for r in result] == list(range(1, len(result)+1))
            return [r[0] for r in result]

        a, b = Editor(), Editor()
        version, revisions = a.topic_versions()
        assert b.topic_versions() == (version, revisions)
        assert visible() == 3
        edit = dict(id=1, name=rows()[0][4], revision=revisions['1'])
        assert a.send('/desk/topic', edit)[0] == 302
        disabled = rows()
        stale = dict(edit, name='舊頁改名', active='true')
        code, _, body = b.send('/desk/topic', stale)
        assert code == 409 and '舊頁改名' in html.unescape(body)
        assert rows() == disabled and visible() == 0
        # Even a row that would stay at position 1 must be checked.
        assert b.send('/desk/reorder', dict(ids=[1, 3, 2], listVersion=version))[0] == 409
        assert rows() == disabled
        print('PASS stale edit rejected, public articles 3 -> 0 -> 0, unchanged row checked')

        version, revisions = b.topic_versions()
        assert a.send('/desk/reorder', dict(ids=[3, 2, 1], listVersion=version))[0] == 302
        before = rows()
        assert b.send('/desk/topic', dict(stale, position=1, revision=revisions['1']))[0] == 409
        assert rows() == before and order() == [3, 2, 1]
        version, revisions = b.topic_versions()
        assert b.send('/desk/topic', dict(stale, position=1, revision=revisions['1']))[0] == 302
        assert order() == [3, 2, 1] and visible() == 3
        assert b.send('/desk/topic', dict(id=1, name='缺少版本'))[0] == 409
        print('PASS stale position ignored, explicit fresh edit restores visibility')

        version, revisions = a.topic_versions()
        assert b.topic_versions() == (version, revisions)
        forms = [dict(ids=ids, listVersion=version) for ids in ([2, 3, 1], [3, 1, 2])]
        codes = race([a, b], '/desk/reorder', forms)
        assert sorted(codes) == [302, 409], codes
        assert order() == forms[codes.index(302)]['ids']
        print('PASS simultaneous orders', codes, order())

        version, revisions = a.topic_versions()
        edits = [dict(id=1, revision=revisions['1'], name=name, active='true') for name in ('甲', '乙')]
        codes = race([a, b], '/desk/topic', edits)
        assert sorted(codes) == [302, 409], codes
        row = next(r for r in rows() if r[0] == 1)
        assert row[2] == int(revisions['1'])+1 and row[4] == edits[codes.index(302)]['name']
        print('PASS simultaneous edits', codes, 'revision increased once')

        version, _ = b.topic_versions()
        old = order()
        additions = [dict(name=name, active='true', position=1) for name in ('新增甲', '新增乙')]
        assert race([a, b], '/desk/topic', additions) == [302, 302]
        assert order()[:3] == old and len(order()) == 5
        before = rows()
        code, _, body = b.send('/desk/reorder', dict(ids=old[::-1], listVersion=version))
        assert code == 409 and '未儲存的分類編號順序' in html.unescape(body)
        assert rows() == before
        print('PASS concurrent append, stale membership rejected')

        # Fail the second UPDATE regardless of which topic EF saves first.
        db.executescript("""
            CREATE TABLE Counter(n INTEGER);
            INSERT INTO Counter VALUES(0);
            CREATE TRIGGER interrupt_order BEFORE UPDATE OF Position ON Topics BEGIN
                UPDATE Counter SET n=n+1;
                SELECT RAISE(ABORT, 'stop second update') WHERE (SELECT n FROM Counter)=2;
            END;
        """)
        request = dict(ids=order()[::-1], listVersion=a.topic_versions()[0])
        code, _, body = a.send('/desk/reorder', request)
        assert code == 200 and '儲存失敗' in html.unescape(body)
        assert rows() == before and db.execute('SELECT n FROM Counter').fetchone() == (0,)
        db.execute('DROP TRIGGER interrupt_order')
        assert a.send('/desk/reorder', request)[0] == 302 and order() == request['ids']
        print('PASS interrupted order rolled back positions and revisions, retry saved all rows')

    sql = log.read_text()
    assert 'stop second update' in sql
    for route in ('/desk/topic', '/desk/reorder'):
        commands = flow.sql_by_request(log, route)
        updates = [cmd for group in commands.values() for cmd in group if 'UPDATE "Topics"' in cmd]
        assert updates and all('"Revision" =' in cmd.partition('WHERE')[2] for cmd in updates)
    print('PASS EF Core checked Revision in both SQL UPDATE paths')


if __name__ == '__main__':
    if not __debug__:
        raise RuntimeError('Enable Python assertions')
    with TemporaryDirectory(prefix='isle-topics-') as tmp:
        run(Path(tmp))
