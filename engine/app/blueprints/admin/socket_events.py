from flask_jwt_extended import decode_token
from flask_socketio import join_room
from app.extensions import socketio
from app.repositories.user_repository import UserRepository
from app.services.auth_service import redis_client, token_credential


def connect(auth):
    try:
        payload = decode_token(auth['token'])
        if payload.get('type') != 'access' or redis_client().exists(f"auth:blacklist:{payload['jti']}"):
            return False
        user = UserRepository.by_id(int(payload['sub']))
        if not user or user.role != 'ADMIN' or payload.get('credential') != token_credential(user):
            return False
        join_room('admins')
    except Exception:
        return False


def register_socket_events():
    socketio.on_event('connect', connect)
