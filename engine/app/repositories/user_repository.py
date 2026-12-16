from app.extensions import db
from app.models import User


class UserRepository:
    @staticmethod
    def by_email(email):
        return db.session.scalar(db.select(User).where(User.email == email))

    @staticmethod
    def by_id(user_id):
        return db.session.get(User, user_id)

    @staticmethod
    def create(user):
        db.session.add(user)
        db.session.commit()
        return user
