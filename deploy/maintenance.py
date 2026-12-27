"""Host-root entrypoint: serialized, constrained goldi-only maintenance workers."""
import argparse,fcntl,pathlib,pwd,subprocess,json
parser=argparse.ArgumentParser();parser.add_argument('action',choices=['housekeeping','sync-cache']);parser.add_argument('--max-days',type=int,default=12);args=parser.parse_args()
root=pathlib.Path('/opt/goldi');user=pwd.getpwnam('goldi')
with (root/'maintenance.lock').open('w') as lock:
    fcntl.flock(lock,fcntl.LOCK_EX)
    image=json.loads(subprocess.check_output(['docker','inspect','goldi-api']))[0]['Config']['Image']
    if not image.startswith('goldi:'):raise SystemExit('Unexpected image')
    subprocess.run(['docker','create','--name','goldi-maintenance','--user',f'{user.pw_uid}:{user.pw_gid}','--read-only','--cap-drop=ALL','--security-opt=no-new-privileges','--pids-limit=64','--memory=192m','--cpus=0.35','--tmpfs','/tmp:rw,noexec,nosuid,size=16m','--log-opt','max-size=2m','--log-opt','max-file=1','--env-file',str(root/'secrets/app.env'),'-v',str(root/'data')+':/data','-v',str(root/'secrets')+':/run/secrets:ro','--network','elena-pilot_private',image,'python','-m','goldi.cli',args.action,'--max-days',str(args.max_days)],check=True,stdout=subprocess.DEVNULL)
    try:
        subprocess.run(['docker','network','connect','goldi-public','goldi-maintenance'],check=True)
        subprocess.run(['docker','start','--attach','goldi-maintenance'],check=True)
        state=json.loads(subprocess.check_output(['docker','inspect','goldi-maintenance']))[0]['State']
        if state['ExitCode']!=0:raise RuntimeError('goldi maintenance failed')
    finally:subprocess.run(['docker','rm','-f','goldi-maintenance'],check=True,stdout=subprocess.DEVNULL)
    if args.action=='housekeeping':subprocess.run(['/usr/bin/python3',str(root/'deploy/backup.py')],check=True)
