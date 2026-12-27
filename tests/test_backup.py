"""Exercise atomic backup replacement and strict expiry even on a failed dump."""
import runpy,subprocess
from pathlib import Path
import pytest

@pytest.mark.parametrize('failed',[False,True])
def test_only_verified_current_goldi_backup_survives(tmp_path,monkeypatch,failed):
    root=tmp_path/'backups';root.mkdir()
    (root/'goldi-old.dump').write_bytes(b'old measurements')
    (root/'goldi-interrupted.partial').write_bytes(b'old partial')
    (root/'nginx-config.tar').write_bytes(b'keep')
    script=tmp_path/'backup.py'
    source=Path('deploy/backup.py').read_text(encoding='utf-8').replace('/opt/goldi/backups',root.as_posix())
    script.write_text(source,encoding='utf-8')
    def run(command,**kwargs):
        if 'pg_dump' in command:
            kwargs['stdout'].write(b'clean verified dump')
            if failed:raise subprocess.CalledProcessError(1,command)
        else:assert 'pg_restore' in command and kwargs['stdin'].read()==b'clean verified dump'
        return subprocess.CompletedProcess(command,0)
    monkeypatch.setattr(subprocess,'run',run)
    if failed:
        with pytest.raises(subprocess.CalledProcessError):runpy.run_path(str(script))
    else:runpy.run_path(str(script))
    dumps=list(root.glob('goldi-*.dump'));assert len(dumps)==(0 if failed else 1)
    if dumps:assert dumps[0].read_bytes()==b'clean verified dump'
    assert not list(root.glob('*.partial'))
    assert (root/'nginx-config.tar').read_bytes()==b'keep'
