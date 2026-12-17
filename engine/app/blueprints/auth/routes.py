from flask import Blueprint, jsonify, request
from flask_jwt_extended import jwt_required, get_jwt, get_jwt_identity
from app.extensions import jwt
from app.repositories.user_repository import UserRepository
from app.services.auth_service import AuthService, AuthError, redis_client, token_credential


auth_bp = Blueprint('auth', __name__)


@auth_bp.errorhandler(ValueError)
def validation_error(error):
    return jsonify(message=str(error)), 400


@auth_bp.errorhandler(AuthError)
def auth_error(error):
    response = jsonify(message=str(error), retry_after=error.retry_after)
    if error.retry_after is not None:
        response.headers['Retry-After'] = str(error.retry_after)
    return response, error.status


@jwt.token_in_blocklist_loader
def token_revoked(header, payload):
    return bool(redis_client().exists(f"auth:blacklist:{payload['jti']}"))


@jwt.user_lookup_loader
def lookup_user(header, payload):
    try:
        user = UserRepository.by_id(int(payload['sub']))
    except (ValueError, TypeError, KeyError):
        return None
    if user and payload.get('credential') == token_credential(user):
        return user
    return None


@jwt.user_lookup_error_loader
def missing_user(header, payload):
    return jsonify(message='Sesija više nije važeća. Prijavite se ponovo.'), 401


@jwt.revoked_token_loader
def revoked_token(header, payload):
    return jsonify(message='Sesija je odjavljena.'), 401


@auth_bp.post('/register')
def register():
    user = AuthService.register(request.get_json(silent=True))
    return jsonify(user=user.to_dict()), 201


@auth_bp.post('/login')
def login():
    token, user = AuthService.login(request.get_json(silent=True))
    return jsonify(access_token=token, user=user.to_dict())


@auth_bp.get('/me')
@jwt_required()
def me():
    user = UserRepository.by_id(int(get_jwt_identity()))
    if not user:
        return jsonify(message='Korisnik ne postoji.'), 401
    return jsonify(user=user.to_dict())


@auth_bp.post('/logout')
@jwt_required()
def logout():
    AuthService.logout(get_jwt())
    return jsonify(message='Uspešna odjava.')
