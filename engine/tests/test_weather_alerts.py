from unittest.mock import patch
from app.extensions import db, socketio
from app.models import Notification, WeatherAlert
from app.services.auth_service import issue_token
from app.services.weather_provider import normalize, now_timestamp
from app.services.weather_alert_service import run_cycle, detect_events
from app.services.weather_breaker import WeatherUnavailable
from platform_helpers import PlatformCase, raw_forecast


def storm_forecast():
    raw=raw_forecast()
    now=now_timestamp()
    index=next(i for i,t in enumerate(raw['hourly']['time']) if t>now)
    raw['hourly']['weather_code'][index]=95
    raw['hourly']['wind_gusts_10m'][index]=80
    raw['hourly']['precipitation'][index]=15
    return normalize(raw,43.39,22.68)


class WeatherAlertTests(PlatformCase):
    def test_saved_once_and_sent_to_follower_socket(self):
        self.client.put(self.path+'/follow',headers=self.hiker_h)
        follower=socketio.test_client(self.app,auth={'token':issue_token(self.hiker)})
        author=socketio.test_client(self.app,auth={'token':issue_token(self.author)})
        try:
            with patch('app.services.weather_service.fetch_forecast',return_value=storm_forecast()) as provider:
                first=run_cycle()
                second=run_cycle()
                keys=list(self.app.extensions['redis_client'].scan_iter(match=self.prefix+':alert:*'))
                self.assertEqual(len(keys),3)
                self.app.extensions['redis_client'].delete(*keys)
                third=run_cycle()
            self.assertEqual(first['sent_events'],3)
            self.assertEqual(first['checked_trails'],1)
            self.assertEqual(second['sent_events'],0)
            self.assertEqual(third['sent_events'],0)
            self.assertEqual(provider.call_count,1)
            self.assertEqual(len(follower.get_received()),3)
            self.assertEqual(author.get_received(),[])
            result=self.client.get('/api/notifications',headers=self.hiker_h).json
            self.assertEqual(result['unread'],3)
            self.assertTrue(all(n['kind']=='WEATHER_ALERT' for n in result['items']))
            self.assertIn(self.data['name'],result['items'][0]['body'])
            self.assertEqual(len(db.session.scalars(db.select(WeatherAlert).where(WeatherAlert.trail_id==self.trail_id)).all()),3)
        finally:
            follower.disconnect(); author.disconnect()

    def test_skip_stale_and_unavailable_forecasts(self):
        self.client.put(self.path+'/follow',headers=self.hiker_h)
        with patch('app.services.weather_alert_service.get_forecast',return_value=storm_forecast()|{'stale':True,'source':'backup'}):
            result=run_cycle()
        self.assertEqual(result['sent_events'],0)
        self.assertEqual(result['unavailable_peaks'],1)
        with patch('app.services.weather_alert_service.get_forecast',side_effect=WeatherUnavailable):
            result=run_cycle()
        self.assertEqual(result['unavailable_peaks'],1)
        self.assertEqual(self.client.get('/api/notifications',headers=self.hiker_h).json['items'],[])

    def test_thresholds_and_next_24_hours_only(self):
        forecast=normalize(raw_forecast(),43.39,22.68)
        for hour in forecast['hourly']:
            hour['gusts_kmh']=60
            if hour['time']<=now_timestamp() or hour['time']>now_timestamp()+86400:
                hour['weather_code']=99
                hour['wind_kmh']=100
        self.assertEqual(detect_events(forecast),[])
        for hour in forecast['hourly']:
            if now_timestamp()<hour['time']<=now_timestamp()+86400:
                hour['precipitation_mm']=1.25
        self.assertEqual({e['kind'] for e in detect_events(forecast)},{'HEAVY_RAIN'})
        self.app.config['WEATHER_WIND_KMH']=59
        self.assertIn('WIND',{e['kind'] for e in detect_events(forecast)})
