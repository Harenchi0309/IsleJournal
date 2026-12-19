"""Manual SQLite write benchmark, using only temporary copies of the demo dataset."""
from contextlib import closing
from pathlib import Path
from random import Random
import sqlite3
from statistics import mean, median
from tempfile import TemporaryDirectory
from time import perf_counter

from catalog_benchmark import ORDER, populate
import local_flow as flow


def workloads(rows):
    insert = """INSERT INTO Bottles
        (Name, Kind, Notes, Photo, MakerId, Listed, Revision, English, Process,
         Nose, Palate, Finish, Pairing, Abv, Volume)
        VALUES (?, ?, '測試商品', 1, ?, ?, 1, 'Demo', '蒸餾', '果香', '蜂蜜',
                '橡木', '起司', 40, 700)"""
    for listed in (0, 1):
        yield f'insert listed={listed}', insert, [
            (f'新商品 {i}', kind, maker, listed) for i, kind, maker, _ in rows]

    changes = [
        ('notes', 'Notes = ?', lambda i, kind: f'更新風味筆記 {i}'),
        ('kind', 'Kind = ?', lambda i, kind: '琴酒' if kind != '琴酒' else '清酒'),
        ('unlist', 'Listed = ?', lambda i, kind: 0),
        ('relist', 'Listed = ?', lambda i, kind: 1),
    ]
    for step, (name, clause, value) in enumerate(changes):
        sql = f'UPDATE Bottles SET {clause}, Revision=Revision+1 WHERE Id=? AND Revision=?'
        yield name, sql, [(value(i, kind), i, rev + step) for i, kind, _, rev in rows]


def measure(pair, rows, size, repeats):
    print(f'{size} rows/transaction, {repeats} timed transactions, ms')
    for name, sql, params in workloads(rows):
        for db in pair:
            assert db.execute('PRAGMA wal_checkpoint(TRUNCATE)').fetchone()[0] == 0
        samples = [[], []]
        for n in range(repeats + 1):
            batch = params[n * size:(n + 1) * size]
            assert len(batch) == size
            # Alternate the order and exclude one warm-up transaction per case.
            for index in (n % 2, 1 - n % 2):
                db = pair[index]
                start = perf_counter()
                with db:
                    changed = db.executemany(sql, batch).rowcount
                elapsed = (perf_counter() - start) * 1000
                assert changed == size
                if n:
                    samples[index].append(elapsed)
        before, after = map(median, samples)
        print(f'{name:16} {before:.4f} -> {after:.4f} ({after/before-1:+.1%})',
              f'mean {mean(samples[0]):.4f} -> {mean(samples[1]):.4f}')


def run(folder):
    (folder / 'wwwroot').symlink_to(flow.ROOT / 'wwwroot', target_is_directory=True)
    with flow.server(folder, demo=False):
        pass  # Seed the temporary schema, then stop all background jobs.
    with closing(sqlite3.connect(folder / 'App_Data/journal.db')) as base, \
            closing(sqlite3.connect(folder / 'indexed.db')) as indexed:
        populate(base)
        base.backup(indexed)
        pair = (base, indexed)
        for db in pair:
            db.execute('PRAGMA foreign_keys=ON')
            assert db.execute('PRAGMA journal_mode=WAL').fetchone()[0] == 'wal'
            db.execute('PRAGMA synchronous=FULL')
        indexed.execute(f'CREATE INDEX bench_kind ON Bottles(Kind, {ORDER}, MakerId) WHERE Listed')
        indexed.execute(f'CREATE INDEX bench_order ON Bottles({ORDER}, MakerId) WHERE Listed')
        print('SQLite', sqlite3.sqlite_version, 'WAL, synchronous=FULL')
        ids = Random(113).sample(range(1, 100001), 6202)
        rows = [base.execute('SELECT Id, Kind, MakerId, Revision FROM Bottles WHERE Id=? AND Listed',
                             (i,)).fetchone() for i in ids]
        measure(pair, rows[:202], 1, 201)
        measure(pair, rows[202:], 500, 11)
        for db in pair:
            assert db.execute('PRAGMA integrity_check').fetchall() == [('ok',)]
            assert not db.execute('PRAGMA foreign_key_check').fetchall()
            assert db.execute('SELECT COUNT(*), SUM(Listed) FROM Bottles').fetchone() == (112404, 106202)
        query = 'SELECT * FROM Bottles ORDER BY Id'
        assert all(a == b for a, b in zip(base.execute(query), indexed.execute(query), strict=True))
        print('PASS: matched rows, revisions, integrity and foreign keys')


if __name__ == '__main__':
    if not __debug__:
        raise RuntimeError('Run with assertions enabled')
    with TemporaryDirectory() as tmp:
        run(Path(tmp))
