import json
from io import BytesIO
from flask import Blueprint, jsonify, request, send_file
from flask_jwt_extended import jwt_required, get_current_user
from app.extensions import db
from app.models import TrailImage, CommentImage, Comment
from app.repositories.trail_repository import TrailRepository
from app.services.trail_service import TrailService, require_trail
from app.services.trail_validation import DIFFICULTIES
from app.services.trail_cache import popular_trails
from app.services.auth_service import AuthError


trails_bp = Blueprint('trails', __name__)


def payload():
    """JSON or multipart with JSON in the data field and optional image."""
    if request.mimetype == 'multipart/form-data':
        try:
            data = json.loads(request.form.get('data', ''))
        except (json.JSONDecodeError, TypeError):
            raise ValueError('Polje data mora biti ispravan JSON.') from None
        return data, request.files.get('image')
    return request.get_json(silent=True), None


def pagination():
    try:
        limit = int(request.args.get('limit', 20))
        offset = int(request.args.get('offset', 0))
    except ValueError:
        raise ValueError('Neispravna paginacija.') from None
    if not 1 <= limit <= 50 or not 0 <= offset <= 100000:
        raise ValueError('Neispravna paginacija.')
    return limit, offset


@trails_bp.get('')
@jwt_required()
def list_trails():
    search = request.args.get('q', '').strip()
    difficulty = request.args.get('difficulty', '')
    scope = request.args.get('scope', 'all')
    if len(search) > 160 or (difficulty and difficulty not in DIFFICULTIES) or scope not in ('all', 'mine', 'favorites'):
        raise ValueError('Neispravan filter.')
    limit, offset = pagination()
    items, more = TrailRepository.list(get_current_user().id, search, difficulty or None, scope, limit, offset)
    return jsonify(items=items, has_more=more, offset=offset, limit=limit)


@trails_bp.get('/popular')
@jwt_required()
def popular():
    items, hit = popular_trails()
    return jsonify(items=items, cached=hit)


@trails_bp.post('')
@jwt_required()
def create_trail():
    data, image = payload()
    return jsonify(item=TrailService.create(get_current_user().id, data, image)), 201


@trails_bp.get('/<int:trail_id>')
@jwt_required()
def detail(trail_id):
    return jsonify(item=TrailService.detail(trail_id, get_current_user().id))


@trails_bp.put('/<int:trail_id>')
@jwt_required()
def update_trail(trail_id):
    data, image = payload()
    return jsonify(item=TrailService.update(get_current_user().id, trail_id, data, image))


@trails_bp.delete('/<int:trail_id>')
@jwt_required()
def delete_trail(trail_id):
    TrailService.delete(get_current_user().id, trail_id)
    return jsonify(message='Staza je obrisana.')


@trails_bp.get('/<int:trail_id>/image')
@jwt_required()
def image(trail_id):
    photo = db.session.get(TrailImage, trail_id)
    if not photo:
        raise AuthError('Slika nije pronađena.', 404)
    return send_file(BytesIO(photo.content), mimetype='image/jpeg', max_age=0)


@trails_bp.put('/<int:trail_id>/rating')
@jwt_required()
def rate(trail_id):
    return jsonify(item=TrailService.rate(get_current_user().id, trail_id, request.get_json(silent=True)))


@trails_bp.delete('/<int:trail_id>/rating')
@jwt_required()
def remove_rating(trail_id):
    return jsonify(item=TrailService.remove_rating(get_current_user().id, trail_id))


@trails_bp.put('/<int:trail_id>/favorite')
@jwt_required()
def favorite(trail_id):
    return jsonify(item=TrailService.favorite(get_current_user().id, trail_id, True))


@trails_bp.delete('/<int:trail_id>/favorite')
@jwt_required()
def remove_favorite(trail_id):
    return jsonify(item=TrailService.favorite(get_current_user().id, trail_id, False))


@trails_bp.get('/<int:trail_id>/comments')
@jwt_required()
def comments(trail_id):
    require_trail(trail_id)
    limit, offset = pagination()
    items, more = TrailRepository.comments(trail_id, limit, offset)
    return jsonify(items=items, has_more=more, offset=offset, limit=limit)


@trails_bp.post('/<int:trail_id>/comments')
@jwt_required()
def add_comment(trail_id):
    data, image = payload()
    return jsonify(item=TrailService.add_comment(get_current_user().id, trail_id, data, image)), 201


@trails_bp.put('/<int:trail_id>/comments/<int:comment_id>')
@jwt_required()
def update_comment(trail_id, comment_id):
    data, image = payload()
    return jsonify(item=TrailService.update_comment(get_current_user().id, trail_id, comment_id, data, image))


@trails_bp.delete('/<int:trail_id>/comments/<int:comment_id>')
@jwt_required()
def delete_comment(trail_id, comment_id):
    TrailService.delete_comment(get_current_user().id, trail_id, comment_id)
    return jsonify(message='Komentar je obrisan.')


@trails_bp.get('/<int:trail_id>/comments/<int:comment_id>/image')
@jwt_required()
def comment_image(trail_id, comment_id):
    comment = db.session.get(Comment, comment_id)
    photo = db.session.get(CommentImage, comment_id)
    if not comment or comment.trail_id != trail_id or not photo:
        raise AuthError('Slika nije pronađena.', 404)
    return send_file(BytesIO(photo.content), mimetype='image/jpeg', max_age=0)
