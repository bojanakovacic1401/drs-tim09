from sqlalchemy import func
from app.extensions import db
from app.models import (Completion, CompletionImage, Follow, Notification, Trail,
                        User, Rating)


def completion_dict(item, user, trail, has_image):
    return dict(id=item.id, user_id=item.user_id, trail_id=item.trail_id,
                user={'id': user.id, 'first_name': user.first_name, 'last_name': user.last_name},
                trail={'id': trail.id, 'name': trail.name},
                completed_on=item.completed_on.isoformat(), duration_minutes=item.duration_minutes,
                distance_km=item.distance_km, weather=item.weather, has_image=has_image,
                created_at=item.created_at.isoformat(), updated_at=item.updated_at.isoformat())


def notification_dict(item):
    return dict(id=item.id, trail_id=item.trail_id, kind=item.kind, title=item.title, body=item.body,
                created_at=item.created_at.isoformat(), read_at=item.read_at.isoformat() if item.read_at else None)


class ActivityRepository:
    @staticmethod
    def completions(user_id=None, trail_id=None, limit=20, offset=0):
        query = db.select(Completion, User, Trail, CompletionImage.completion_id).join(
            User, User.id == Completion.user_id).join(Trail, Trail.id == Completion.trail_id).outerjoin(
            CompletionImage, CompletionImage.completion_id == Completion.id)
        if user_id is not None:
            query = query.where(Completion.user_id == user_id)
        if trail_id is not None:
            query = query.where(Completion.trail_id == trail_id)
        rows = db.session.execute(query.order_by(Completion.completed_on.desc(), Completion.id.desc()
                                                  ).offset(offset).limit(limit + 1)).all()
        return [completion_dict(c, u, t, image_id is not None) for c, u, t, image_id in rows[:limit]], len(rows) > limit

    @staticmethod
    def record(trail_id):
        row = db.session.execute(db.select(Completion, User, Trail, CompletionImage.completion_id).join(
            User, User.id == Completion.user_id).join(Trail, Trail.id == Completion.trail_id).outerjoin(
            CompletionImage, CompletionImage.completion_id == Completion.id).where(
            Completion.trail_id == trail_id).order_by(Completion.duration_minutes.asc(),
            Completion.completed_on.asc(), Completion.id.asc()).limit(1)).first()
        return completion_dict(*row[:3], row[3] is not None) if row else None

    @staticmethod
    def notifications(user_id, limit, offset):
        rows = db.session.scalars(db.select(Notification).where(Notification.user_id == user_id).order_by(
            Notification.id.desc()).offset(offset).limit(limit + 1)).all()
        unread = db.session.scalar(db.select(func.count()).select_from(Notification).where(
            Notification.user_id == user_id, Notification.read_at.is_(None)))
        return [notification_dict(n) for n in rows[:limit]], len(rows) > limit, unread

    @staticmethod
    def author_stats(user_id=None, limit=None, offset=0, session=None):
        trails = db.select(Trail.author_id, func.count(Trail.id).label('n')).group_by(Trail.author_id).subquery()
        ratings = db.select(Trail.author_id, func.avg(Rating.score).label('avg'),
                            func.count(Rating.score).label('n')).join(Rating, Rating.trail_id == Trail.id
                            ).group_by(Trail.author_id).subquery()
        summits = db.select(Completion.user_id, func.max(Trail.highest_point_m).label('highest')).join(
            Trail, Trail.id == Completion.trail_id).group_by(Completion.user_id).subquery()
        query = db.select(User, func.coalesce(trails.c.n, 0), func.coalesce(ratings.c.avg, 0),
                          func.coalesce(ratings.c.n, 0), summits.c.highest).outerjoin(
            trails, trails.c.author_id == User.id).outerjoin(ratings, ratings.c.author_id == User.id).outerjoin(
            summits, summits.c.user_id == User.id).where(User.role == 'AUTHOR')
        if user_id is not None:
            query = query.where(User.id == user_id)
        query = query.order_by(func.coalesce(ratings.c.avg, 0).desc(),
                               func.coalesce(ratings.c.n, 0).desc(), User.id.asc())
        if limit is not None:
            query = query.offset(offset).limit(limit)
        return [dict(id=u.id, first_name=u.first_name, last_name=u.last_name,
                     joined_at=u.created_at.isoformat(), trail_count=int(n),
                     average_rating=round(float(avg), 2), rating_count=int(count),
                     highest_summit_m=highest) for u, n, avg, count, highest in (session if session is not None else db.session).execute(query)]
