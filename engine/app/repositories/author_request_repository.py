from app.extensions import db
from app.models import AuthorRequest, User


class AuthorRequestRepository:
    @staticmethod
    def for_user(user_id):
        return db.session.scalars(db.select(AuthorRequest).where(
            AuthorRequest.user_id == user_id).order_by(AuthorRequest.id.desc())).all()

    @staticmethod
    def pending(user_id):
        return db.session.scalar(db.select(AuthorRequest).where(
            AuthorRequest.user_id == user_id, AuthorRequest.status == 'PENDING'))

    @staticmethod
    def admin_list(status=None):
        query = db.select(AuthorRequest, User).join(User, User.id == AuthorRequest.user_id)
        if status:
            query = query.where(AuthorRequest.status == status)
        return db.session.execute(query.order_by(AuthorRequest.id.desc())).all()

    @staticmethod
    def by_id(request_id):
        return db.session.get(AuthorRequest, request_id)
