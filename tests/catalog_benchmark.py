"""Manual experiment. Run after a Release build with python3 -B tests/catalog_benchmark.py."""
import re
import sqlite3
import tempfile
from contextlib import closing
from pathlib import Path
from statistics import median
from time import perf_counter
from urllib.parse import urlencode

import local_flow as flow


CASES = [
    ('first', {}, 100000),
    ('deep', {'page': 15001}, 100000),
    ('kind', {'kind': '琴酒'}, 30000),
    ('keyword', {'q': '實驗批次'}, 100),
]
ORDER = '(ImageId IS NOT NULL) DESC, (Label IS NOT NULL) DESC, Id'


def populate(db):
    # Keep the seed rows and their story references. Add 9,999 copies of each.
    with db:
        db.execute("""
            WITH RECURSIVE copies(n) AS (
                SELECT 1 UNION ALL SELECT n + 1 FROM copies WHERE n < 9999
            )
            INSERT INTO Bottles (Id, Name, Kind, Notes, Photo, MakerId, Listed, Revision,
                English, Process, Nose, Palate, Finish, Pairing, Abv, Volume, Label)
            SELECT Id + 10*n, Name || ' ' || n ||
                CASE WHEN Id = 1 AND n % 100 = 1 THEN ' 實驗批次' ELSE '' END,
                Kind, Notes, Photo, MakerId, Listed, Revision, English, Process,
                Nose, Palate, Finish, Pairing, Abv, Volume, Label
            FROM copies CROSS JOIN Bottles WHERE Id BETWEEN 1 AND 10
        """)
    assert db.execute('SELECT COUNT(*) FROM Bottles').fetchone()[0] == 100000


def explain(db, commands, params, result):
    # Replay EF's parameterized SELECTs and verify bindings against the API.
    assert len(commands) == 2
    for sql, expected in zip(commands, [[result['totalCount']], [b['id'] for b in result['items']]]):
        args = {'term': params.get('q'), 'kind': params.get('kind')}
        if 'LIMIT' in sql:
            limit, offset = re.search(r'LIMIT @(\w+) OFFSET @(\w+)', sql).groups()
            args[limit] = result['pageSize']
            args[offset] = (result['page'] - 1) * result['pageSize']
        assert [row[0] for row in db.execute(sql, args)] == expected
        plan = db.execute('EXPLAIN QUERY PLAN ' + sql, args)
        print('  ', ' / '.join(row[3] for row in plan))


def run(folder, stage, indexes, baseline):
    (folder / 'wwwroot').symlink_to(flow.ROOT / 'wwwroot', target_is_directory=True)
    log = folder / 'sql.jsonl'
    with log.open('w') as output, flow.server(folder, demo=False, sql_log=output), \
            closing(sqlite3.connect(folder / 'App_Data/journal.db', cached_statements=0)) as db:
        populate(db)
        print('100,000 bottles, SQLite for plan replay', sqlite3.sqlite_version)
        for definition in indexes:
            db.execute('CREATE INDEX ' + definition)
        print(stage, 'DB MiB', round(db.execute('PRAGMA page_count').fetchone()[0] *
                                    db.execute('PRAGMA page_size').fetchone()[0] / 2**20, 2))
        for name, params, count in CASES:
            path = 'bottles/search?' + urlencode(params)
            result = flow.api(path)  # warm-up
            assert result['totalCount'] == count and len(result['items']) == 6
            assert result['page'] == params.get('page', 1)
            assert baseline.setdefault(name, result) == result
            samples = []
            for _ in range(5):
                start = perf_counter()
                actual = flow.api(path)
                samples.append((perf_counter() - start) * 1000)
                assert actual == result
            print(name, 'median ms', round(median(samples), 2), 'samples', [round(t, 1) for t in samples])
            requests = flow.sql_by_request(log, '/api/bottles/search')
            explain(db, list(requests.values())[-1], params, result)


if __name__ == '__main__':
    if not __debug__:
        raise RuntimeError('Run with assertions enabled')
    kind = f'bench_kind ON Bottles(Kind, {ORDER}) WHERE Listed'
    order = f'bench_order ON Bottles({ORDER}) WHERE Listed'
    stages = [
        ('baseline', []),
        ('name', ['bench_name ON Bottles(Name)']),
        ('kind and order', [kind]),
        ('two indexes', [kind, order]),
        ('two indexes with maker', [
            f'bench_kind ON Bottles(Kind, {ORDER}, MakerId) WHERE Listed',
            f'bench_order ON Bottles({ORDER}, MakerId) WHERE Listed',
        ]),
    ]
    baseline = {}
    for stage, indexes in stages:
        with tempfile.TemporaryDirectory() as tmp:
            run(Path(tmp), stage, indexes, baseline)
