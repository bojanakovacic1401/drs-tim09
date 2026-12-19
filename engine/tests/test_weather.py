import io
import json
import unittest
import uuid
from unittest.mock import patch
from app import create_app
from app.services.weather_provider import normalize, fetch_forecast
from app.services.weather_service import get_forecast, cache_keys, coordinates
from app.services.weather_breaker import WeatherBreaker, WeatherUnavailable, breaker_key, breaker_status
from platform_helpers import raw_forecast, PlatformCase


class WeatherServiceTests(unittest.TestCase):
    def setUp(self):
        self.prefix='test:weather:'+uuid.uuid4().hex
        self.app=create_app({'SOCKETIO_MESSAGE_QUEUE':None, 'WEATHER_REDIS_PREFIX':self.prefix, 'WEATHER_FAILURE_THRESHOLD':2})
        self.ctx=self.app.app_context(); self.ctx.push()
        self.cache=self.app.extensions['redis_client']
        self.data=normalize(raw_forecast(),43.39,22.68)

    def tearDown(self):
        keys=list(self.cache.scan_iter(match=self.prefix+':*'))
        if keys: self.cache.delete(*keys)
        self.ctx.pop()

    def test_provider_contract_and_validation(self):
        with patch('app.services.weather_provider.urlopen',return_value=io.BytesIO(json.dumps(raw_forecast()).encode())) as network:
            forecast=fetch_forecast(43.39,22.68)
        self.assertEqual(len(forecast['daily']),3)
        self.assertEqual(forecast['current']['visibility_m'],24000)
        self.assertIn('timeformat=unixtime',network.call_args.args[0].full_url)
        self.assertEqual(network.call_args.kwargs['timeout'],6)
        invalid=raw_forecast(); invalid['hourly']['time']=invalid['hourly']['time'][:10]
        with self.assertRaises(ValueError): normalize(invalid,43.39,22.68)
        invalid=raw_forecast(); invalid['current']['wind_speed_10m']=float('nan')
        with self.assertRaises(ValueError): normalize(invalid,43.39,22.68)

    def test_shared_peak_cache_and_ttls(self):
        with patch('app.services.weather_service.fetch_forecast',return_value=self.data) as api:
            first=get_forecast(43.391,22.681)
            second=get_forecast(43.394,22.679)
        self.assertEqual(first['source'],'live')
        self.assertEqual(second['source'],'cache')
        self.assertFalse(second['stale'])
        api.assert_called_once_with(43.39,22.68)
        fresh,backup,_=cache_keys(43.39,22.68)
        self.assertTrue(0<self.cache.ttl(fresh)<=1800)
        self.assertTrue(1800<self.cache.ttl(backup)<=21600)
        self.assertEqual(coordinates(-0.001,0.001),('0.00','0.00'))

    def test_failures_backup_and_open_circuit(self):
        with patch('app.services.weather_service.fetch_forecast',return_value=self.data): get_forecast(43.39,22.68)
        self.cache.delete(cache_keys(43.39,22.68)[0])
        with patch('app.services.weather_service.fetch_forecast',side_effect=TimeoutError) as api:
            one=get_forecast(43.39,22.68)
            two=get_forecast(43.39,22.68)
            three=get_forecast(43.39,22.68)
        self.assertTrue(one['stale'])
        self.assertEqual(two['breaker']['state'],'OPEN')
        self.assertEqual(three['source'],'backup')
        self.assertEqual(api.call_count,2)
        self.assertGreater(breaker_status()['retry_after'],0)
        self.assertGreater(self.cache.ttl(breaker_key()),0)

    def test_half_open_single_probe_and_recovery(self):
        self.cache.hset(breaker_key(),mapping={'state':'OPEN','epoch':1,'until':0,'failures':5})
        first=WeatherBreaker(); first.acquire()
        self.assertEqual(breaker_status()['state'],'HALF_OPEN')
        with self.assertRaises(WeatherUnavailable): WeatherBreaker().acquire()
        first.complete(True)
        self.assertEqual(breaker_status()['state'],'CLOSED')
        self.assertEqual(breaker_status()['failures'],0)
        self.cache.hset(breaker_key(),mapping={'state':'OPEN','until':0})
        failed=WeatherBreaker(); failed.acquire(); failed.complete(False)
        self.assertEqual(breaker_status()['state'],'OPEN')

    def test_old_requests_cannot_close_newly_opened_circuit(self):
        self.app.config['WEATHER_FAILURE_THRESHOLD']=1
        failed=WeatherBreaker(); old=WeatherBreaker()
        failed.acquire(); old.acquire()
        failed.complete(False); old.complete(True)
        self.assertEqual(breaker_status()['state'],'OPEN')

    def test_busy_refresh_and_missing_backup(self):
        self.cache.set(cache_keys(43.39,22.68)[2],'other-worker',ex=10)
        with patch('app.services.weather_service.fetch_forecast') as api:
            with self.assertRaises(WeatherUnavailable): get_forecast(43.39,22.68)
            api.assert_not_called()
        self.cache.delete(cache_keys(43.39,22.68)[2])
        with patch('app.services.weather_service.fetch_forecast',side_effect=OSError):
            with self.assertRaises(WeatherUnavailable): get_forecast(43.39,22.68)


class WeatherApiTests(PlatformCase):
    def test_route_is_independent_and_requires_auth(self):
        self.assertEqual(self.client.get(self.path+'/weather').status_code,401)
        with patch('app.services.weather_service.fetch_forecast',side_effect=TimeoutError):
            response=self.client.get(self.path+'/weather',headers=self.hiker_h)
        self.assertEqual(response.status_code,503)
        self.assertIn('Retry-After',response.headers)
        self.assertEqual(self.client.get(self.path,headers=self.hiker_h).status_code,200)
        self.assertEqual(self.client.get('/api/health').status_code,200)
        self.assertEqual(self.client.get('/api/admin/weather/status',headers=self.hiker_h).status_code,403)
        data=normalize(raw_forecast(),43.39,22.68)
        with patch('app.services.weather_service.fetch_forecast',return_value=data):
            response=self.client.get(self.path+'/weather',headers=self.hiker_h)
        self.assertEqual(response.status_code,200,response.data)
        self.assertNotIn('hourly',response.json['item'])
        self.assertEqual(len(response.json['item']['daily']),3)

    def test_coordinate_update_invalidates_weather(self):
        data=normalize(raw_forecast(),43.39,22.68)
        with patch('app.services.weather_service.fetch_forecast',return_value=data): get_forecast(43.39,22.68)
        fresh,backup,_=cache_keys(43.39,22.68)
        result=self.client.put(self.path,headers=self.author_h,json=self.data|{'latitude':44.0})
        self.assertEqual(result.status_code,200,result.data)
        self.assertIsNone(self.app.extensions['redis_client'].get(fresh))
        self.assertIsNone(self.app.extensions['redis_client'].get(backup))
