import json
from flask import current_app
from redis.exceptions import RedisError
from app.services.auth_service import redis_client


POPULAR_GENERATION = 'cache:popular-trails:generation'
POPULAR_TTL = 600


def invalidate_trails():
    # Versioned keys avoid an older concurrent read refilling the current cache.
    # Old generations expire on TTL; generation is one permanent counter.
    try:
        redis_client().incr(POPULAR_GENERATION)
    except RedisError:
        current_app.logger.warning('Trail cache invalidation failed; prior data expires by TTL.')


def popular_trails():
    from app.repositories.trail_repository import TrailRepository
    try:
        cache = redis_client()
        version = cache.get(POPULAR_GENERATION) or '0'
        key = f'cache:popular-trails:{version}'
        existing = cache.get(key)
        if existing is not None:
            return json.loads(existing), True
        items = TrailRepository.popular()
        cache.set(key, json.dumps(items), ex=POPULAR_TTL)
        return items, False
    except (RedisError, ValueError):
        current_app.logger.warning('Popular cache unavailable; read SQL.')
        return TrailRepository.popular(), False
