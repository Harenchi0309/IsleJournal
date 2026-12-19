"""Characterize duplicate POSTs, using a disposable Release server and SQLite file."""
import html
import os
import sqlite3
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from copy import copy
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Barrier

import local_flow as flow
from http_db_errors import Editor


def pair(editor, label, page, path, form, *, replay=False, simultaneous=False, second=None):
    # Same authenticated cookie jar. Independent tabs each GET a form before either POST.
    tabs = [copy(editor), copy(editor)]
    tabs[0].token = editor.read_token(page)
    tabs[1].token = tabs[0].token if replay else editor.read_token(page)
    forms = [form, second or form]
    if replay and not simultaneous:
        results = [tab.send(path, form) for tab in tabs]
    else:
        barrier = Barrier(2, timeout=10)

        def submit(index):
            barrier.wait()
            return tabs[index].send(path, forms[index])

        with ThreadPoolExecutor(max_workers=2) as pool:
            results = list(pool.map(submit, range(2)))

    statuses = [result[0] for result in results]
    print(label, statuses)
    assert all(code in (200, 302) for code in statuses)
    return statuses, [html.unescape(body) for _, _, body in results]


def run(folder):
    (folder/'wwwroot').symlink_to(flow.ROOT/'wwwroot', target_is_directory=True)
    with (folder/'server.log').open('w') as log, flow.server(folder, sql_log=log), \
            closing(sqlite3.connect(folder/'App_Data/journal.db')) as db:
        editor = Editor()
        draft = dict(Id=0, Revision=0, Title='重送草稿', Summary='摘要', Body='第一版',
                     TopicId=1, Photo=1, actionType='draft')
        for replay, simultaneous, title in [(True, False, '重送草稿'), (True, True, '同表單並行'),
                                            (False, True, '跨頁草稿')]:
            codes, _ = pair(editor, title, '/desk/edit', '/desk/save',
                            dict(draft, Title=title), replay=replay, simultaneous=simultaneous)
            rows = db.execute('SELECT Id, Revision FROM Stories WHERE Title=? ORDER BY Id',
                              (title,)).fetchall()
            print('  story IDs and revisions', rows)
            assert codes == [302, 302] and len(rows) == 2 and all(r == 1 for _, r in rows)

        story_id, revision = rows[0]
        edit = dict(draft, Id=story_id, Revision=revision, Title='跨頁草稿', Body='分頁 A')
        codes, pages = pair(editor, 'same revision', f'/desk/edit/{story_id}', '/desk/save',
                            edit, second=dict(edit, Body='分頁 B'))
        assert sorted(codes) == [200, 302]
        assert '文章已更新' in pages[codes.index(200)]
        saved = db.execute('SELECT Body, Revision FROM Stories WHERE Id=?', (story_id,)).fetchone()
        print('  winner', saved)
        assert saved == (['分頁 A', '分頁 B'][codes.index(302)], revision+1)

        product = dict(Name='跨頁商品', Description='說明', MakerId=1, Kind='琴酒',
                       Volume=700, Abv=43, Listed='true')
        codes, _ = pair(editor, 'product', '/desk/bottles/edit', '/desk/bottles/save', product)
        bottles = db.execute('SELECT Id FROM Bottles WHERE Name=?', (product['Name'],)).fetchall()
        print('  bottle IDs', bottles)
        assert codes == [302, 302] and len(bottles) == 2

        maker = dict(Name='重送酒廠', Description='說明', Region='山區', upload_image=True)
        codes, _ = pair(editor, 'maker + image', '/desk/makers/edit', '/desk/makers/save',
                        maker, replay=True)
        counts = db.execute("""SELECT count(*), count(DISTINCT i.Id) FROM Makers m
                               JOIN Images i ON m.ImageId=i.Id WHERE m.Name=?""",
                            (maker['Name'],)).fetchone()
        print('  makers and images', counts)
        assert codes == [302, 302] and counts == (2, 2)

        topic = dict(name='同名分類', position=9, active='true')
        codes, pages = pair(editor, 'unique topic', '/desk/topics', '/desk/topic', topic)
        assert sorted(codes) == [200, 302] and '分類名稱需唯一' in pages[codes.index(200)]
        assert db.execute('SELECT count(*) FROM Topics WHERE Name=?', (topic['name'],)).fetchone() == (1,)
        print('PASS baseline reproduced, duplicate creates expected')


if __name__ == '__main__':
    if not __debug__:
        raise RuntimeError('Run with assertions enabled')
    os.environ.update(ASPNETCORE_ENVIRONMENT='Production', DOTNET_ENVIRONMENT='Production')
    with TemporaryDirectory(prefix='isle-posts-') as tmp:
        run(Path(tmp))
