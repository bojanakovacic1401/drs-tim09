from datetime import datetime, timezone
from app.extensions import db


def utcnow():
    return datetime.now(timezone.utc)


class Trail(db.Model):
    __tablename__ = 'trails'
    id = db.Column(db.Integer, primary_key=True)
    author_id = db.Column(db.Integer, db.ForeignKey('users.id', ondelete='CASCADE'), nullable=False, index=True)
    name = db.Column(db.String(160), nullable=False)
    mountain_range = db.Column(db.String(100), nullable=False, index=True)
    trail_type = db.Column(db.String(80), nullable=False)
    length_km = db.Column(db.Float, nullable=False)
    elevation_gain_m = db.Column(db.Integer, nullable=False)
    highest_point_m = db.Column(db.Integer, nullable=False)
    latitude = db.Column(db.Float, nullable=False)
    longitude = db.Column(db.Float, nullable=False)
    season = db.Column(db.String(120), nullable=False)
    departure_time = db.Column(db.String(80), nullable=False)
    duration_minutes = db.Column(db.Integer, nullable=False)
    difficulty = db.Column(db.String(16), nullable=False)
    group_size = db.Column(db.Integer, nullable=False)
    equipment = db.Column(db.Text, nullable=False)
    route_steps = db.Column(db.JSON, nullable=False)
    marked = db.Column(db.Boolean, nullable=False, default=False)
    water_source = db.Column(db.Boolean, nullable=False, default=False)
    mountain_hut = db.Column(db.Boolean, nullable=False, default=False)
    child_friendly = db.Column(db.Boolean, nullable=False, default=False)
    pets_allowed = db.Column(db.Boolean, nullable=False, default=False)
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utcnow)
    updated_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utcnow, onupdate=utcnow)
    __table_args__ = (
        db.CheckConstraint('length_km > 0 AND elevation_gain_m >= 0 AND highest_point_m >= 0 AND duration_minutes > 0 AND group_size > 0', name='valid_trail_dimensions'),
        db.CheckConstraint('latitude >= -90 AND latitude <= 90 AND longitude >= -180 AND longitude <= 180', name='valid_trail_coordinates'),
        db.CheckConstraint("difficulty IN ('EASY', 'MEDIUM', 'HARD')", name='valid_trail_difficulty'),
    )


class TrailImage(db.Model):
    __tablename__ = 'trail_images'
    trail_id = db.Column(db.Integer, db.ForeignKey('trails.id', ondelete='CASCADE'), primary_key=True)
    content = db.Column(db.LargeBinary, nullable=False)
