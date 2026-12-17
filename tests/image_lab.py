"""Run after a Release build. Only the temporary server's SQLite file is changed."""

import json
import sqlite3
import tempfile
import uuid
from contextlib import closing
from pathlib import Path
from urllib.error import HTTPError

import local_flow as flow


def get(path):
    try:
        with flow.agent.open(flow.BASE + path, timeout=8) as response:
            return response.status, response.read()
    except HTTPError as error:
        with error:
            if error.code != 404:
                raise
            return error.code, None


def experiment(db):
    maker_id = flow.api('bottles/5')['makerId']
    original = uuid.uuid4().hex
    jpeg = (flow.ROOT / 'wwwroot/images/journal.jpg').read_bytes()
    with db:
        db.execute('INSERT INTO Images (Id, Bytes) VALUES (?, ?)', (original, jpeg))
        db.execute('UPDATE Bottles SET ImageId = ? WHERE Id = 5', (original,))

    def check(label, expected):
        status, body = get('/api/bottles/5')
        # When the bottle is hidden, retry the last known public URL.
        image_id = json.loads(body)['imageId'] if status == 200 else original
        media, content = get('/media/' + image_id)
        bottle_id, stored_id, matched_id = db.execute("""
            SELECT b.Id, b.ImageId, i.Id AS MatchedId
            FROM Bottles AS b
            LEFT JOIN Images AS i ON b.ImageId = i.Id
            WHERE b.Id = 5
        """).fetchone()
        linked = db.execute("""
            SELECT COUNT(*)
            FROM Bottles AS b
            INNER JOIN Images AS i ON b.ImageId = i.Id
            WHERE b.Id = 5
        """).fetchone()[0]
        actual = status, media, linked
        print(label, status, media, bottle_id, stored_id, matched_id or 'NULL', linked)
        assert actual == expected, (label, actual, expected)
        assert stored_id == image_id and stored_id is not None
        assert matched_id == (original if linked else None)
        assert db.execute('SELECT Bytes FROM Images WHERE Id = ?', (original,)).fetchone() == (jpeg,)
        if media == 200:
            assert content == jpeg

    print('情境 酒款HTTP 圖片HTTP 商品ID ImageId MatchedId INNER_JOIN筆數')
    check('基準', (200, 200, 1))
    with db:
        db.execute('UPDATE Makers SET Listed = 0 WHERE Id = ?', (maker_id,))
    check('A', (404, 404, 1))
    with db:
        db.execute('UPDATE Makers SET Listed = 1 WHERE Id = ?', (maker_id,))
    check('還原A', (200, 200, 1))
    with db:
        db.execute('UPDATE Bottles SET ImageId = ? WHERE Id = 5', (uuid.uuid4().hex,))
    check('B', (200, 404, 0))
    with db:
        db.execute('UPDATE Bottles SET ImageId = ? WHERE Id = 5', (original,))
    check('還原B', (200, 200, 1))


if __name__ == '__main__':
    with tempfile.TemporaryDirectory() as temp:
        root = Path(temp)
        (root / 'wwwroot').symlink_to(flow.ROOT / 'wwwroot', target_is_directory=True)
        with flow.server(root, demo=False):
            database = root / 'App_Data/journal.db'
            with closing(sqlite3.connect(database.as_uri() + '?mode=rw', uri=True)) as connection:
                experiment(connection)
