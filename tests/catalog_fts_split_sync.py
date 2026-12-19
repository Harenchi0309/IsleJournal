"""Exercise split FTS5 maintenance on disposable copies of the 100k catalog."""
import sqlite3
from contextlib import closing
from pathlib import Path
from statistics import median
from tempfile import TemporaryDirectory
from time import perf_counter

import local_flow as flow
from catalog_benchmark import populate
from catalog_fts_split import ids, setup, split_sources, variants
from catalog_fts_sync import INSERT, EDIT, DELETE, RENAME


MOVE = 'UPDATE Bottles SET MakerId=2, Revision=Revision+1 WHERE Id=?'
OLD = '潮嶼蒸餾所'
NEW = '青岫釀造室'


def raw(db, index, term):
    sql = f'SELECT rowid FROM {index} WHERE {index} MATCH ?'
    return {r[0] for r in db.execute(sql, ('"' + term + '"',))}


def search(db, term):
    return ids(variants(db, db, term)['split'])


def verify_move(db, moved):
    # Every synthetic product ends its searchable text with the same process.
    for name, present in [(OLD, not moved), (NEW, moved)]:
        for phrase in (name, '測試製程甲 ' + name):
            assert (100001 in search(db, phrase)) == present, phrase
    assert raw(db, 'products', '同步改名酒') == {100001}


def rollback_move(db):
    with db:
        db.execute(INSERT, (100001,))
        db.execute(EDIT, (100001,))
    verify_move(db, False)
    db.execute(MOVE, (100001,))
    verify_move(db, True)
    db.rollback()
    verify_move(db, False)
    with db:
        db.execute(DELETE, (100001,))
    print('PASS: change maker, cross-field matches and rollback')


def compare_writes(joined, split):
    cases = [('insert', INSERT), ('edit', EDIT), ('move', MOVE), ('delete', DELETE)]
    samples = {label: [[], []] for label, _ in cases}
    batch = [(i,) for i in range(100001, 100101)]
    added = {i for i, in batch}
    for n in range(6):
        for label, sql in cases:
            for i in (n % 2, 1 - n % 2):
                db = (joined, split)[i]
                before = db.total_changes
                start = perf_counter()
                with db:
                    count = db.executemany(sql, batch).rowcount
                elapsed = (perf_counter() - start) * 1000
                assert count == len(batch)
                if label == 'move' and db is split:
                    # Only the base rows change, no FTS trigger writes.
                    assert db.total_changes - before == count
                if n:
                    samples[label][i].append(elapsed)
            assert raw(split, 'products', '同步新商品') == (added if label == 'insert' else set())
            edited = added if label in ('edit', 'move') else set()
            for term in ('同步改名酒', '測試製程甲'):
                assert raw(split, 'products', term) == edited
            if label in ('edit', 'move'):
                for maker, name in [(1, OLD), (2, NEW)]:
                    expected = {r[0] for r in split.execute('SELECT Id FROM Bottles WHERE MakerId=?', (maker,))}
                    assert search(split, name) == raw(joined, 'grams', name) == expected
                    assert search(split, '測試製程甲 ' + name) == added & expected
    for label, pair in samples.items():
        print(label, '100 rows median ms [joined, split]', [round(median(v), 3) for v in pair])


def rebuild(db, interrupt=False):
    start = perf_counter()
    with db:
        db.execute('BEGIN IMMEDIATE')
        for table, name, _, text, alias in split_sources():
            db.execute(f"INSERT INTO {name}({name}) VALUES('delete-all')")
            if interrupt and name == 'producers':
                raise InterruptedError('simulate failure before repopulating makers')
            db.execute(f'INSERT INTO {name}(rowid,body) SELECT {alias}.Id,{text} FROM {table} {alias}')
            db.execute(f"INSERT INTO {name}({name}) VALUES('integrity-check')")
    return (perf_counter() - start) * 1000


def verify_recovery(db):
    # Remove just one document per index without changing the underlying records.
    with db:
        for table, name, _, text, alias in split_sources():
            db.execute(f"""INSERT INTO {name}({name},rowid,body)
                           SELECT 'delete',{alias}.Id,{text} FROM {table} {alias} WHERE {alias}.Id=1""")
    assert 1 not in search(db, '潮汐・初桶') and not search(db, OLD)
    try:
        rebuild(db, interrupt=True)
    except InterruptedError:
        pass
    else:
        raise AssertionError('expected rebuild interruption')
    # Rollback restores the previous incomplete state in both indexes.
    assert 1 not in raw(db, 'products', '潮汐・初桶')
    assert not raw(db, 'producers', OLD) and raw(db, 'producers', NEW) == {2}
    print('PASS: missing documents reproduced and both indexes rolled back')
    print('full rebuild ms', round(rebuild(db), 2))
    assert 1 in raw(db, 'products', '潮汐・初桶') and raw(db, 'producers', OLD) == {1}
    for term in ['潮汐・初桶', OLD, '初填橡木桶 ' + OLD, '木桶 潮嶼', '橡木']:
        cases = variants(db, db, term)
        assert ids(cases['original']) == ids(cases['split']), term


def run(folder):
    (folder / 'wwwroot').symlink_to(flow.ROOT / 'wwwroot', target_is_directory=True)
    with flow.server(folder, demo=False):
        pass
    path = folder / 'split.db'
    with closing(sqlite3.connect(folder / 'App_Data/journal.db')) as joined, closing(sqlite3.connect(path)) as split:
        populate(joined)
        joined.backup(split)
        setup(joined, split)
        rollback_move(split)
        compare_writes(joined, split)
        verify_recovery(split)
    with closing(sqlite3.connect(path)) as db:
        db.execute('PRAGMA foreign_keys=ON')
        assert db.execute('SELECT COUNT(*) FROM products').fetchone() == (100000,)
        assert db.execute('SELECT COUNT(*) FROM producers').fetchone() == (7,)
        with db:
            db.execute(EDIT, (1,))
            db.execute(RENAME, ('重建後酒廠',))
        assert search(db, '測試製程甲 重建後酒廠') == {1}
        assert not raw(db, 'producers', OLD) and 1 not in raw(db, 'products', '潮汐・初桶')
        assert db.execute('PRAGMA integrity_check').fetchall() == [('ok',)]
        assert not db.execute('PRAGMA foreign_key_check').fetchall()
        print('PASS: reopened, product and maker triggers active, integrity and foreign keys')


if __name__ == '__main__':
    if not __debug__:
        raise RuntimeError('Run with assertions enabled')
    with TemporaryDirectory() as tmp:
        run(Path(tmp))
