import json
from datetime import datetime, timezone
from flask import current_app
from sqlalchemy.dialects.postgresql import insert
from app.extensions import db
from app.models import Trail, Follow, Notification, WeatherAlert
from app.services.auth_service import redis_client
from app.services.activity_service import push_notifications
from app.services.weather_breaker import WeatherUnavailable
from app.services.weather_provider import now_timestamp, iso
from app.services.weather_service import get_forecast, coordinates


def detect_events(forecast):
    now = now_timestamp()
    hours = [h for h in forecast['hourly'] if now < h['time'] <= now + 86400]
    if forecast.get('stale') or len(hours) != 24:
        return []
    config = current_app.config
    thunder = [h for h in hours if h['weather_code'] in (95, 96, 97, 99)]
    wind = [h for h in hours if max(h['wind_kmh'], h['gusts_kmh']) > config['WEATHER_WIND_KMH']]
    rain = [h for h in hours if h['precipitation_mm'] >= config['WEATHER_RAIN_HOURLY_MM']]
    total = sum(h['precipitation_mm'] for h in hours)
    if not rain and total >= config['WEATHER_RAIN_24H_MM']:
        rain = [h for h in hours if h['precipitation_mm'] > 0]
    groups = [('THUNDERSTORM', thunder, 'Najavljena grmljavina'),
              ('WIND', wind, f"Jak vetar ili udari iznad {config['WEATHER_WIND_KMH']:g} km/h"),
              ('HEAVY_RAIN', rain, f'Obilne padavine; zbir za naredna 24 sata {total:.1f} mm')]
    events = []
    for kind, matched, description in groups:
        # One event of each kind per UTC day, even if later forecasts shift its hour.
        for day in sorted({iso(h['time'])[:10] for h in matched}):
            stamp = min(h['time'] for h in matched if iso(h['time'])[:10] == day)
            events.append(dict(kind=kind, date=day, time=stamp, description=description))
    return events


def deliver(trail_id, forecast, event):
    cache = redis_client()
    lat, lon = coordinates(forecast['latitude'], forecast['longitude'])
    event_key = f"{lat}:{lon}:{event['kind']}:{event['date']}"
    key = f"{current_app.config['WEATHER_REDIS_PREFIX']}:alert:{trail_id}:{event_key}"
    if cache.exists(key):
        return False
    # Trail lock serializes a coordinate change with saving this event.
    trail = db.session.scalar(db.select(Trail).where(Trail.id == trail_id).with_for_update(read=True))
    if not trail or coordinates(trail.latitude, trail.longitude) != (lat, lon):
        db.session.rollback()
        return False
    followers = list(db.session.scalars(db.select(Follow.user_id).where(Follow.trail_id == trail_id)))
    if not followers:
        db.session.rollback()
        return False
    statement = insert(WeatherAlert).values(trail_id=trail_id, event_key=event_key, kind=event['kind'],
        event_at=datetime.fromtimestamp(event['time'], timezone.utc),
        forecast_at=datetime.fromisoformat(forecast['fetched_at'])).on_conflict_do_nothing(
            constraint='unique_trail_weather_event').returning(WeatherAlert.id)
    alert_id = db.session.scalar(statement)
    if alert_id is None:
        db.session.rollback()
        cache.set(key, '1', ex=current_app.config['WEATHER_ALERT_TTL'])
        return False
    body = f"{trail.name} - {event['description']}. Početak {iso(event['time'])[:16].replace('T', ' ')} UTC. Izvor Open-Meteo."
    db.session.add_all(Notification(user_id=uid, trail_id=trail_id, kind='WEATHER_ALERT',
        title='Upozorenje o vremenu na stazi', body=body) for uid in followers)
    db.session.commit()
    cache.set(key, '1', ex=current_app.config['WEATHER_ALERT_TTL'])
    push_notifications(followers)
    return True


def run_cycle():
    summary = dict(checked_trails=0, checked_peaks=0, sent_events=0, unavailable_peaks=0, errors=0)
    # Keyset pagination keeps each SQL read bounded and releases transactions before HTTP.
    last_id = 0
    while True:
        rows = db.session.execute(db.select(Trail.id, Trail.latitude, Trail.longitude).where(
            Trail.id > last_id, db.select(Follow.user_id).where(Follow.trail_id == Trail.id).exists()
        ).order_by(Trail.id).limit(100)).all()
        db.session.rollback()
        if not rows:
            break
        last_id = rows[-1].id
        for row in rows:
            summary['checked_trails'] += 1
            try:
                forecast = get_forecast(row.latitude, row.longitude)
                summary['checked_peaks'] += int(forecast['source'] == 'live')
                if forecast['stale']:
                    summary['unavailable_peaks'] += 1
                    continue
                for event in detect_events(forecast):
                    summary['sent_events'] += int(deliver(row.id, forecast, event))
            except WeatherUnavailable:
                summary['unavailable_peaks'] += 1
            except Exception as exc:
                db.session.rollback()
                summary['errors'] += 1
                current_app.logger.warning('Weather check failed for trail %s: %s', row.id, type(exc).__name__)
    summary['finished_at'] = iso(now_timestamp())
    redis_client().set(current_app.config['WEATHER_REDIS_PREFIX'] + ':last-check', json.dumps(summary),
                       ex=max(7200, current_app.config['WEATHER_CHECK_INTERVAL_SECONDS'] * 3))
    return summary
