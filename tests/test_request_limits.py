def test_auth_body_bound_without_content_length():
    from backend.goldi.app import create_app,Settings
    from cryptography.fernet import Fernet
    from fastapi.testclient import TestClient
    import tempfile
    from pathlib import Path
    with tempfile.TemporaryDirectory() as root:
        app=create_app(Settings('sqlite:///'+str(Path(root)/'db'),Fernet.generate_key().decode(),data_dir=root,frontend=root))
        c=TestClient(app)
        def chunks():yield b'x'*9000
        assert c.post('/api/auth/start',content=chunks()).status_code==413
        c.close();app.state.DB.kw['bind'].dispose()
