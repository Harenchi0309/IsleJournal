"""Scan the current worktree's Git candidates only. No staging or network calls."""
import os
from pathlib import Path
import shutil
import subprocess
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
PROBES = (
    'App_Data/journal.db', 'App_Data/keys/sample.xml', 'App_Data/backup.txt',
    'Client/node_modules/example/index.js', 'wwwroot/app/index.html',
    'wwwroot/uploads/example.jpg', 'bin/Release/app.dll', 'obj/output.json',
    'Client/.env.production', '.env', 'appsettings.json', 'appsettings.Local.json',
    '.npmrc', 'NuGet.Config', 'secrets.json', 'backup.sqlite3', 'test.key',
    'cert.pfx', 'cert.pem', 'backup.tgz', 'logs/debug.log', '.pnpm-store/index',
)


def git(*args):
    return subprocess.check_output(['git', *args], cwd=ROOT)


def main():
    for probe in PROBES:
        result = subprocess.run(['git', 'check-ignore', '--quiet', '--no-index', probe], cwd=ROOT)
        if result.returncode:
            raise SystemExit(f'FAIL: ignore rule missing for {probe}')
    print(f'PASS: {len(PROBES)} ignore checks', flush=True)
    if git('ls-files', '-ci', '--exclude-standard', '-z'):
        raise SystemExit('FAIL: tracked files match ignore rules. Review the index locally.')
    names = git('ls-files', '-co', '--exclude-standard', '-z').split(b'\0')
    paths = [Path(os.fsdecode(name)) for name in names if name]
    if not paths:
        raise SystemExit('No files to scan')
    binary = shutil.which('gitleaks') or str(ROOT/'bin/local-audit/gitleaks')
    if not Path(binary).is_file():
        raise SystemExit('Gitleaks 8.x is required on PATH or in bin/local-audit/')
    with TemporaryDirectory(prefix='isle-audit-') as temp:
        for path in paths:
            source = ROOT/path
            if not source.is_file() or source.is_symlink() or source.resolve() != source:
                raise SystemExit('FAIL: missing file, symbolic link or unexpected directory')
            destination = Path(temp)/path
            destination.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(source, destination)
        result = subprocess.run([str(Path(binary).resolve()), 'dir', '--no-banner',
                                 '--redact=100', '--ignore-gitleaks-allow', '.'], cwd=temp)
        if result.returncode:
            raise SystemExit(result.returncode)
    print(f'PASS: Gitleaks completed for {len(paths)} worktree files')


if __name__ == '__main__':
    main()
