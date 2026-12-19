import json
import math
import uuid
from datetime import datetime, timezone
from flask import current_app
from redis.exceptions import RedisError
from app.services.auth_service import redis_client
from app.services.weather_breaker import WeatherBreaker, WeatherUnavailable, breaker_status
from app.services.weather_provider import fetch_forecast, now_timestamp

UNLOCK = "if redis.call('GET', KEYS[1]) == ARGV[1] then return redis.call('DEL', KEYS[1]) end return 0"


def coordinates(latitude, longitude):
    return f'{round(latitude, 2) or 0.0:.2f}', f'{round(longitude, 2) or 0.0:.2f}'


def cache_keys(latitude, longitude):
    lat, lon = coordinates(latitude, longitude)
    key = f"{current_app.config['WEATHER_REDIS_PREFIX']}:{lat}:{lon}"
    return key + ':fresh', key + ':backup', key + ':lock'


def read_cache(key):
    raw = redis_client().get(key)
    if raw is None:
        return None
    try:
        data = json.loads(raw)
        age = now_timestamp() - data['fetched_timestamp']
        if not 0 <= age <= current_app.config['WEATHER_BACKUP_TTL']:
            return None
        if not isinstance(data['current'], dict) or len(data['daily']) != 3 or not isinstance(data['hourly'], list):
            return None
        return data
    except (ValueError, KeyError, TypeError):
        return None


def result(data, source, reason=None):
    return data | dict(source=source, stale=source == 'backup', reason=reason,
                       age_seconds=max(0, now_timestamp() - data['fetched_timestamp']), breaker=breaker_status())


def fallback(backup_key, error):
    data = read_cache(backup_key)
    if data:
        return result(data, 'backup', error.reason)
    raise error


def get_forecast(latitude, longitude):
    cache = redis_client()
    fresh_key, backup_key, lock_key = cache_keys(latitude, longitude)
    data = read_cache(fresh_key)
    today = datetime.fromtimestamp(now_timestamp(), timezone.utc).date().isoformat()
    if data and data['fetched_at'][:10] == today:
        return result(data, 'cache')
    token = uuid.uuid4().hex
    if not cache.set(lock_key, token, nx=True, ex=math.ceil(current_app.config['WEATHER_TIMEOUT_SECONDS']) + 15):
        return fallback(backup_key, WeatherUnavailable('refreshing', 2))
    try:
        circuit = WeatherBreaker()
        try:
            circuit.acquire()
        except WeatherUnavailable as exc:
            return fallback(backup_key, exc)
        lat, lon = coordinates(latitude, longitude)
        try:
            data = fetch_forecast(float(lat), float(lon))
        except Exception as exc:
            # Count provider/network/validation failures, without exposing response details.
            current_app.logger.warning('Weather provider failure: %s', type(exc).__name__)
            circuit.complete(False)
            return fallback(backup_key, WeatherUnavailable())
        circuit.complete(True)
        with cache.pipeline() as pipeline:
            raw = json.dumps(data, allow_nan=False)
            pipeline.set(fresh_key, raw, ex=current_app.config['WEATHER_CACHE_TTL'])
            pipeline.set(backup_key, raw, ex=current_app.config['WEATHER_BACKUP_TTL'])
            pipeline.execute()
        return result(data, 'live')
    finally:
        cache.eval(UNLOCK, 1, lock_key, token)


def invalidate_coordinates(latitude, longitude):
    # Coordinate changes are the only manual invalidation of weather data.
    # Delete both copies; an existing fetch can refill only the old coordinates.
    try:
        fresh, backup, _ = cache_keys(latitude, longitude)
        redis_client().delete(fresh, backup)
    except RedisError:
        current_app.logger.warning('Weather coordinate invalidation failed; TTL applies.')
