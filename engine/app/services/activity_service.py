from flask import current_app
from app.extensions import db, socketio
from app.models import Completion, CompletionImage, Follow, Notification, Trail
from app.models.trail import utcnow
from app.repositories.activity_repository import completion_dict
from app.repositories.user_repository import UserRepository
from app.services.auth_service import AuthError
from app.services.activity_validation import completion_data
from app.services.image_service import encode_image
from app.services.trail_service import require_trail
from app.services.author_cache import invalidate_authors


def push_notifications(user_ids):
    # Send only a refresh signal. The authenticated REST endpoint returns the saved data.
    for user_id in user_ids:
        try:
            socketio.emit('notifications_changed', {}, to=f'user:{user_id}')
        except Exception:
            current_app.logger.exception('Notification signal failed')


def lock_participant(user_id):
    # NO KEY UPDATE permits foreign-key checks on the same user during notifications.
    user = UserRepository.lock_nonkey(user_id)
    if not user or user.role not in ('HIKER', 'AUTHOR'):
        raise AuthError('Potrebna je uloga planinara ili autora.', 403)
    return user


def own_completion(user_id, completion_id):
    item = db.session.scalar(db.select(Completion).where(Completion.id == completion_id
                            ).with_for_update().execution_options(populate_existing=True))
    if not item:
        raise AuthError('Prelazak nije pronađen.', 404)
    if item.user_id != user_id:
        raise AuthError('Možete menjati samo svoje zapise.', 403)
    return item


def serialize(item, user, trail):
    return completion_dict(item, user, trail, db.session.get(CompletionImage, item.id) is not None)


class ActivityService:
    @staticmethod
    def create(user_id, trail_id, data, image):
        user = lock_participant(user_id)
        trail = require_trail(trail_id, lock=True)
        fields = completion_data(data)
        photo = encode_image(image, 1600) if image else None
        item = Completion(user_id=user_id, trail_id=trail_id, **fields)
        db.session.add(item)
        db.session.flush()
        if photo:
            db.session.add(CompletionImage(completion_id=item.id, content=photo))
        followers = db.session.scalars(db.select(Follow.user_id).where(
            Follow.trail_id == trail_id, Follow.user_id != user_id)).all()
        for follower in followers:
            db.session.add(Notification(user_id=follower, trail_id=trail_id, kind='TRAIL_COMPLETED',
                title='Novi prelazak staze', body=f'Zabeležen je novi prelazak staze {trail.name}.'))
        db.session.commit()
        invalidate_authors()
        push_notifications(followers)
        return serialize(item, user, trail)

    @staticmethod
    def update(user_id, completion_id, data, image):
        user = lock_participant(user_id)
        item = own_completion(user_id, completion_id)
        fields = completion_data(data)
        remove = data.get('remove_image', False)
        if not isinstance(remove, bool) or (remove and image):
            raise ValueError('Izaberite novu sliku ili uklanjanje postojeće.')
        photo = db.session.get(CompletionImage, completion_id)
        if image:
            content = encode_image(image, 1600)
            if photo:
                photo.content = content
            else:
                db.session.add(CompletionImage(completion_id=completion_id, content=content))
        elif remove and photo:
            db.session.delete(photo)
        for key, value in fields.items():
            setattr(item, key, value)
        item.updated_at = utcnow()
        db.session.commit()
        invalidate_authors()
        return serialize(item, user, db.session.get(Trail, item.trail_id))

    @staticmethod
    def delete(user_id, completion_id):
        lock_participant(user_id)
        db.session.delete(own_completion(user_id, completion_id))
        db.session.commit()
        invalidate_authors()

    @staticmethod
    def follow(user_id, trail_id, enabled):
        lock_participant(user_id)
        require_trail(trail_id, lock=True)
        existing = db.session.get(Follow, (user_id, trail_id))
        if enabled and not existing:
            db.session.add(Follow(user_id=user_id, trail_id=trail_id))
        elif not enabled and existing:
            db.session.delete(existing)
        db.session.commit()

    @staticmethod
    def mark_read(user_id, notification_id=None):
        if notification_id is not None:
            item = db.session.scalar(db.select(Notification).where(
                Notification.id == notification_id, Notification.user_id == user_id))
            if not item:
                raise AuthError('Obaveštenje nije pronađeno.', 404)
            if item.read_at is None:
                item.read_at = utcnow()
        else:
            db.session.execute(db.update(Notification).where(
                Notification.user_id == user_id, Notification.read_at.is_(None)
            ).values(read_at=utcnow()))
        db.session.commit()
        push_notifications([user_id])
