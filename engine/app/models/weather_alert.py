from app.extensions import db
from app.models.trail import utcnow


class WeatherAlert(db.Model):
    __tablename__ = 'weather_alerts'
    id = db.Column(db.Integer, primary_key=True)
    trail_id = db.Column(db.Integer, db.ForeignKey('trails.id', ondelete='CASCADE'), nullable=False, index=True)
    event_key = db.Column(db.String(160), nullable=False)
    kind = db.Column(db.String(32), nullable=False)
    event_at = db.Column(db.DateTime(timezone=True), nullable=False)
    forecast_at = db.Column(db.DateTime(timezone=True), nullable=False)
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utcnow)
    __table_args__ = (db.UniqueConstraint('trail_id', 'event_key', name='unique_trail_weather_event'),)
