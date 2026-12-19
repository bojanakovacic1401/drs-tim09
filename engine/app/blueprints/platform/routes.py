import json
from io import BytesIO
from flask import Blueprint, jsonify, send_file, current_app
from flask_jwt_extended import jwt_required, get_current_user
from app.extensions import db
from app.blueprints.admin.routes import admin_required
from app.blueprints.trails.routes import pagination
from app.models import Trail
from app.services.auth_service import redis_client
from app.services.trail_service import require_trail
from app.services.weather_breaker import WeatherUnavailable, breaker_status
from app.services.weather_service import get_forecast
from app.services.weather_alert_service import detect_events
from app.services.report_service import create_report, list_reports, own_report
from app.repositories.report_repository import statistics

platform_bp = Blueprint('platform', __name__)


@platform_bp.get('/trails/<int:trail_id>/weather')
@jwt_required()
def weather(trail_id):
    trail = require_trail(trail_id)
    lat, lon = trail.latitude, trail.longitude
    # No SQL transaction or trail lock is held during a provider request.
    db.session.rollback()
    try:
        forecast = get_forecast(lat, lon)
    except WeatherUnavailable as exc:
        response = jsonify(message=str(exc), reason=exc.reason, retry_after=exc.retry_after)
        response.status_code = 503
        response.headers['Retry-After'] = str(exc.retry_after)
        return response
    return jsonify(item={k:v for k,v in forecast.items() if k != 'hourly'} | dict(risks=detect_events(forecast)))


@platform_bp.get('/admin/statistics')
@admin_required
def admin_statistics():
    return jsonify(item=statistics())


@platform_bp.get('/admin/weather/status')
@admin_required
def weather_status():
    raw = redis_client().get(current_app.config['WEATHER_REDIS_PREFIX'] + ':last-check')
    return jsonify(breaker=breaker_status(), last_check=json.loads(raw) if raw else None,
        settings={key:current_app.config[key] for key in ('WEATHER_CACHE_TTL','WEATHER_BACKUP_TTL',
            'WEATHER_WIND_KMH','WEATHER_RAIN_HOURLY_MM','WEATHER_RAIN_24H_MM','WEATHER_CHECK_INTERVAL_SECONDS')})


@platform_bp.post('/admin/reports')
@admin_required
def generate_report():
    item = create_report(get_current_user().id)
    response = jsonify(item=item.to_dict())
    response.status_code = 202
    response.headers['Location'] = f'/api/admin/reports/{item.id}'
    return response


@platform_bp.get('/admin/reports')
@admin_required
def reports():
    limit, offset = pagination()
    items, more = list_reports(get_current_user().id, limit, offset)
    return jsonify(items=items, has_more=more, offset=offset)


@platform_bp.get('/admin/reports/<uuid:report_id>')
@admin_required
def report_status(report_id):
    return jsonify(item=own_report(get_current_user().id, report_id).to_dict())


@platform_bp.get('/admin/reports/<uuid:report_id>/download')
@admin_required
def download_report(report_id):
    item = own_report(get_current_user().id, report_id)
    if item.status != 'DONE' or not item.pdf_content:
        return jsonify(message='Izveštaj još nije spreman.', status=item.status), 409
    response = send_file(BytesIO(item.pdf_content), mimetype='application/pdf', as_attachment=True,
                        download_name=f'izvestaj-{item.id}.pdf', max_age=0)
    response.headers['Cache-Control'] = 'private, no-store'
    return response
