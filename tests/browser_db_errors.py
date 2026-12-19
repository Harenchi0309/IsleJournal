"""Run with a Release build, dotnet, Node 24, Playwright and Chrome."""
import os
from pathlib import Path
import shutil
import subprocess
from tempfile import TemporaryDirectory

import local_flow as flow


def unpooled_build(folder):
    # Force each request to reopen the file so existing pooled handles cannot mask an outage.
    folder.mkdir()
    for name in ('Data', 'Controllers', 'Views'):
        shutil.copytree(flow.ROOT/name, folder/name)
    shutil.copy(flow.ROOT/'IsleJournal.csproj', folder)
    source = (flow.ROOT/'Program.cs').read_text()
    if source.count(';Foreign Keys=True') != 1:
        raise RuntimeError('Review the test connection string')
    (folder/'Program.cs').write_text(source.replace(';Foreign Keys=True', ';Foreign Keys=True;Pooling=False'))
    subprocess.run(['dotnet', 'build', '-c', 'Release', '--disable-build-servers',
                    '-p:NuGetAudit=false', '--source', str(folder)], cwd=folder, check=True)
    return folder/'bin/Release/net10.0/IsleJournal.dll'


def run(root, mode):
    folder = root/mode
    folder.mkdir()
    (folder/'wwwroot').symlink_to(flow.ROOT/'wwwroot', target_is_directory=True)
    log = folder/'server.log'
    with log.open('w') as output, flow.server(folder, sql_log=output):
        subprocess.run(['node', str(flow.ROOT/'tests/browser_db_errors.cjs'), flow.BASE, mode],
                       cwd=folder, check=True, timeout=100)
    for code in ([5, 19] if mode == 'write' else [14]):
        assert f'SQLite Error {code}:' in log.read_text(), code
        print('Confirmed SQLite error', code)


if __name__ == '__main__':
    os.environ.update(ASPNETCORE_ENVIRONMENT='Production', DOTNET_ENVIRONMENT='Production')
    with TemporaryDirectory(prefix='isle-browser-') as tmp:
        root = Path(tmp)
        run(root, 'write')
        flow.DLL = unpooled_build(root/'build')
        run(root, 'outage')
