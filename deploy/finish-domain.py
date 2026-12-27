"""Install the goldi certificate renewal hook without changing other applications."""
from pathlib import Path
import subprocess
stage=Path('/home/elena/goldi-stage');deploy=Path('/opt/goldi/deploy')
hook=Path('/etc/letsencrypt/renewal-hooks/deploy/goldi-reload-nginx')
hook.parent.mkdir(parents=True,exist_ok=True)
hook.write_bytes((stage/'goldi-cert-renew-hook.sh').read_bytes());hook.chmod(0o755)
(deploy/'activate-domain.sh').write_bytes((stage/'activate-domain.sh').read_bytes())
subprocess.run(['/usr/sbin/nginx','-t'],check=True)
subprocess.run(['systemctl','is-active','certbot.timer'],check=True)
subprocess.run(['/bin/sh',str(hook)],env={'RENEWED_LINEAGE':'/etc/letsencrypt/live/goldi.fleeton.info','PATH':'/usr/sbin:/usr/bin:/sbin:/bin'},check=True)
print('goldi certificate renewal hook installed and reload tested')
