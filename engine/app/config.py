import os
from datetime import timedelta
from sqlalchemy import URL


def load_config():
    database_url = URL.create(
        'postgresql+psycopg2',
        username=os.environ['POSTGRES_USER'],
        password=os.environ['POSTGRES_PASSWORD'],
        host=os.getenv('DB_HOST', '127.0.0.1'),
        port=int(os.getenv('DB_PORT', '5434')),
        database=os.environ['POSTGRES_DB'],
    )
    return {
        'SQLALCHEMY_DATABASE_URI': database_url,
        'SQLALCHEMY_TRACK_MODIFICATIONS': False,
        'SQLALCHEMY_ENGINE_OPTIONS': {
            'pool_pre_ping': True,
            'connect_args': {'connect_timeout': 3},
        },
        'JWT_SECRET_KEY': os.environ['JWT_SECRET_KEY'],
        'JWT_ACCESS_TOKEN_EXPIRES': timedelta(minutes=int(os.getenv('JWT_ACCESS_MINUTES', '60'))),
        'SOCKETIO_MESSAGE_QUEUE': os.getenv('SOCKETIO_MESSAGE_QUEUE') or None,
        'REDIS_URL': os.getenv('REDIS_URL', 'redis://127.0.0.1:6380/0'),
        'CLIENT_ORIGINS': [origin.strip() for origin in os.getenv(
            'CLIENT_ORIGINS', 'http://localhost:5173,http://127.0.0.1:5173'
        ).split(',') if origin.strip()],
    }
