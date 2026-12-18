import json
from redis.exceptions import RedisError
from flask import current_app
from app.services.auth_service import redis_client

KEY = 'cache:top-authors:generation'
TTL = 600


def invalidate_authors():
    try:
        redis_client().incr(KEY)
    except RedisError:
        current_app.logger.warning('Author cache invalidation failed; TTL applies.')


def top_authors():
    from app.repositories.activity_repository import ActivityRepository
    try:
        cache = redis_client()
        key = 'cache:top-authors:' + (cache.get(KEY) or '0')
        data = cache.get(key)
        if data is not None:
            return json.loads(data), True
        items = ActivityRepository.author_stats(limit=5)
        cache.set(key, json.dumps(items), ex=TTL)
        return items, False
    except (RedisError, ValueError):
        current_app.logger.warning('Author cache unavailable; reading SQL.')
        return ActivityRepository.author_stats(limit=5), False
