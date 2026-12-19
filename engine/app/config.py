import os
from datetime import timedelta
from sqlalchemy import URL


def setting(name, default, minimum, maximum, floating=False):
    value = (float if floating else int)(os.getenv(name, str(default)))
    if not minimum <= value <= maximum:
        raise ValueError(f'Proverite konfiguraciju {name}.')
    return value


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
        'WEATHER_TIMEOUT_SECONDS': setting('WEATHER_TIMEOUT_SECONDS', 6, 1, 20, True),
        'WEATHER_CACHE_TTL': setting('WEATHER_CACHE_TTL', 1800, 60, 3600),
        'WEATHER_BACKUP_TTL': setting('WEATHER_BACKUP_TTL', 21600, 3601, 86400),
        'WEATHER_FAILURE_THRESHOLD': setting('WEATHER_FAILURE_THRESHOLD', 5, 1, 20),
        'WEATHER_BREAK_SECONDS': setting('WEATHER_BREAK_SECONDS', 60, 5, 600),
        'WEATHER_CHECK_INTERVAL_SECONDS': setting('WEATHER_CHECK_INTERVAL_SECONDS', 1800, 60, 86400),
        'WEATHER_WIND_KMH': setting('WEATHER_WIND_KMH', 60, 1, 300, True),
        'WEATHER_RAIN_HOURLY_MM': setting('WEATHER_RAIN_HOURLY_MM', 10, 1, 500, True),
        'WEATHER_RAIN_24H_MM': setting('WEATHER_RAIN_24H_MM', 30, 1, 1000, True),
        'WEATHER_ALERT_TTL': 172800,
        'WEATHER_REDIS_PREFIX': 'weather:v1',
        'REPORT_LEASE_SECONDS': 120,
        'REDIS_URL': os.getenv('REDIS_URL', 'redis://127.0.0.1:6380/0'),
        'CLIENT_ORIGINS': [origin.strip() for origin in os.getenv(
            'CLIENT_ORIGINS', 'http://localhost:5173,http://127.0.0.1:5173'
        ).split(',') if origin.strip()],
    }
