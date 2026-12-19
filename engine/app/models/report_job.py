import uuid
from app.extensions import db
from app.models.trail import utcnow


class ReportJob(db.Model):
    __tablename__ = 'report_jobs'
    id = db.Column(db.String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    user_id = db.Column(db.Integer, db.ForeignKey('users.id', ondelete='CASCADE'), nullable=False, index=True)
    status = db.Column(db.String(16), nullable=False, default='PENDING', index=True)
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utcnow)
    started_at = db.Column(db.DateTime(timezone=True))
    finished_at = db.Column(db.DateTime(timezone=True))
    next_attempt_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utcnow)
    attempts = db.Column(db.Integer, nullable=False, default=0)
    lease_token = db.Column(db.String(32))
    lease_until = db.Column(db.DateTime(timezone=True))
    error = db.Column(db.String(240))
    pdf_content = db.Column(db.LargeBinary)
    __table_args__ = (
        db.CheckConstraint("status IN ('PENDING', 'PROCESSING', 'DONE', 'FAILED')", name='valid_report_status'),
    )

    def to_dict(self):
        return dict(id=self.id, status=self.status, created_at=self.created_at.isoformat(),
                    started_at=self.started_at.isoformat() if self.started_at else None,
                    finished_at=self.finished_at.isoformat() if self.finished_at else None,
                    error=self.error)
