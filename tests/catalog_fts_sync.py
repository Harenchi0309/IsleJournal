"""Exercise contentless FTS5 synchronization and recovery only in temporary databases."""
import sqlite3
from contextlib import closing
from pathlib import Path
from statistics import median
from tempfile import TemporaryDirectory
from time import perf_counter

from catalog_fts_benchmark import TEXT, SOURCE, queries
from catalog_benchmark import populate
import local_flow as flow


# A contentless index needs the exact old text to remove its postings. Read the
# shared view before the change, then insert the new text after the change.
def trigger(name, event, key, remove=False):
    if remove:
        sql = "INSERT INTO grams(grams,rowid,body) SELECT 'delete',id,body"
    else:
        sql = 'INSERT INTO grams(rowid,body) SELECT id,body'
    return f'CREATE TRIGGER {name} {event} BEGIN {sql} FROM documents WHERE {key}; END'


FIELDS = 'Name,Kind,English,Notes,Nose,Palate,Finish,Process,MakerId'
AFTER_EDIT = trigger('b_new', f'AFTER UPDATE OF {FIELDS} ON Bottles', 'id=NEW.Id')
TRIGGERS = [
    trigger('b_add', 'AFTER INSERT ON Bottles', 'id=NEW.Id'),
    trigger('b_old', f'BEFORE UPDATE OF {FIELDS} ON Bottles', 'id=OLD.Id', True),
    AFTER_EDIT,
    trigger('b_remove', 'BEFORE DELETE ON Bottles', 'id=OLD.Id', True),
    trigger('m_old', 'BEFORE UPDATE OF Name,Region ON Makers', 'maker=OLD.Id', True),
    trigger('m_new', 'AFTER UPDATE OF Name,Region ON Makers', 'maker=NEW.Id'),
]
INSERT = """INSERT INTO Bottles
    (Id,Name,Kind,Notes,Photo,MakerId,Listed,Revision,English,Process,Nose,Palate,Finish,Pairing,Abv,Volume)
    VALUES (?, '同步新商品', '琴酒', '清爽', 1, 1, 1, 1, 'Demo', '蒸餾', '柑橘', '蜂蜜', '橡木', '', 40, 700)"""
EDIT = "UPDATE Bottles SET Name='同步改名酒', Process='測試製程甲', Revision=Revision+1 WHERE Id=?"
DELETE = 'DELETE FROM Bottles WHERE Id=?'
RENAME = 'UPDATE Makers SET Name=?, Revision=Revision+1 WHERE Id=1'


def rebuild(db, fail=False):
    start = perf_counter()
    with db:
        db.execute('BEGIN IMMEDIATE')
        db.execute("INSERT INTO grams(grams) VALUES('delete-all')")
        if fail:
            raise InterruptedError('simulated rebuild failure')
        db.execute('INSERT INTO grams(rowid,body) SELECT id,body FROM documents')
        db.execute("INSERT INTO grams(grams) VALUES('integrity-check')")
    return 1000 * (perf_counter() - start)


def hits(db, term):
    return {row[0] for row in db.execute('SELECT rowid FROM grams WHERE grams MATCH ?', ('"'+term+'"',))}


def compare(db, term):
    args = {'term': term, 'phrase': '"' + term + '"'}
    sql = queries(term)
    def ids(mode):
        return {r[0] for r in db.execute('SELECT b.Id ' + sql[mode], args)}
    assert ids('original') == ids('hybrid'), term


def verify_changes(db):
    with db:
        db.execute(INSERT, (100001,))
    assert hits(db, '同步新商品') == {100001}
    with db:
        db.execute(EDIT, (100001,))
    assert not hits(db, '同步新商品')
    assert hits(db, '同步改名酒') == hits(db, '測試製程甲') == {100001}
    db.execute("UPDATE Bottles SET Name='未提交修改' WHERE Id=100001")
    assert hits(db, '未提交修改') == {100001}
    db.rollback()
    assert not hits(db, '未提交修改') and hits(db, '同步改名酒') == {100001}
    with db:
        db.execute(DELETE, (100001,))
    assert not hits(db, '同步改名酒') and not hits(db, '測試製程甲')
    print('PASS insert, edit, rollback, delete (raw FTS postings)')


def write_comparison(base, db):
    # Run the same transactions on the original fixture and the indexed copy.
    times = {}
    for n in range(6):
        rows = [(100001 + i,) for i in range(100)]
        for name, sql, params in [('insert', INSERT, rows), ('edit', EDIT, rows),
                                  ('delete', DELETE, rows), ('maker', RENAME, [(f'改名酒廠第{n}次',)])]:
            pair = times.setdefault(name, [[], []])
            for i in (n % 2, 1 - n % 2):
                conn = (base, db)[i]
                start = perf_counter()
                with conn:
                    changed = conn.executemany(sql, params).rowcount
                elapsed = (perf_counter() - start) * 1000
                assert changed == len(params)
                if n:
                    pair[i].append(elapsed)
        assert not hits(db, '同步改名酒')
        assert not hits(db, '潮嶼蒸餾所' if not n else f'改名酒廠第{n-1}次')
        expected = {r[0] for r in db.execute('SELECT Id FROM Bottles WHERE MakerId=1')}
        assert hits(db, f'改名酒廠第{n}次') == expected
    print('maker fanout', len(expected))
    for name, pair in times.items():
        print(name, 'median transaction ms', [round(median(values), 3) for values in pair])
    compare(db, '改名酒廠第5次')


def recovery(db):
    # Deliberately skip one complete edit, then restore the triggers.
    with db:
        db.execute('BEGIN')
        db.execute('DROP TRIGGER b_old')
        db.execute('DROP TRIGGER b_new')
        db.execute("UPDATE Bottles SET Name='索引漏同步' WHERE Id=1")
        db.execute(TRIGGERS[1])
        db.execute(AFTER_EDIT)
    assert 1 in hits(db, '潮汐・初桶') and not hits(db, '索引漏同步')
    assert db.execute("SELECT Id FROM Bottles WHERE Name='索引漏同步'").fetchall() == [(1,)]
    try:
        rebuild(db, fail=True)
    except InterruptedError:
        pass
    assert 1 in hits(db, '潮汐・初桶') and len(hits(db, '改名酒廠第5次')) == 20000
    print('PASS stale index reproduced and interrupted rebuild rolled back')
    print('rebuild ms', round(rebuild(db), 2))
    assert 1 not in hits(db, '潮汐・初桶') and hits(db, '索引漏同步') == {1}
    compare(db, '索引漏同步')
    with db:
        db.execute(EDIT, (1,))
    assert not hits(db, '索引漏同步') and hits(db, '同步改名酒') == {1}


def run(folder):
    (folder / 'wwwroot').symlink_to(flow.ROOT / 'wwwroot', target_is_directory=True)
    with flow.server(folder, demo=False):
        pass
    path = folder / 'fts.db'
    with closing(sqlite3.connect(folder / 'App_Data/journal.db')) as base, closing(sqlite3.connect(path)) as db:
        populate(base)
        base.backup(db)
        for conn in (base, db):
            conn.execute('PRAGMA foreign_keys=ON')
            conn.execute('PRAGMA journal_mode=WAL')
            conn.execute('PRAGMA synchronous=FULL')
        db.execute(f'CREATE VIEW documents AS SELECT b.Id AS id,b.MakerId AS maker,{TEXT} AS body {SOURCE}')
        db.execute("CREATE VIRTUAL TABLE grams USING fts5(body,content='',tokenize='trigram')")
        for ddl in TRIGGERS:
            db.execute(ddl)
        print('SQLite', sqlite3.sqlite_version, 'initial build ms', round(rebuild(db), 2))
        verify_changes(db)
        write_comparison(base, db)
        recovery(db)
    with closing(sqlite3.connect(path)) as db:
        assert db.execute('SELECT COUNT(*) FROM grams').fetchone() == (100000,)
        assert db.execute('PRAGMA integrity_check').fetchall() == [('ok',)]
        assert not db.execute('PRAGMA foreign_key_check').fetchall()
        compare(db, '改名酒廠第5次')
        compare(db, '同步改名酒')
        print('PASS rebuild, subsequent update, reopen, integrity and foreign keys')


if __name__ == '__main__':
    if not __debug__:
        raise RuntimeError('Run with assertions enabled')
    with TemporaryDirectory() as tmp:
        run(Path(tmp))
