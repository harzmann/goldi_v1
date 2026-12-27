from collections import defaultdict, deque
from datetime import timedelta
import hashlib, hmac, secrets, time
from argon2 import PasswordHasher
from argon2.exceptions import VerificationError
from cryptography.fernet import Fernet
import pyotp
from fastapi import HTTPException

passwords = PasswordHasher(time_cost=3, memory_cost=16384, parallelism=1)
def digest(value): return hashlib.sha256(value.encode()).hexdigest()
def password_ok(encoded, password):
    try: return passwords.verify(encoded, password)
    except (VerificationError, ValueError): return False
def strong_password(value):
    if len(value) < 14 or len(value) > 200: raise HTTPException(422, 'Passwort benötigt 14 bis 200 Zeichen.')
    return value
def totp_step(secret, code, last_step=0):
    if not code.isdigit() or len(code) != 6: return None
    step = int(time.time()) // 30
    for candidate in (step, step-1, step+1):
        if candidate > last_step and hmac.compare_digest(pyotp.TOTP(secret).generate_otp(candidate), code): return candidate
    return None
class Limiter:
    def __init__(self): self.entries = defaultdict(deque)
    def check(self, key, limit=8, window=300):
        current=time.monotonic()
        if len(self.entries)>5000: self.entries.clear()
        q=self.entries[key]
        while q and q[0] < current-window: q.popleft()
        if len(q)>=limit: raise HTTPException(429,'Zu viele Versuche. Bitte später erneut versuchen.')
        q.append(current)
