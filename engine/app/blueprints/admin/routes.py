from functools import wraps
from flask import Blueprint, jsonify, request
from flask_jwt_extended import jwt_required, get_current_user
from app.services.auth_service import AuthError
from app.services.author_request_service import AuthorRequestService
from app.repositories.user_repository import UserRepository
from app.repositories.author_request_repository import AuthorRequestRepository


admin_bp = Blueprint('admin', __name__)


def admin_required(fn):
    @wraps(fn)
    @jwt_required()
    def decorated(*args, **kwargs):
        if get_current_user().role != 'ADMIN':
            raise AuthError('Potrebna je uloga administratora.', 403)
        return fn(*args, **kwargs)
    return decorated


@admin_bp.get('/users')
@admin_required
def list_users():
    return jsonify(items=[user.to_dict() for user in UserRepository.all()])


@admin_bp.delete('/users/<int:user_id>')
@admin_required
def delete_user(user_id):
    AuthorRequestService.delete_user(user_id)
    return jsonify(message='Korisnik je obrisan.')


@admin_bp.get('/author-requests')
@admin_required
def list_requests():
    status = request.args.get('status')
    if status and status not in ('PENDING', 'APPROVED', 'REJECTED'):
        raise ValueError('Nepoznat status.')
    return jsonify(items=[item.to_dict() | {
        'user': {'id': user.id, 'first_name': user.first_name,
                 'last_name': user.last_name, 'email': user.email}
    } for item, user in AuthorRequestRepository.admin_list(status)])


@admin_bp.post('/author-requests/<int:request_id>/decision')
@admin_required
def decide(request_id):
    item = AuthorRequestService.decide(request_id, request.get_json(silent=True))
    return jsonify(item=item.to_dict())
