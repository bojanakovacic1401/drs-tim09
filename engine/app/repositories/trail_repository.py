from sqlalchemy import func, or_
from app.extensions import db
from app.models import Trail, TrailImage, User, Rating, Favorite, Comment, CommentImage


def public_user(user):
    return {'id': user.id, 'first_name': user.first_name, 'last_name': user.last_name}


def trail_dict(trail, author, avg, ratings, favorites, comments):
    return {
        key: getattr(trail, key) for key in (
            'id', 'author_id', 'name', 'mountain_range', 'trail_type', 'length_km',
            'elevation_gain_m', 'highest_point_m', 'latitude', 'longitude', 'season',
            'departure_time', 'duration_minutes', 'difficulty', 'group_size',
            'equipment', 'route_steps', 'marked', 'water_source', 'mountain_hut',
            'child_friendly', 'pets_allowed')
    } | {
        'author': public_user(author),
        'average_rating': round(float(avg), 2), 'rating_count': int(ratings),
        'favorite_count': int(favorites), 'comment_count': int(comments),
        'created_at': trail.created_at.isoformat(), 'updated_at': trail.updated_at.isoformat(),
    }


class TrailRepository:
    @staticmethod
    def get(trail_id, lock=False):
        query = db.select(Trail).where(Trail.id == trail_id)
        if lock:
            query = query.with_for_update().execution_options(populate_existing=True)
        return db.session.scalar(query)

    @staticmethod
    def query():
        ratings = db.select(Rating.trail_id, func.avg(Rating.score).label('avg'),
                            func.count().label('count')).group_by(Rating.trail_id).subquery()
        favorites = db.select(Favorite.trail_id, func.count().label('count')).group_by(Favorite.trail_id).subquery()
        comments = db.select(Comment.trail_id, func.count().label('count')).group_by(Comment.trail_id).subquery()
        return db.select(Trail, User, func.coalesce(ratings.c.avg, 0).label('avg'),
                         func.coalesce(ratings.c.count, 0).label('ratings'),
                         func.coalesce(favorites.c.count, 0).label('favorites'),
                         func.coalesce(comments.c.count, 0).label('comments')
                         ).join(User, User.id == Trail.author_id).outerjoin(
            ratings, ratings.c.trail_id == Trail.id).outerjoin(
            favorites, favorites.c.trail_id == Trail.id).outerjoin(
            comments, comments.c.trail_id == Trail.id)

    @staticmethod
    def list(user_id, search='', difficulty=None, scope='all', limit=20, offset=0):
        query = TrailRepository.query()
        if search:
            pattern = '%' + search.replace('\\', '\\\\').replace('%', '\\%').replace('_', '\\_') + '%'
            query = query.where(or_(Trail.name.ilike(pattern, escape='\\'),
                                    Trail.mountain_range.ilike(pattern, escape='\\')))
        if difficulty:
            query = query.where(Trail.difficulty == difficulty)
        if scope == 'mine':
            query = query.where(Trail.author_id == user_id)
        if scope == 'favorites':
            query = query.where(db.select(Favorite.trail_id).where(
                Favorite.user_id == user_id, Favorite.trail_id == Trail.id).exists())
        rows = db.session.execute(query.order_by(Trail.created_at.desc(), Trail.id.desc()).offset(offset).limit(limit + 1)).all()
        return [trail_dict(*row) for row in rows[:limit]], len(rows) > limit

    @staticmethod
    def detail(trail_id, user_id):
        row = db.session.execute(TrailRepository.query().where(Trail.id == trail_id)).one_or_none()
        if not row:
            return None
        data = trail_dict(*row)
        score = db.session.get(Rating, (user_id, trail_id))
        data['my_rating'] = score.score if score else None
        data['is_favorite'] = db.session.get(Favorite, (user_id, trail_id)) is not None
        return data

    @staticmethod
    def popular(limit=10):
        query = TrailRepository.query().order_by(
            db.text('avg DESC'), db.text('favorites DESC'), db.text('ratings DESC'),
            Trail.id.desc()).limit(limit)
        return [trail_dict(*row) for row in db.session.execute(query).all()]

    @staticmethod
    def comments(trail_id, limit=20, offset=0):
        query = db.select(Comment, User, CommentImage.comment_id).join(User, User.id == Comment.user_id
             ).outerjoin(CommentImage, CommentImage.comment_id == Comment.id
             ).where(Comment.trail_id == trail_id).order_by(Comment.created_at.desc(), Comment.id.desc())
        rows = db.session.execute(query.offset(offset).limit(limit + 1)).all()
        return [serialize_comment(c, u, image_id is not None) for c, u, image_id in rows[:limit]], len(rows) > limit


def serialize_comment(comment, author, has_image):
    return {'id': comment.id, 'trail_id': comment.trail_id, 'user_id': comment.user_id,
            'author': public_user(author), 'title': comment.title, 'text': comment.text,
            'has_image': has_image, 'created_at': comment.created_at.isoformat(),
            'updated_at': comment.updated_at.isoformat()}
