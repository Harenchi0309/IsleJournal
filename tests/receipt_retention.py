"""Disposable retention experiment. No existing database or system clock is changed."""
import os
import sqlite3
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter

import local_flow as flow
from http_db_errors import Editor

DAY = 86400
NOW = 2_000_000_000  # synthetic UTC seconds
DELETE = """DELETE FROM CreateReceipts WHERE rowid IN (
    SELECT rowid FROM CreateReceipts WHERE CreatedUtc <= ?
    ORDER BY CreatedUtc, rowid LIMIT ?)"""


def purge(db, cutoff, batch=500):
    total = batches = 0
    while True:
        with db:
            count = db.execute(DELETE, (cutoff, batch)).rowcount
        if not count:
            return total, batches
        total += count
        batches += 1


def replay(db):
    editor = Editor()
    path = '/desk/save'
    # Simulated time applies to the receipt only. Use valid session and CSRF credentials.
    for policy in ('keep', 'delete', 'key-only'):
        form = dict(IdempotencyKey=editor.creation_key('/desk/edit'), Title='測試'+policy,
                    Body='內文', Summary='摘要', TopicId=1, Photo=1, actionType='draft')
        assert editor.send(path, form)[0] == 302
        original = editor.headers['X-Created-Id']
        key = form['IdempotencyKey'].replace('-', '').lower()
        with db:
            assert db.execute('UPDATE CreateReceipts SET CreatedUtc=? WHERE RequestKey=?',
                              (NOW-30*DAY, key)).rowcount == 1
        cutoff = NOW-30*DAY
        if policy == 'delete':
            with db:
                assert db.execute('DELETE FROM CreateReceipts WHERE RequestKey=? AND CreatedUtc<=?',
                                  (key, cutoff)).rowcount == 1
        elif policy == 'key-only':
            # Approximate a tombstone within the existing NOT NULL schema.
            with db:
                assert db.execute("""UPDATE CreateReceipts SET Fingerprint='', ResultId=0
                                   WHERE RequestKey=? AND CreatedUtc<=?""", (key, cutoff)).rowcount == 1
        status, _, _ = editor.send(path, form)
        result = editor.headers.get('X-Created-Id')
        count = db.execute('SELECT COUNT(*) FROM Stories WHERE Title=?', (form['Title'],)).fetchone()[0]
        print(policy, status, 'original', original, 'returned', result, 'stories', count)
        if policy == 'keep':
            assert (status, result, count) == (302, original, 1)
            assert editor.headers['Idempotency-Replayed'] == 'true'
        elif policy == 'delete':
            assert status == 302 and result and result != original and count == 2
        else:
            assert (status, result, count) == (409, None, 1)

    assert purge(db, cutoff)[0] == 2
    with db:
        for i, timestamp in enumerate((None, cutoff-1, cutoff, cutoff+1, NOW)):
            db.execute('INSERT INTO CreateReceipts VALUES (?,?,?,?,?,?)',
                       ('test', 'story', str(i), 'test', i+1, timestamp))
    db.execute('BEGIN')
    assert db.execute(DELETE, (cutoff, 500)).rowcount == 2
    db.rollback()
    assert purge(db, cutoff, 1) == (2, 2)
    assert purge(db, cutoff) == (0, 0)
    assert db.execute("SELECT RequestKey FROM CreateReceipts WHERE Editor='test' ORDER BY RequestKey").fetchall() == [
        ('0',), ('3',), ('4',)]
    print('PASS cutoff inclusive, unknown age retained, rollback, repeat cleanup')


def benchmark(folder, schema):
    with closing(sqlite3.connect(folder/'volume.db')) as db:
        db.execute(schema)
        with db:
            db.executemany('INSERT INTO CreateReceipts VALUES (?,?,?,?,?,?)',
                           (('Local demo', 'story', f'{i:032x}', f'{i:064x}', i+1, NOW-i*DAY//1000)
                            for i in range(100_000)))
        def pages(conn):
            return conn.execute('PRAGMA page_count').fetchone()[0] * conn.execute('PRAGMA page_size').fetchone()[0]
        print('100k bytes with timestamp', pages(db))
        for indexed in (False, True):
            if indexed:
                db.execute('CREATE INDEX expiry ON CreateReceipts(CreatedUtc)')
            print('plan', db.execute('EXPLAIN QUERY PLAN '+DELETE, (NOW-30*DAY, 500)).fetchall())
            for days in ((7, 30, 90) if indexed else (30,)):
                with closing(sqlite3.connect(folder/f'{indexed}-{days}.db')) as trial:
                    db.backup(trial)
                    start = perf_counter()
                    removed, batches = purge(trial, NOW-days*DAY)
                    elapsed = perf_counter()-start
                    remaining = trial.execute('SELECT COUNT(*) FROM CreateReceipts').fetchone()[0]
                    assert remaining == days*1000 and removed+remaining == 100_000
                    before = pages(trial)
                    trial.execute('VACUUM')
                    print('index', indexed, 'days', days, 'remaining', remaining, 'batches', batches,
                          'ms', round(elapsed*1000), 'bytes before/after vacuum', before, pages(trial))


def run(folder):
    (folder/'wwwroot').symlink_to(flow.ROOT/'wwwroot', target_is_directory=True)
    with (folder/'server.log').open('w') as log, flow.server(folder, sql_log=log), \
            closing(sqlite3.connect(folder/'App_Data/journal.db')) as db:
        db.execute('ALTER TABLE CreateReceipts ADD COLUMN CreatedUtc INTEGER')
        schema = db.execute("SELECT sql FROM sqlite_master WHERE type='table' AND name='CreateReceipts'").fetchone()[0]
        replay(db)
    benchmark(folder, schema)


if __name__ == '__main__':
    if not __debug__:
        raise RuntimeError('Enable Python assertions')
    os.environ.update(ASPNETCORE_ENVIRONMENT='Production', DOTNET_ENVIRONMENT='Production')
    with TemporaryDirectory(prefix='isle-retention-') as tmp:
        run(Path(tmp))
