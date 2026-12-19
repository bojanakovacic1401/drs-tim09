"""One Redis circuit breaker for the provider, shared by HTTP and workers."""
import math
import uuid
from flask import current_app
from app.services.auth_service import redis_client


ACQUIRE = '''
local now = tonumber(redis.call('TIME')[1])
local mode = redis.call('HGET', KEYS[1], 'state') or 'CLOSED'
local epoch = tonumber(redis.call('HGET', KEYS[1], 'epoch') or '0')
if mode == 'OPEN' then
    local until_time = tonumber(redis.call('HGET', KEYS[1], 'until') or '0')
    if until_time > now then return {0, mode, until_time - now, epoch} end
end
if mode == 'HALF_OPEN' then
    local lease = tonumber(redis.call('HGET', KEYS[1], 'until') or '0')
    if lease > now then return {0, mode, lease - now, epoch} end
end
if mode ~= 'CLOSED' then
    epoch = epoch + 1
    redis.call('HSET', KEYS[1], 'state', 'HALF_OPEN', 'until', now + tonumber(ARGV[2]),
        'token', ARGV[1], 'epoch', epoch)
    redis.call('EXPIRE', KEYS[1], 86400)
    return {1, 'HALF_OPEN', 0, epoch}
end
redis.call('HSETNX', KEYS[1], 'state', 'CLOSED')
redis.call('EXPIRE', KEYS[1], 86400)
return {1, 'CLOSED', 0, epoch}
'''

COMPLETE = '''
local epoch = tonumber(redis.call('HGET', KEYS[1], 'epoch') or '0')
if epoch ~= tonumber(ARGV[1]) then return 0 end
local mode = redis.call('HGET', KEYS[1], 'state') or 'CLOSED'
if mode == 'HALF_OPEN' and redis.call('HGET', KEYS[1], 'token') ~= ARGV[2] then return 0 end
if mode == 'OPEN' then return 0 end
if ARGV[3] == 'success' then
    if mode == 'HALF_OPEN' then epoch = epoch + 1 end
    redis.call('HSET', KEYS[1], 'state', 'CLOSED', 'failures', 0, 'until', 0, 'epoch', epoch)
    redis.call('HDEL', KEYS[1], 'token')
else
    local failures = redis.call('HINCRBY', KEYS[1], 'failures', 1)
    if mode == 'HALF_OPEN' or failures >= tonumber(ARGV[4]) then
        local now = tonumber(redis.call('TIME')[1])
        redis.call('HSET', KEYS[1], 'state', 'OPEN', 'until', now + tonumber(ARGV[5]), 'epoch', epoch + 1)
        redis.call('HDEL', KEYS[1], 'token')
    end
end
redis.call('EXPIRE', KEYS[1], 86400)
return 1
'''


class WeatherUnavailable(Exception):
    def __init__(self, reason='unavailable', retry_after=60):
        super().__init__('Prognoza trenutno nije dostupna. Pokušajte kasnije.')
        self.reason = reason
        self.retry_after = max(1, int(retry_after))


def breaker_key():
    return current_app.config['WEATHER_REDIS_PREFIX'] + ':breaker'


class WeatherBreaker:
    def __init__(self):
        self.cache = redis_client()
        self.key = breaker_key()
        self.token = uuid.uuid4().hex
        self.epoch = None

    def acquire(self):
        result = self.cache.eval(ACQUIRE, 1, self.key, self.token,
                                 math.ceil(current_app.config['WEATHER_TIMEOUT_SECONDS']) + 10)
        allowed, state, wait, self.epoch = result
        if not allowed:
            raise WeatherUnavailable(state.lower(), wait)

    def complete(self, success):
        self.cache.eval(COMPLETE, 1, self.key, self.epoch, self.token,
                        'success' if success else 'failure',
                        current_app.config['WEATHER_FAILURE_THRESHOLD'],
                        current_app.config['WEATHER_BREAK_SECONDS'])


def breaker_status():
    cache = redis_client()
    state = cache.hgetall(breaker_key())
    now = int(cache.time()[0])
    mode = state.get('state', 'CLOSED')
    wait = max(0, int(state.get('until', 0)) - now)
    return dict(state=mode, failures=int(state.get('failures', 0)),
                retry_after=wait, probe_available=mode != 'CLOSED' and wait == 0)
