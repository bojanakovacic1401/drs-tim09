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

    @staticmethod
    def all():
        return db.session.scalars(db.select(User).order_by(User.id)).all()

    @staticmethod
    def lock(user_id):
        return db.session.scalar(db.select(User).where(User.id == user_id).with_for_update()
                                 .execution_options(populate_existing=True))

    @staticmethod
    def lock_nonkey(user_id):
        return db.session.scalar(db.select(User).where(User.id == user_id).with_for_update(key_share=True)
                                 .execution_options(populate_existing=True))
