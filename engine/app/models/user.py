from datetime import datetime, timezone
from werkzeug.security import generate_password_hash, check_password_hash
from app.extensions import db


class User(db.Model):
    __tablename__ = 'users'
    id = db.Column(db.Integer, primary_key=True)
    first_name = db.Column(db.String(80), nullable=False)
    last_name = db.Column(db.String(80), nullable=False)
    email = db.Column(db.String(254), unique=True, nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)
    birth_date = db.Column(db.Date, nullable=False)
    gender = db.Column(db.String(32), nullable=False)
    country = db.Column(db.String(100), nullable=False)
    street = db.Column(db.String(150), nullable=False)
    street_number = db.Column(db.String(20), nullable=False)
    role = db.Column(db.String(16), nullable=False, default='HIKER')
    created_at = db.Column(db.DateTime(timezone=True), nullable=False,
                           default=lambda: datetime.now(timezone.utc))
    __table_args__ = (db.CheckConstraint("role IN ('HIKER', 'AUTHOR', 'ADMIN')", name='valid_user_role'),)

    def set_password(self, password):
        self.password_hash = generate_password_hash(password)

    def verify_password(self, password):
        return check_password_hash(self.password_hash, password)

    def to_dict(self):
        return {key: getattr(self, key) for key in (
            'id', 'first_name', 'last_name', 'email', 'gender', 'country',
            'street', 'street_number', 'role')} | {
            'birth_date': self.birth_date.isoformat(),
            'created_at': self.created_at.isoformat(),
        }
