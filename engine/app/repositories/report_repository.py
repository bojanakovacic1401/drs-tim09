from sqlalchemy import func
from sqlalchemy.orm import Session
from app.extensions import db
from app.models import User, Trail, Completion
from app.models.trail import utcnow
from app.repositories.activity_repository import ActivityRepository


def statistics():
    # All aggregates are read from one PostgreSQL repeatable-read snapshot.
    with db.engine.connect().execution_options(isolation_level='REPEATABLE READ') as connection:
        with Session(bind=connection) as session:
            roles = dict(session.execute(db.select(User.role, func.count()).group_by(User.role)).all())
            trails = session.scalar(db.select(func.count()).select_from(Trail))
            completions = session.scalar(db.select(func.count()).select_from(Completion))
            ranges = db.select(func.min(func.trim(Trail.mountain_range)).label('name'),
                               func.count(Completion.id).label('visits')).join(
                                   Completion, Completion.trail_id == Trail.id).group_by(
                                   func.lower(func.trim(Trail.mountain_range))).order_by(
                                   func.count(Completion.id).desc(), func.lower(func.trim(Trail.mountain_range)))
            row = session.execute(ranges.limit(1)).first()
            authors = ActivityRepository.author_stats(limit=5, session=session)
            return dict(generated_at=utcnow().isoformat(),
                        counts=dict(users=roles.get('HIKER', 0) + roles.get('AUTHOR', 0),
                                    hikers=roles.get('HIKER', 0), authors=roles.get('AUTHOR', 0),
                                    trails=trails, completions=completions),
                        top_authors=authors,
                        most_visited_range=dict(name=row.name, completions=row.visits) if row else None)
