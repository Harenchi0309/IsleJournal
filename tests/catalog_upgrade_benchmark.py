"""Rehearse a proposed V5 in disposable V4 databases. No production migration."""
import sqlite3
from contextlib import closing
from pathlib import Path
from statistics import median
from tempfile import TemporaryDirectory
from time import perf_counter
from urllib.parse import urlencode

import local_flow as flow
from catalog_benchmark import ORDER, explain, populate


INDEXES = {
    'bench_kind': f'CREATE INDEX bench_kind ON Bottles(Kind, {ORDER}, MakerId) WHERE Listed',
    'bench_order': f'CREATE INDEX bench_order ON Bottles({ORDER}, MakerId) WHERE Listed',
}


def version(db):
    return db.execute('PRAGMA user_version').fetchone()[0]


def upgrade(db):
    with db:
        db.execute('BEGIN IMMEDIATE')
        if version(db) == 5:
            return False
        if version(db) != 4:
            raise ValueError('Expected a V4 fixture')
        for sql in INDEXES.values():
            db.execute(sql)
        db.execute('PRAGMA user_version = 5')
    return True


def check(db):
    assert version(db) == 5
    for name, sql in INDEXES.items():
        assert db.execute('SELECT sql FROM sqlite_master WHERE name=?', (name,)).fetchone() == (sql,)
    assert db.execute('PRAGMA integrity_check').fetchall() == [('ok',)]
    assert not db.execute('PRAGMA foreign_key_check').fetchall()


def rehearse(path, backup):
    with closing(sqlite3.connect(path)) as db, closing(sqlite3.connect(backup)) as old:
        assert version(db) == 4
        db.backup(old)
        with closing(sqlite3.connect(':memory:')) as broken:
            old.backup(broken)
            # A conflicting second name must undo the first CREATE INDEX too.
            broken.execute('CREATE INDEX bench_order ON Bottles(Name)')
            try:
                upgrade(broken)
            except sqlite3.OperationalError as exc:
                assert 'bench_order already exists' in str(exc)
            else:
                raise AssertionError('Expected an index collision')
            assert version(broken) == 4
            assert not broken.execute("SELECT 1 FROM sqlite_master WHERE name='bench_kind'").fetchall()
            assert broken.execute('PRAGMA integrity_check').fetchone() == ('ok',)
        start = perf_counter()
        assert upgrade(db)
        print('V4 -> V5 transaction ms', round((perf_counter() - start) * 1000, 2))
    with closing(sqlite3.connect(path)) as db, closing(sqlite3.connect(backup)) as old:
        schema = db.execute('PRAGMA schema_version').fetchone()
        assert not upgrade(db)
        assert db.execute('PRAGMA schema_version').fetchone() == schema
        check(db)
        for table in ['Bottles', 'Makers', 'Images', 'Topics', 'Stories']:
            sql = f'SELECT * FROM {table} ORDER BY Id'
            assert all(a == b for a, b in zip(db.execute(sql), old.execute(sql), strict=True))
    print('PASS: rollback, reopen, idempotence, unchanged data, integrity and foreign keys')


def measure(folder, stage, baseline):
    log = folder / (stage + '.jsonl')
    with log.open('w') as output, flow.server(folder, demo=False, sql_log=output), \
            closing(sqlite3.connect(folder / 'App_Data/journal.db')) as db:
        assert f'V{version(db)}' == stage
        for direction in ('asc', 'desc'):
            for name, filters, count in [('first', {}, 100000), ('deep', {'page': 15001}, 100000),
                                         ('gin', {'kind': '琴酒'}, 30000)]:
                params = dict(filters, sort=direction)
                path = 'bottles/search?' + urlencode(params)
                result = flow.api(path)
                assert result['totalCount'] == count and result['pageSize'] == 6
                assert result['page'] == params.get('page', 1)
                assert baseline.setdefault(path, result) == result
                offset = (result['page'] - 1) * 6
                expected = db.execute(f"""
                    SELECT Id FROM Bottles WHERE Listed AND (? IS NULL OR Kind = ?)
                    ORDER BY Abv {direction}, {ORDER} LIMIT 6 OFFSET ?
                """, (params.get('kind'), params.get('kind'), offset)).fetchall()
                assert len(expected) == 6 and expected == [(b['id'],) for b in result['items']]
                samples = []
                for _ in range(7):
                    start = perf_counter()
                    actual = flow.api(path)
                    samples.append((perf_counter() - start) * 1000)
                    assert actual == result
                print(stage, direction, name, 'median ms', round(median(samples), 2))
                requests = flow.sql_by_request(log, '/api/bottles/search')
                explain(db, list(requests.values())[-1], params, result)


def run(root):
    folder = root / 'seed'
    folder.mkdir()
    (folder / 'wwwroot').symlink_to(flow.ROOT / 'wwwroot', target_is_directory=True)
    path = folder / 'App_Data/journal.db'
    with flow.server(folder, demo=False):
        pass
    for v in (1, 2):
        legacy = root / f'legacy{v}'
        flow.old_schema(path, legacy, v)
        rehearse(legacy / 'App_Data/journal.db', legacy / 'before.db')
    with closing(sqlite3.connect(path)) as db:
        populate(db)
    baseline = {}
    measure(folder, 'V4', baseline)
    rehearse(path, folder / 'before.db')
    measure(folder, 'V5', baseline)
    with closing(sqlite3.connect(path)) as db:
        check(db)
    print('PASS: identical API results across migration and restart')


if __name__ == '__main__':
    if not __debug__:
        raise RuntimeError('Run with assertions enabled')
    with TemporaryDirectory() as tmp:
        run(Path(tmp))
