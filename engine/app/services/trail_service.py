from app.extensions import db
from app.models import Trail, TrailImage, Rating, Favorite, Comment, CommentImage, EmailNotification
from app.repositories.trail_repository import TrailRepository, serialize_comment
from app.repositories.user_repository import UserRepository
from app.services.auth_service import AuthError
from app.services.trail_validation import trail_data, rating_data, comment_data
from app.services.image_service import encode_image
from app.services.trail_cache import invalidate_trails
from app.services.author_cache import invalidate_authors
from app.services.weather_service import invalidate_coordinates


def require_trail(trail_id, lock=False):
    trail = TrailRepository.get(trail_id, lock=lock)
    if not trail:
        raise AuthError('Staza nije pronađena.', 404)
    return trail


def lock_actor(user_id, roles):
    user = UserRepository.lock_nonkey(user_id)
    if not user or user.role not in roles:
        raise AuthError('Nemate dozvolu za ovu operaciju.', 403)
    return user


def commit_and_invalidate():
    db.session.commit()
    invalidate_trails()
    invalidate_authors()


class TrailService:
    @staticmethod
    def create(user_id, data, image):
        lock_actor(user_id, ('AUTHOR',))
        fields = trail_data(data)
        content = encode_image(image, 1600)
        trail = Trail(author_id=user_id, **fields)
        db.session.add(trail)
        db.session.flush()
        db.session.add(TrailImage(trail_id=trail.id, content=content))
        commit_and_invalidate()
        return TrailRepository.detail(trail.id, user_id)

    @staticmethod
    def owned(user_id, trail_id):
        lock_actor(user_id, ('AUTHOR',))
        trail = require_trail(trail_id, lock=True)
        if trail.author_id != user_id:
            raise AuthError('Samo autor ove staze može menjati ili brisati stazu.', 403)
        return trail

    @staticmethod
    def update(user_id, trail_id, data, image):
        trail = TrailService.owned(user_id, trail_id)
        fields = trail_data(data)
        old_coordinates = (trail.latitude, trail.longitude)
        new_coordinates = (fields['latitude'], fields['longitude'])
        if image:
            content = encode_image(image, 1600)
            current = db.session.get(TrailImage, trail_id)
            if current:
                current.content = content
            else:
                db.session.add(TrailImage(trail_id=trail_id, content=content))
        for name, value in fields.items():
            setattr(trail, name, value)
        # Even a photo-only change is visible to the client after refresh.
        from app.models.trail import utcnow
        trail.updated_at = utcnow()
        commit_and_invalidate()
        if old_coordinates != new_coordinates:
            invalidate_coordinates(*old_coordinates)
            invalidate_coordinates(*new_coordinates)
        return TrailRepository.detail(trail_id, user_id)

    @staticmethod
    def delete(user_id, trail_id):
        db.session.delete(TrailService.owned(user_id, trail_id))
        commit_and_invalidate()

    @staticmethod
    def detail(trail_id, user_id):
        data = TrailRepository.detail(trail_id, user_id)
        if data is None:
            raise AuthError('Staza nije pronađena.', 404)
        return data

    @staticmethod
    def rate(user_id, trail_id, data):
        lock_actor(user_id, ('AUTHOR', 'HIKER'))
        trail = require_trail(trail_id, lock=True)
        if trail.author_id == user_id:
            raise AuthError('Ne možete oceniti sopstvenu stazu.', 403)
        score = rating_data(data)
        existing = db.session.get(Rating, (user_id, trail_id))
        if existing:
            existing.score = score
        else:
            db.session.add(Rating(user_id=user_id, trail_id=trail_id, score=score))
        commit_and_invalidate()
        return TrailRepository.detail(trail_id, user_id)

    @staticmethod
    def remove_rating(user_id, trail_id):
        lock_actor(user_id, ('AUTHOR', 'HIKER'))
        require_trail(trail_id, lock=True)
        existing = db.session.get(Rating, (user_id, trail_id))
        if existing:
            db.session.delete(existing)
            commit_and_invalidate()
        return TrailRepository.detail(trail_id, user_id)

    @staticmethod
    def favorite(user_id, trail_id, enabled):
        lock_actor(user_id, ('AUTHOR', 'HIKER'))
        require_trail(trail_id, lock=True)
        existing = db.session.get(Favorite, (user_id, trail_id))
        if enabled and not existing:
            db.session.add(Favorite(user_id=user_id, trail_id=trail_id))
            commit_and_invalidate()
        elif not enabled and existing:
            db.session.delete(existing)
            commit_and_invalidate()
        return TrailRepository.detail(trail_id, user_id)

    @staticmethod
    def add_comment(user_id, trail_id, data, image):
        user = lock_actor(user_id, ('AUTHOR', 'HIKER'))
        trail = require_trail(trail_id, lock=True)
        fields = comment_data(data)
        content = encode_image(image, 1600) if image else None
        comment = Comment(user_id=user_id, trail_id=trail_id, **fields)
        db.session.add(comment)
        db.session.flush()
        if content:
            db.session.add(CommentImage(comment_id=comment.id, content=content))
        author = UserRepository.by_id(trail.author_id)
        db.session.add(EmailNotification(
            recipient=author.email, subject='Novi komentar na stazi',
            body=f'{user.first_name} {user.last_name} je ostavio/la komentar na stazi {trail.name}.\n\n'
                 f'{comment.title}\n{comment.text}'))
        commit_and_invalidate()
        return serialize_comment(comment, user, content is not None)

    @staticmethod
    def owned_comment(user_id, trail_id, comment_id):
        user = lock_actor(user_id, ('AUTHOR', 'HIKER'))
        require_trail(trail_id, lock=True)
        item = db.session.get(Comment, comment_id)
        if not item or item.trail_id != trail_id:
            raise AuthError('Komentar nije pronađen.', 404)
        if item.user_id != user_id:
            raise AuthError('Možete menjati samo svoj komentar.', 403)
        return item, user

    @staticmethod
    def update_comment(user_id, trail_id, comment_id, data, image):
        item, user = TrailService.owned_comment(user_id, trail_id, comment_id)
        fields = comment_data(data)
        remove_image = data.get('remove_image', False)
        if not isinstance(remove_image, bool) or (remove_image and image):
            raise ValueError('Izaberite novu sliku ili uklanjanje postojeće.')
        current = db.session.get(CommentImage, comment_id)
        has_image = current is not None
        if image:
            content = encode_image(image, 1600)
            if current:
                current.content = content
            else:
                db.session.add(CommentImage(comment_id=comment_id, content=content))
            has_image = True
        elif remove_image and current:
            db.session.delete(current)
            has_image = False
        item.title = fields['title']
        item.text = fields['text']
        from app.models.trail import utcnow
        item.updated_at = utcnow()
        commit_and_invalidate()
        return serialize_comment(item, user, has_image)

    @staticmethod
    def delete_comment(user_id, trail_id, comment_id):
        item, _ = TrailService.owned_comment(user_id, trail_id, comment_id)
        db.session.delete(item)
        commit_and_invalidate()
