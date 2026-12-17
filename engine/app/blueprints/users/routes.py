from io import BytesIO
from flask import Blueprint, jsonify, request, send_file
from flask_jwt_extended import jwt_required, get_current_user
from app.extensions import db
from app.models import ProfileImage
from app.services.profile_service import ProfileService
from app.services.author_request_service import AuthorRequestService
from app.repositories.author_request_repository import AuthorRequestRepository
from app.services.auth_service import issue_token


users_bp = Blueprint('users', __name__)


@users_bp.put('/me')
@jwt_required()
def update_profile():
    user, password_changed = ProfileService.update(get_current_user(), request.get_json(silent=True))
    result = {'user': user.to_dict()}
    if password_changed:
        result['access_token'] = issue_token(user)
    return jsonify(result)


@users_bp.get('/me/image')
@jwt_required()
def get_image():
    image = db.session.get(ProfileImage, get_current_user().id)
    if not image:
        return jsonify(message='Profilna slika nije postavljena.'), 404
    return send_file(BytesIO(image.content), mimetype='image/jpeg', max_age=0)


@users_bp.post('/me/image')
@jwt_required()
def upload_image():
    ProfileService.save_image(get_current_user(), request.files.get('image'))
    return jsonify(message='Profilna slika je sačuvana.'), 201


@users_bp.delete('/me/image')
@jwt_required()
def delete_image():
    ProfileService.remove_image(get_current_user())
    return jsonify(message='Profilna slika je uklonjena.')


@users_bp.get('/me/author-requests')
@jwt_required()
def own_requests():
    return jsonify(items=[item.to_dict() for item in AuthorRequestRepository.for_user(get_current_user().id)])


@users_bp.post('/me/author-requests')
@jwt_required()
def create_author_request():
    item = AuthorRequestService.create(get_current_user().id)
    return jsonify(item=item.to_dict()), 201
