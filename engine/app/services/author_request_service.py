from datetime import datetime, timezone
from app.extensions import db, socketio
from app.models import AuthorRequest, EmailNotification
from app.repositories.user_repository import UserRepository
from app.repositories.author_request_repository import AuthorRequestRepository
from app.services.auth_service import AuthError
from flask import current_app
from app.services.trail_cache import invalidate_trails
from app.services.author_cache import invalidate_authors


def notify_admins():
    # Only an invalidation signal, never personal data over the socket.
    try:
        socketio.emit('author_requests_changed', {}, to='admins')
    except Exception:
        current_app.logger.exception('Socket notification failed')


class AuthorRequestService:
    @staticmethod
    def create(user_id):
        user = UserRepository.lock(user_id)
        if not user or user.role != 'HIKER':
            raise AuthError('Samo planinar može poslati zahtev.', 403)
        if AuthorRequestRepository.pending(user_id):
            raise AuthError('Već postoji zahtev koji čeka odluku.', 409)
        item = AuthorRequest(user_id=user_id)
        db.session.add(item)
        db.session.commit()
        notify_admins()
        return item

    @staticmethod
    def decide(request_id, data):
        if not isinstance(data, dict) or data.get('status') not in ('APPROVED', 'REJECTED'):
            raise ValueError('Izaberite APPROVED ili REJECTED.')
        status = data['status']
        reason = data.get('reason', '')
        if not isinstance(reason, str) or len(reason.strip()) > 1000:
            raise ValueError('Razlog mora imati najviše 1000 znakova.')
        reason = reason.strip()
        if status == 'REJECTED' and not reason:
            raise ValueError('Razlog odbijanja je obavezan.')
        item = AuthorRequestRepository.by_id(request_id)
        if not item:
            raise AuthError('Zahtev nije pronađen.', 404)
        user = UserRepository.lock(item.user_id)
        if not user:
            raise AuthError('Korisnik ne postoji.', 404)
        # Refresh after taking the same user-row lock used when creating/deleting.
        db.session.refresh(item)
        if item.status != 'PENDING' or user.role != 'HIKER':
            raise AuthError('Zahtev je već obrađen ili korisnik nije planinar.', 409)
        item.status = status
        item.reason = reason if status == 'REJECTED' else None
        item.decided_at = datetime.now(timezone.utc)
        if status == 'APPROVED':
            user.role = 'AUTHOR'
            subject = 'Zahtev za ulogu autora je odobren'
            body = 'Vaš zahtev je odobren. Sada imate ulogu autora.'
        else:
            subject = 'Zahtev za ulogu autora je odbijen'
            body = f'Vaš zahtev je odbijen. Razlog: {reason}'
        # Decision and notification are persisted in one SQL transaction.
        db.session.add(EmailNotification(recipient=user.email, subject=subject, body=body))
        db.session.commit()
        invalidate_authors()
        notify_admins()
        return item

    @staticmethod
    def delete_user(user_id):
        user = UserRepository.lock(user_id)
        if not user:
            raise AuthError('Korisnik nije pronađen.', 404)
        if user.role == 'ADMIN':
            raise AuthError('Administratorski nalog se ne briše kroz ovaj panel.', 403)
        db.session.delete(user)
        db.session.commit()
        invalidate_trails()
        invalidate_authors()
        notify_admins()
