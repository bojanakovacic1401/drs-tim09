import hashlib
import math
import time
from flask import current_app
from flask_jwt_extended import create_access_token
from sqlalchemy.exc import IntegrityError
from werkzeug.security import generate_password_hash, check_password_hash
from app.extensions import db
from app.models import User
from app.repositories.user_repository import UserRepository
from app.services.auth_validation import registration_data, normalize_email


# One atomic operation: count failures and set the lock on the third failure.
FAILURE_SCRIPT = '''
if redis.call('EXISTS', KEYS[2]) == 1 then
    return 1
end
local failures = redis.call('INCR', KEYS[1])
if failures == 1 then redis.call('EXPIRE', KEYS[1], ARGV[1]) end
if failures >= 3 then
    redis.call('SET', KEYS[2], '1', 'EX', ARGV[1])
    redis.call('DEL', KEYS[1])
    return 1
end
return 0
'''
SUCCESS_SCRIPT = '''
if redis.call('EXISTS', KEYS[2]) == 1 then return 0 end
redis.call('DEL', KEYS[1])
return 1
'''
LOCK_SECONDS = 900
DUMMY_HASH = generate_password_hash('unused-dummy-password')


class AuthError(Exception):
    def __init__(self, message, status, retry_after=None):
        super().__init__(message)
        self.status = status
        self.retry_after = retry_after


def redis_client():
    return current_app.extensions['redis_client']


def login_keys(email):
    digest = hashlib.sha256(email.encode('utf-8')).hexdigest()
    return f'auth:failures:{digest}', f'auth:lock:{digest}'


def locked(cache, key):
    return AuthError('Prijava je privremeno blokirana.', 429, max(1, cache.ttl(key)))


def token_credential(user):
    return hashlib.sha256(user.password_hash.encode('utf-8')).hexdigest()


def issue_token(user):
    return create_access_token(identity=str(user.id),
                               additional_claims={'credential': token_credential(user)})


class AuthService:
    @staticmethod
    def register(data):
        fields, password = registration_data(data)
        user = User(**fields, role='HIKER')
        user.set_password(password)
        try:
            return UserRepository.create(user)
        except IntegrityError:
            db.session.rollback()
            raise AuthError('Email je već registrovan.', 409) from None

    @staticmethod
    def login(data):
        if not isinstance(data, dict):
            raise ValueError('Neispravan zahtev.')
        email = normalize_email(data.get('email'))
        password = data.get('password')
        if not isinstance(password, str) or len(password) > 128:
            raise ValueError('Neispravna lozinka.')
        cache = redis_client()
        failures, lock = login_keys(email)
        if cache.exists(lock):
            raise locked(cache, lock)
        user = UserRepository.by_email(email)
        valid = user.verify_password(password) if user else check_password_hash(DUMMY_HASH, password)
        if not user or not valid:
            if cache.eval(FAILURE_SCRIPT, 2, failures, lock, LOCK_SECONDS):
                raise locked(cache, lock)
            raise AuthError('Pogrešan email ili lozinka.', 401)
        if not cache.eval(SUCCESS_SCRIPT, 2, failures, lock):
            raise locked(cache, lock)
        return issue_token(user), user

    @staticmethod
    def logout(token):
        remaining = max(1, math.ceil(token['exp'] - time.time()))
        redis_client().set(f"auth:blacklist:{token['jti']}", '1', ex=remaining)
