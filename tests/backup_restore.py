"""SQLite backup drill. All data roots are generated inside a temporary directory."""
import hashlib
import sqlite3
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.request import urlopen

import local_flow as flow
from http_db_errors import Editor


def database(root):
    root.mkdir()
    (root/'wwwroot').symlink_to(flow.ROOT/'wwwroot', target_is_directory=True)
    (root/'App_Data').mkdir()
    return root/'App_Data/journal.db'


def backup(source, target):
    # SQLite reads committed WAL pages too. Never replace an existing destination.
    with target.open('xb'):
        pass
    with closing(sqlite3.connect(source.as_uri()+'?mode=ro', uri=True)) as src, \
            closing(sqlite3.connect(target)) as dst:
        src.backup(dst)


def snapshot(path):
    with closing(sqlite3.connect(path.as_uri()+'?mode=ro', uri=True)) as db:
        assert db.execute('PRAGMA integrity_check').fetchall() == [('ok',)]
        assert not db.execute('PRAGMA foreign_key_check').fetchall()
        assert db.execute('PRAGMA user_version').fetchone() == (5,)
        return {table: db.execute(f'SELECT * FROM {table} ORDER BY rowid').fetchall()
                for table in ('Topics', 'Stories', 'Makers', 'Bottles', 'Images',
                              'CreateReceipts', 'sqlite_sequence')}


def create(editor, section, fields):
    prefix = '/desk'+section
    form = dict(fields, IdempotencyKey=editor.creation_key(prefix+'/edit'))
    assert editor.send(prefix+'/save', form)[0] == 302
    return int(editor.headers['X-Created-Id']), form


def image_bytes(image_id):
    with urlopen(flow.BASE+'/media/'+image_id, timeout=10) as response:
        assert response.headers.get_content_type() == 'image/jpeg'
        data = response.read()
        assert data.startswith(b'\xff\xd8')
        return data


def run(folder):
    source, restored = folder/'source', folder/'restored'
    original, target = database(source), database(restored)
    archive = folder/'snapshot.db'
    with flow.server(source):
        editor = Editor()
        maker, form = create(editor, '/makers', dict(Name='備份酒廠', Region='山區',
                             Description='復原演練', Listed='true', upload_image=True))
        bottle, _ = create(editor, '/bottles', dict(Name='備份酒款', Kind='琴酒', MakerId=maker,
                           Description='測試品項', Volume=700, Abv=43, Listed='true'))
        story, _ = create(editor, '', dict(Title='備份文章', Summary='摘要', Body='還原前的內容',
                          TopicId=1, BottleId=bottle, Photo=1, actionType='publish'))
        paths = [f'makers/{maker}', f'bottles/{bottle}', f'stories/{story}']
        expected = [flow.api(path) for path in paths]
        photo = image_bytes(expected[0]['imageId'])
        assert expected[1]['makerId'] == maker and expected[2]['bottle']['id'] == bottle
        backup(original, archive)
        state = snapshot(archive)
        assert state == snapshot(original) and len(state['CreateReceipts']) == 3
        print('PASS backup integrity, foreign keys, V5 and rows', {k:len(v) for k,v in state.items()})
        digest = hashlib.sha256(archive.read_bytes()).digest()
        later, later_form = create(editor, '', dict(Title='快照後新增', Summary='測試', Body='不應還原',
                          TopicId=1, Photo=1, actionType='publish'))
        assert flow.api(f'stories/{later}')['title'] == '快照後新增'
    assert snapshot(original) != state
    backup(original, folder/'stopped.db')
    assert snapshot(folder/'stopped.db') == snapshot(original)
    print('PASS stopped backup includes the later write')

    backup(archive, target)
    assert snapshot(target) == state
    with flow.server(restored):
        assert [flow.api(path) for path in paths] == expected
        assert image_bytes(expected[0]['imageId']) == photo
        flow.request(f'/api/stories/{later}', status=404)
        editor = Editor()  # new data protection keys, new login and CSRF token
        assert editor.send('/desk/makers/save', form)[0] == 302
        assert editor.headers.get('Idempotency-Replayed') == 'true'
        assert int(editor.headers['X-Created-Id']) == maker
        assert snapshot(target) == state
        print('PASS restored API links, JPEG bytes, missing later write and same-key replay')
        fresh, _ = create(editor, '', dict(Title='復原後寫入', Summary='復原', Body='可繼續編輯',
                          TopicId=1, Photo=1, actionType='publish'))
        assert flow.api(f'stories/{fresh}')['title'] == '復原後寫入'
        assert fresh == later
        assert flow.api(f'stories/{later}')['title'] == '復原後寫入'
        assert editor.send('/desk/save', later_form)[0] == 302
        assert editor.headers.get('Idempotency-Replayed') is None
        new_id = int(editor.headers['X-Created-Id'])
        assert new_id != later and flow.api(f'stories/{new_id}')['title'] == '快照後新增'
        print('PASS post-restore write, reused story ID', fresh, 'lost receipt replay created', new_id)
    assert hashlib.sha256(archive.read_bytes()).digest() == digest
    assert snapshot(archive) == state


if __name__ == '__main__':
    if not __debug__:
        raise RuntimeError('Enable Python assertions')
    with TemporaryDirectory(prefix='isle-backup-') as tmp:
        run(Path(tmp).resolve())
