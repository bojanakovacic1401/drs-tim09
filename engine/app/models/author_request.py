from datetime import datetime, timezone
from app.extensions import db


class AuthorRequest(db.Model):
    __tablename__ = 'author_requests'
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id', ondelete='CASCADE'), nullable=False, index=True)
    status = db.Column(db.String(16), nullable=False, default='PENDING')
    reason = db.Column(db.String(1000))
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=lambda: datetime.now(timezone.utc))
    decided_at = db.Column(db.DateTime(timezone=True))
    __table_args__ = (
        db.CheckConstraint("status IN ('PENDING', 'APPROVED', 'REJECTED')", name='valid_request_status'),
        db.Index('unique_pending_author_request', 'user_id', unique=True,
                 postgresql_where=db.text("status = 'PENDING'")),
    )

    def to_dict(self):
        return dict(id=self.id, user_id=self.user_id, status=self.status,
                    reason=self.reason, created_at=self.created_at.isoformat(),
                    decided_at=self.decided_at.isoformat() if self.decided_at else None)
