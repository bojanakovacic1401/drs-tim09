from flask_sqlalchemy import SQLAlchemy
from flask_jwt_extended import JWTManager
from flask_migrate import Migrate
from flask_socketio import SocketIO
from redis import Redis


db = SQLAlchemy()
migrate = Migrate()
jwt = JWTManager()
socketio = SocketIO(async_mode='threading')


def init_redis(app):
    app.extensions['redis_client'] = Redis.from_url(
        app.config['REDIS_URL'], decode_responses=True,
        socket_connect_timeout=2, socket_timeout=2,
    )
