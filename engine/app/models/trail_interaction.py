from app.extensions import db
from app.models.trail import utcnow


class Rating(db.Model):
    __tablename__ = 'trail_ratings'
    user_id = db.Column(db.Integer, db.ForeignKey('users.id', ondelete='CASCADE'), primary_key=True)
    trail_id = db.Column(db.Integer, db.ForeignKey('trails.id', ondelete='CASCADE'), primary_key=True, index=True)
    score = db.Column(db.Integer, nullable=False)
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utcnow)
    updated_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utcnow, onupdate=utcnow)
    __table_args__ = (db.CheckConstraint('score BETWEEN 1 AND 5', name='valid_rating_score'),)


class Favorite(db.Model):
    __tablename__ = 'trail_favorites'
    user_id = db.Column(db.Integer, db.ForeignKey('users.id', ondelete='CASCADE'), primary_key=True)
    trail_id = db.Column(db.Integer, db.ForeignKey('trails.id', ondelete='CASCADE'), primary_key=True, index=True)
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utcnow)


class Comment(db.Model):
    __tablename__ = 'trail_comments'
    id = db.Column(db.Integer, primary_key=True)
    trail_id = db.Column(db.Integer, db.ForeignKey('trails.id', ondelete='CASCADE'), nullable=False, index=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id', ondelete='CASCADE'), nullable=False, index=True)
    title = db.Column(db.String(160), nullable=False)
    text = db.Column(db.Text, nullable=False)
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utcnow)
    updated_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utcnow, onupdate=utcnow)


class CommentImage(db.Model):
    __tablename__ = 'comment_images'
    comment_id = db.Column(db.Integer, db.ForeignKey('trail_comments.id', ondelete='CASCADE'), primary_key=True)
    content = db.Column(db.LargeBinary, nullable=False)
