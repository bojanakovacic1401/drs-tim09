from flask import current_app
from app.extensions import db
from app.models import ReportJob
from app.repositories.user_repository import UserRepository
from app.services.auth_service import AuthError


def create_report(user_id):
    user = UserRepository.lock_nonkey(user_id)
    if not user or user.role != 'ADMIN':
        raise AuthError('Potrebna je uloga administratora.', 403)
    existing = db.session.scalar(db.select(ReportJob).where(
        ReportJob.user_id == user_id, ReportJob.status.in_(('PENDING', 'PROCESSING'))).order_by(ReportJob.created_at).limit(1))
    if existing:
        db.session.commit()
        return existing
    item = ReportJob(user_id=user_id)
    db.session.add(item)
    db.session.commit()
    return item


def list_reports(user_id, limit, offset):
    # Avoid loading stored PDF blobs when polling the job list.
    from sqlalchemy.orm import defer
    rows = db.session.scalars(db.select(ReportJob).options(defer(ReportJob.pdf_content)).where(
        ReportJob.user_id == user_id).order_by(ReportJob.created_at.desc(), ReportJob.id.desc()
        ).offset(offset).limit(limit + 1)).all()
    return [r.to_dict() for r in rows[:limit]], len(rows) > limit


def own_report(user_id, report_id):
    item = db.session.scalar(db.select(ReportJob).where(ReportJob.id == str(report_id), ReportJob.user_id == user_id))
    if not item:
        raise AuthError('Izveštaj nije pronađen.', 404)
    return item
