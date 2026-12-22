from app.extensions import db
from app.models.trail import utcnow


class DemoDataset(db.Model):
    __tablename__ = 'demo_datasets'
    key = db.Column(db.String(80), primary_key=True)
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utcnow)
    summary = db.Column(db.JSON, nullable=False)
