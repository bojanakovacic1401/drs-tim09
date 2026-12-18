from io import BytesIO
from flask import Blueprint, jsonify, send_file
from flask_jwt_extended import jwt_required, get_current_user
from app.extensions import db
from app.models import Completion, CompletionImage, Follow, ProfileImage
from app.blueprints.trails.routes import payload, pagination
from app.repositories.activity_repository import ActivityRepository
from app.repositories.trail_repository import TrailRepository
from app.services.activity_service import ActivityService
from app.services.author_cache import top_authors
from app.services.auth_service import AuthError
from app.services.trail_service import require_trail

activity_bp = Blueprint('activity', __name__)


@activity_bp.get('/trails/<int:trail_id>/completions')
@jwt_required()
def trail_completions(trail_id):
    require_trail(trail_id)
    limit, offset = pagination()
    items, more = ActivityRepository.completions(trail_id=trail_id, limit=limit, offset=offset)
    return jsonify(items=items, has_more=more, offset=offset)


@activity_bp.post('/trails/<int:trail_id>/completions')
@jwt_required()
def create_completion(trail_id):
    data, image = payload()
    return jsonify(item=ActivityService.create(get_current_user().id, trail_id, data, image)), 201


@activity_bp.get('/trails/<int:trail_id>/record')
@jwt_required()
def record(trail_id):
    require_trail(trail_id)
    return jsonify(item=ActivityRepository.record(trail_id))


@activity_bp.get('/trails/<int:trail_id>/following')
@jwt_required()
def following(trail_id):
    require_trail(trail_id)
    return jsonify(following=db.session.get(Follow, (get_current_user().id, trail_id)) is not None)


@activity_bp.put('/trails/<int:trail_id>/follow')
@activity_bp.delete('/trails/<int:trail_id>/follow')
@jwt_required()
def follow(trail_id):
    from flask import request
    enabled = request.method == 'PUT'
    ActivityService.follow(get_current_user().id, trail_id, enabled)
    return jsonify(following=enabled)


@activity_bp.get('/users/me/completions')
@jwt_required()
def journal():
    limit, offset = pagination()
    items, more = ActivityRepository.completions(user_id=get_current_user().id, limit=limit, offset=offset)
    return jsonify(items=items, has_more=more, offset=offset)


@activity_bp.put('/completions/<int:completion_id>')
@jwt_required()
def update_completion(completion_id):
    data, image = payload()
    return jsonify(item=ActivityService.update(get_current_user().id, completion_id, data, image))


@activity_bp.delete('/completions/<int:completion_id>')
@jwt_required()
def delete_completion(completion_id):
    ActivityService.delete(get_current_user().id, completion_id)
    return jsonify(message='Zapis je obrisan.')


@activity_bp.get('/completions/<int:completion_id>/image')
@jwt_required()
def completion_image(completion_id):
    image = db.session.get(CompletionImage, completion_id)
    if not image:
        raise AuthError('Slika nije pronađena.', 404)
    return send_file(BytesIO(image.content), mimetype='image/jpeg', max_age=0)


@activity_bp.get('/notifications')
@jwt_required()
def notifications():
    limit, offset = pagination()
    items, more, unread = ActivityRepository.notifications(get_current_user().id, limit, offset)
    return jsonify(items=items, has_more=more, unread=unread, offset=offset)


@activity_bp.patch('/notifications/<int:notification_id>/read')
@jwt_required()
def read_notification(notification_id):
    ActivityService.mark_read(get_current_user().id, notification_id)
    return jsonify(message='Obaveštenje je pročitano.')


@activity_bp.post('/notifications/read-all')
@jwt_required()
def read_all():
    ActivityService.mark_read(get_current_user().id)
    return jsonify(message='Obaveštenja su pročitana.')


@activity_bp.get('/authors/top')
@jwt_required()
def authors():
    items, hit = top_authors()
    return jsonify(items=items, cached=hit)


@activity_bp.get('/authors/<int:user_id>')
@jwt_required()
def author_profile(user_id):
    limit, offset = pagination()
    rows = ActivityRepository.author_stats(user_id=user_id)
    if not rows:
        raise AuthError('Autor nije pronađen.', 404)
    items, more = TrailRepository.list(user_id, scope='mine', limit=limit, offset=offset)
    return jsonify(author=rows[0] | {'has_image': db.session.get(ProfileImage, user_id) is not None},
                   items=items, has_more=more, offset=offset)


@activity_bp.get('/authors/<int:user_id>/image')
@jwt_required()
def author_image(user_id):
    if not ActivityRepository.author_stats(user_id=user_id):
        raise AuthError('Autor nije pronađen.', 404)
    image = db.session.get(ProfileImage, user_id)
    if not image:
        raise AuthError('Slika nije pronađena.', 404)
    return send_file(BytesIO(image.content), mimetype='image/jpeg', max_age=0)
