from app.extensions import db


class ProfileImage(db.Model):
    __tablename__ = 'profile_images'
    user_id = db.Column(db.Integer, db.ForeignKey('users.id', ondelete='CASCADE'), primary_key=True)
    content = db.Column(db.LargeBinary, nullable=False)
