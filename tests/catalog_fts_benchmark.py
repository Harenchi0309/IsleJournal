"""Compare SQLite FTS5 against the existing substring contract on disposable data."""
import sqlite3
from contextlib import closing
from pathlib import Path
from statistics import median
from tempfile import TemporaryDirectory
from time import perf_counter
from urllib.parse import urlencode

import local_flow as flow
from catalog_benchmark import populate


# Same ten fields, spaces, visibility and default order as BottleSearch.cs.
TEXT = """b.Name || ' ' || b.Kind || ' ' || b.English || ' ' || b.Notes || ' ' ||
          b.Nose || ' ' || b.Palate || ' ' || b.Finish || ' ' || b.Process ||
          ' ' || m.Name || ' ' || m.Region"""
SOURCE = 'FROM Bottles b JOIN Makers m ON m.Id=b.MakerId'
VISIBLE = 'b.Listed AND m.Listed'
MATCH = f'instr(lower({TEXT}), lower(:term)) > 0'
PAGE = """SELECT b.Id,b.Name,b.Kind,b.Abv,b.Photo,b.Label,b.ImageId,b.MakerId,m.Name
          {} ORDER BY b.ImageId IS NOT NULL DESC,b.Label IS NOT NULL DESC,b.Id LIMIT 6"""
CHINESE = ['桶', '橡木', '威士', '威士忌', '填橡木', '初填橡木桶', '紫羅蘭',
           '潮嶼蒸餾所', '初桶 威士忌', '實驗批次', '沒有這款酒']
EXTRA = ['CUVÉE', 'fiRST TidE', '%', '橡木 OR 琴酒', '酒"桶']
TIMED = {'橡木', '威士忌', '填橡木', '實驗批次', '沒有這款酒'}


def build(db, table, tokenizer):
    def size():
        return db.execute('PRAGMA page_count').fetchone()[0] * db.execute('PRAGMA page_size').fetchone()[0]
    before = size()
    start = perf_counter()
    with db:
        db.execute('BEGIN')
        db.execute(f"CREATE VIRTUAL TABLE {table} USING fts5(body, content='', tokenize='{tokenizer}')")
        db.execute(f'INSERT INTO {table}(rowid,body) SELECT b.Id,{TEXT} {SOURCE}')
    print(table, 'build s', round(perf_counter()-start, 2), 'growth MiB', round((size()-before)/2**20, 2))


def queries(term):
    original = f'{SOURCE} WHERE {VISIBLE} AND {MATCH}'
    words = f'{SOURCE} JOIN words ON words.rowid=b.Id WHERE {VISIBLE} AND words MATCH :phrase'
    grams = f'{SOURCE} JOIN grams ON grams.rowid=b.Id WHERE {VISIBLE} AND grams MATCH :phrase'
    # Short strings have no trigrams. Recheck candidates to preserve SQLite lower() semantics.
    hybrid = original if len(term) < 3 else f'{grams} AND {MATCH}'
    return {'original': original, 'unicode61': words, 'trigram': grams, 'hybrid': hybrid}


def page(db, sql, args):
    count = db.execute('SELECT COUNT(*) ' + sql, args).fetchone()[0]
    return count, db.execute(PAGE.format(sql), args).fetchall()


def compare(db, term):
    # Treat input as one literal phrase rather than an FTS query expression.
    args = {'term': term, 'phrase': '"' + term.replace('"', '""') + '"'}
    variants = queries(term)
    ids = {key: {row[0] for row in db.execute('SELECT b.Id ' + sql, args)}
           for key, sql in variants.items()}
    expected = ids['original']
    assert ids['hybrid'] == expected
    print(term, len(expected), 'missing/extra', {
        key: (len(expected-found), len(found-expected)) for key, found in ids.items() if key != 'original'})
    api = flow.api('bottles/search?' + urlencode({'q': term}))
    warm = {key: page(db, sql, args) for key, sql in variants.items()}
    count, cards = warm['original']
    assert count == api['totalCount'] == len(expected)
    assert [row[0] for row in cards] == [b['id'] for b in api['items']]
    assert warm['hybrid'] == warm['original']
    if term in TIMED:
        times = {key: [] for key in variants}
        keys = list(variants)
        for i in range(5):
            for key in keys[i % len(keys):] + keys[:i % len(keys)]:
                start = perf_counter()
                result = page(db, variants[key], args)
                times[key].append((perf_counter()-start)*1000)
                assert result == warm[key]
        print('  median ms (equivalent results only)', {
            key: round(median(values), 2) for key, values in times.items() if ids[key] == expected})
    return [key for key, found in ids.items() if found == expected]


def run(folder):
    (folder / 'wwwroot').symlink_to(flow.ROOT / 'wwwroot', target_is_directory=True)
    with flow.server(folder, demo=False), closing(sqlite3.connect(folder / 'App_Data/journal.db')) as db:
        print('SQLite', sqlite3.sqlite_version)
        populate(db)
        build(db, 'words', 'unicode61')
        build(db, 'grams', 'trigram')
        results = [compare(db, term) for term in CHINESE]
        for key in ['unicode61', 'trigram', 'hybrid']:
            print(key, 'Chinese exact ID sets', sum(key in row for row in results), '/', len(results))
        for term in EXTRA:
            compare(db, term)
        print('PASS: hybrid IDs and first pages, baseline API counts and order')


if __name__ == '__main__':
    if not __debug__:
        raise RuntimeError('Run with assertions enabled')
    with TemporaryDirectory() as tmp:
        run(Path(tmp))
