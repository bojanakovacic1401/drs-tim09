from flask import Blueprint, current_app, jsonify
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from redis.exceptions import RedisError
from app.extensions import db


health_bp = Blueprint('health', __name__)


@health_bp.get('/health')
def health():
    components = {'engine': 'up', 'database': 'down', 'redis': 'down'}

    try:
        with db.engine.connect() as connection:
            connection.execute(text('SELECT 1'))
        components['database'] = 'up'
    except SQLAlchemyError:
        current_app.logger.warning('Database health check failed')

    try:
        if current_app.extensions['redis_client'].ping():
            components['redis'] = 'up'
    except RedisError:
        current_app.logger.warning('Redis health check failed')

    healthy = all(status == 'up' for status in components.values())
    return jsonify(status='ok' if healthy else 'degraded',
                   components=components), 200 if healthy else 503
