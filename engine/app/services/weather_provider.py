"""Open-Meteo is called only by Engine, with explicit units and UTC timestamps."""
import json
import math
import time
from datetime import datetime, timezone
from urllib.parse import urlencode
from urllib.request import Request, urlopen
from flask import current_app

API_URL = 'https://api.open-meteo.com/v1/forecast'
CURRENT = ('temperature_2m', 'wind_speed_10m', 'wind_gusts_10m', 'precipitation', 'visibility', 'weather_code')
HOURLY = ('weather_code', 'wind_speed_10m', 'wind_gusts_10m', 'precipitation')
DAILY = ('temperature_2m_min', 'temperature_2m_max', 'weather_code', 'precipitation_sum', 'wind_speed_10m_max')


def now_timestamp():
    return int(time.time())


def iso(value):
    return datetime.fromtimestamp(value, timezone.utc).isoformat()


def numeric(value, minimum=-1000000, maximum=1000000):
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or not minimum <= value <= maximum:
        raise ValueError('Neispravan podatak vremenskog servisa.')
    return value


def code(value):
    if isinstance(value, bool) or not isinstance(value, int) or not 0 <= value <= 99:
        raise ValueError('Neispravan vremenski kod.')
    return value


def series(payload, name, fields, minimum, maximum):
    data = payload[name]
    times = data['time']
    if not isinstance(times, list) or not minimum <= len(times) <= maximum:
        raise ValueError('Nepotpuna prognoza.')
    for field in fields:
        if not isinstance(data[field], list) or len(data[field]) != len(times):
            raise ValueError('Nepotpuna prognoza.')
    checked = [numeric(t, 0, 4102444800) for t in times]
    if any(a >= b for a, b in zip(checked, checked[1:])):
        raise ValueError('Neispravan redosled prognoze.')
    return data


def normalize(payload, latitude, longitude):
    now = now_timestamp()
    if not isinstance(payload, dict) or payload.get('error'):
        raise ValueError('Neispravan odgovor vremenskog servisa.')
    current = payload['current']
    current_time = numeric(current['time'], now - 7200, now + 1800)
    daily = series(payload, 'daily', DAILY, 4, 16)
    hourly = series(payload, 'hourly', HOURLY, 24, 400)
    day = datetime.fromtimestamp(now, timezone.utc).date()
    days = []
    for i, stamp in enumerate(daily['time']):
        dt = datetime.fromtimestamp(stamp, timezone.utc).date()
        if dt <= day:
            continue
        days.append(dict(date=dt.isoformat(), temperature_min_c=numeric(daily['temperature_2m_min'][i], -150, 80),
                         temperature_max_c=numeric(daily['temperature_2m_max'][i], -150, 80),
                         weather_code=code(daily['weather_code'][i]),
                         precipitation_mm=numeric(daily['precipitation_sum'][i], 0, 5000),
                         wind_kmh=numeric(daily['wind_speed_10m_max'][i], 0, 500)))
    if len(days) < 3:
        raise ValueError('Nedostaje trodnevna prognoza.')
    hours = [dict(time=int(t), weather_code=code(hourly['weather_code'][i]),
                  wind_kmh=numeric(hourly['wind_speed_10m'][i], 0, 500),
                  gusts_kmh=numeric(hourly['wind_gusts_10m'][i], 0, 600),
                  precipitation_mm=numeric(hourly['precipitation'][i], 0, 5000))
             for i, t in enumerate(hourly['time'])]
    if len([h for h in hours if now < h['time'] <= now + 86400]) != 24:
        raise ValueError('Nedostaje prognoza za naredna 24 sata.')
    return dict(fetched_at=iso(now), fetched_timestamp=now,
                latitude=latitude, longitude=longitude,
                model_elevation_m=numeric(payload.get('elevation', 0), -500, 10000),
                timezone='UTC', provider='Open-Meteo', provider_url='https://open-meteo.com/',
                current=dict(time=iso(current_time), temperature_c=numeric(current['temperature_2m'], -150, 80),
                             wind_kmh=numeric(current['wind_speed_10m'], 0, 500),
                             gusts_kmh=numeric(current['wind_gusts_10m'], 0, 600),
                             precipitation_mm=numeric(current['precipitation'], 0, 5000),
                             visibility_m=numeric(current['visibility'], 0, 1000000),
                             weather_code=code(current['weather_code'])),
                daily=days[:3], hourly=hours)


def fetch_forecast(latitude, longitude):
    params = dict(latitude=latitude, longitude=longitude, current=','.join(CURRENT), hourly=','.join(HOURLY),
                  daily=','.join(DAILY), forecast_days=4, timezone='UTC', timeformat='unixtime',
                  temperature_unit='celsius', wind_speed_unit='kmh', precipitation_unit='mm')
    req = Request(API_URL + '?' + urlencode(params), headers={'User-Agent': 'DRS-Hiking-Student-Project/0.8', 'Accept': 'application/json'})
    with urlopen(req, timeout=current_app.config['WEATHER_TIMEOUT_SECONDS']) as response:
        raw = response.read(2 * 1024 * 1024 + 1)
    if len(raw) > 2 * 1024 * 1024:
        raise ValueError('Odgovor vremenskog servisa je prevelik.')
    return normalize(json.loads(raw, parse_constant=lambda value: (_ for _ in ()).throw(ValueError(value))), latitude, longitude)
