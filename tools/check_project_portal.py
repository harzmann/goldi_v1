"""Exercise public documentation against the actual API and CSP, using a disposable DB."""
import os,secrets,socket,subprocess,tempfile,threading,time
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from cryptography.fernet import Fernet
import uvicorn
from backend.goldi.app import Settings,create_app

with tempfile.TemporaryDirectory(prefix='goldi-project-') as directory:
    listener=socket.socket();listener.bind(('127.0.0.1',0));listener.listen(128)
    port=listener.getsockname()[1]
    app=create_app(Settings('sqlite:///'+str(Path(directory)/'db.sqlite'),Fernet.generate_key().decode(),public_url=f'http://127.0.0.1:{port}',data_dir=directory,frontend='frontend/dist'))
    server=uvicorn.Server(uvicorn.Config(app,access_log=False,log_level='error'))
    thread=threading.Thread(target=lambda:server.run(sockets=[listener]),daemon=True);thread.start()
    try:
        for _ in range(100):
            if server.started:break
            time.sleep(.1)
        assert server.started
        subprocess.run(['node','tools/check_project_portal.cjs'],env={**os.environ,'GOLDI_PROJECT_URL':f'http://127.0.0.1:{port}'},check=True)
    finally:
        server.should_exit=True;thread.join(timeout=10);listener.close();app.state.DB.kw['bind'].dispose()
