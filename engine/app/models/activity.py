from app.extensions import db
from app.models.trail import utcnow


class Completion(db.Model):
    __tablename__ = 'trail_completions'
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id', ondelete='CASCADE'), nullable=False, index=True)
    trail_id = db.Column(db.Integer, db.ForeignKey('trails.id', ondelete='CASCADE'), nullable=False, index=True)
    completed_on = db.Column(db.Date, nullable=False)
    duration_minutes = db.Column(db.Integer, nullable=False)
    distance_km = db.Column(db.Float, nullable=False)
    weather = db.Column(db.String(16), nullable=False)
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utcnow)
    updated_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utcnow, onupdate=utcnow)
    __table_args__ = (
        db.CheckConstraint('duration_minutes > 0 AND distance_km > 0', name='valid_completion_values'),
        db.CheckConstraint("weather IN ('SUNNY', 'CLOUDY', 'RAIN', 'SNOW', 'FOG')", name='valid_completion_weather'),
        db.Index('ix_completion_trail_record', 'trail_id', 'duration_minutes', 'completed_on', 'id'),
    )


class CompletionImage(db.Model):
    __tablename__ = 'completion_images'
    completion_id = db.Column(db.Integer, db.ForeignKey('trail_completions.id', ondelete='CASCADE'), primary_key=True)
    content = db.Column(db.LargeBinary, nullable=False)


class Follow(db.Model):
    __tablename__ = 'trail_follows'
    user_id = db.Column(db.Integer, db.ForeignKey('users.id', ondelete='CASCADE'), primary_key=True)
    trail_id = db.Column(db.Integer, db.ForeignKey('trails.id', ondelete='CASCADE'), primary_key=True, index=True)
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utcnow)


class Notification(db.Model):
    __tablename__ = 'notifications'
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id', ondelete='CASCADE'), nullable=False, index=True)
    trail_id = db.Column(db.Integer, db.ForeignKey('trails.id', ondelete='SET NULL'))
    kind = db.Column(db.String(32), nullable=False)
    title = db.Column(db.String(200), nullable=False)
    body = db.Column(db.Text, nullable=False)
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utcnow)
    read_at = db.Column(db.DateTime(timezone=True))
