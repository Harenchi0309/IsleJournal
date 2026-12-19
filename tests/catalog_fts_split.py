"""Compare joined and split trigram indexes in two temporary copies only."""
import sqlite3
from contextlib import closing
from pathlib import Path
from statistics import median
from tempfile import TemporaryDirectory
from time import perf_counter

import local_flow as flow
from catalog_benchmark import populate
from catalog_fts_benchmark import CHINESE, EXTRA, MATCH, SOURCE, TEXT, VISIBLE, page, queries
from catalog_fts_sync import TRIGGERS, RENAME, rebuild


BOUNDARY = ['初填橡木桶 潮嶼蒸餾所', '木桶 潮嶼']
TIMED = {'威士忌', '填橡木', '潮嶼蒸餾所', '實驗批次', '橡木', *BOUNDARY}
SPLIT = f"""{SOURCE} WHERE {VISIBLE} AND b.Id IN (
    SELECT rowid FROM products WHERE products MATCH :phrase
    UNION ALL
    SELECT Id FROM Bottles WHERE MakerId IN
        (SELECT rowid FROM producers WHERE producers MATCH :phrase)
) AND {MATCH}"""


def split_sources():
    # Keep trigger, initial load and recovery text identical.
    product, maker = ' '.join(TEXT.split()).split(" || ' ' || m.Name")
    return [
        ('Bottles', 'products', 'Name,Kind,English,Notes,Nose,Palate,Finish,Process', product, 'b'),
        ('Makers', 'producers', 'Name,Region', 'm.Name' + maker, 'm'),
    ]


def setup(joined, split):
    for db in (joined, split):
        db.execute('PRAGMA foreign_keys=ON')
        db.execute('PRAGMA journal_mode=WAL')
        db.execute('PRAGMA synchronous=FULL')
    joined.execute(f'CREATE VIEW documents AS SELECT b.Id AS id,b.MakerId AS maker,{TEXT} AS body {SOURCE}')
    joined.execute("CREATE VIRTUAL TABLE grams USING fts5(body,content='',tokenize='trigram')")
    for ddl in TRIGGERS:
        joined.execute(ddl)
    rebuild(joined)
    for table, name, fields, text, alias in split_sources():
        with split:
            split.execute(f"CREATE VIRTUAL TABLE {name} USING fts5(body,content='',tokenize='trigram')")
            select = f'SELECT {alias}.Id,{text} FROM {table} {alias}'
            split.execute(f'INSERT INTO {name}(rowid,body) {select}')
            for suffix, event, remove in [
                ('add', 'AFTER INSERT', False), ('remove', 'BEFORE DELETE', True),
                ('old', 'BEFORE UPDATE OF ' + fields, True), ('new', 'AFTER UPDATE OF ' + fields, False)
            ]:
                if remove:
                    sql = f"INSERT INTO {name}({name},rowid,body) SELECT 'delete',OLD.Id,{text.replace(alias+'.','OLD.')}"
                else:
                    sql = f"INSERT INTO {name}(rowid,body) SELECT NEW.Id,{text.replace(alias+'.','NEW.')}"
                split.execute(f'CREATE TRIGGER {name}_{suffix} {event} ON {table} BEGIN {sql}; END')


def args(term, phrase):
    return {'term': term, 'phrase': '"' + phrase.replace('"', '""') + '"'}


def variants(joined, split, term):
    sql = queries(term)
    full = args(term, term)
    # A literal hit must contain its longest space-delimited part in at least
    # one index. Match that part first, then verify the whole original phrase.
    part = max(term.split(' '), key=len)
    return {
        'original': (joined, sql['original'], full),
        'joined': (joined, sql['hybrid'], full),
        'naive': (split, SPLIT if len(term) >= 3 else sql['original'], full),
        'split': (split, SPLIT if len(part) >= 3 else sql['original'], args(term, part)),
    }


def ids(case):
    db, sql, params = case
    return {row[0] for row in db.execute('SELECT b.Id ' + sql, params)}


def compare(joined, split, term):
    cases = variants(joined, split, term)
    expected = ids(cases['original'])
    naive = ids(cases.pop('naive'))
    assert ids(cases['joined']) == ids(cases['split']) == expected, term
    print(term, len(expected), 'naive missing/extra', len(expected-naive), len(naive-expected))
    if term in BOUNDARY:
        assert len(expected) == 10000 and not naive
    if term in TIMED:
        warm = page(*cases['original'])
        assert page(*cases['joined']) == page(*cases['split']) == warm
        samples = {key: [] for key in cases}
        keys = list(cases)
        for i in range(5):
            for key in keys[i % 3:] + keys[:i % 3]:
                start = perf_counter()
                actual = page(*cases[key])
                samples[key].append((perf_counter() - start)*1000)
                assert actual == warm
        print('median ms', {key: round(median(times), 3) for key, times in samples.items()})
    return expected == naive


def rename(joined, split):
    expected = {row[0] for row in joined.execute('SELECT Id FROM Bottles WHERE MakerId=1')}
    assert len(expected) == 20000
    samples = [[], []]
    old = '潮嶼蒸餾所'
    for n in range(6):
        new = f'更名酒廠第{n}次'
        for i in (n % 2, 1 - n % 2):
            db = (joined, split)[i]
            start = perf_counter()
            with db:
                changed = db.execute(RENAME, (new,)).rowcount
            elapsed = (perf_counter() - start)*1000
            assert changed == 1
            if n:
                samples[i].append(elapsed)
        for key in ('joined', 'split'):
            assert not ids(variants(joined, split, old)[key])
            assert ids(variants(joined, split, new)[key]) == expected
        for db, table, count in [(joined, 'grams', 20000), (split, 'producers', 1)]:
            for term, hits in [(old, 0), (new, count)]:
                assert db.execute(f'SELECT count(*) FROM {table} WHERE {table} MATCH ?', (term,)).fetchone() == (hits,)
        old = new
    print('rename median ms', [round(median(times), 3) for times in samples])
    compare(joined, split, '初填橡木桶 ' + old)


def run(folder):
    (folder / 'wwwroot').symlink_to(flow.ROOT / 'wwwroot', target_is_directory=True)
    with flow.server(folder, demo=False):
        pass
    with closing(sqlite3.connect(folder / 'App_Data/journal.db')) as joined, \
            closing(sqlite3.connect(folder / 'split.db')) as split:
        populate(joined)
        joined.backup(split)
        setup(joined, split)
        print('SQLite', sqlite3.sqlite_version)
        chinese = CHINESE + BOUNDARY
        print('naive Chinese exact', sum(compare(joined, split, term) for term in chinese), '/', len(chinese))
        for term in EXTRA:
            compare(joined, split, term)
        rename(joined, split)
        for db in (joined, split):
            assert db.execute('PRAGMA integrity_check').fetchall() == [('ok',)]
            assert not db.execute('PRAGMA foreign_key_check').fetchall()
        print('PASS: split and joined results, rename, integrity and foreign keys')


if __name__ == '__main__':
    if not __debug__:
        raise RuntimeError('Run with assertions enabled')
    with TemporaryDirectory() as tmp:
        run(Path(tmp))
