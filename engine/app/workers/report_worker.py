"""Durable PDF jobs, leased by one worker and recoverable after a process crash."""
import argparse
import time
import uuid
from datetime import timedelta
from sqlalchemy import or_, and_
from flask import current_app
from app.extensions import db
from app.models import ReportJob
from app.models.trail import utcnow
from app.repositories.report_repository import statistics
from app.services.report_pdf import build_pdf


def process_one(job_id=None):
    now = utcnow()
    query = db.select(ReportJob).where(ReportJob.attempts < 3, or_(
        and_(ReportJob.status == 'PENDING', ReportJob.next_attempt_at <= now),
        and_(ReportJob.status == 'PROCESSING', ReportJob.lease_until <= now)))
    if job_id:
        query = query.where(ReportJob.id == str(job_id))
    item = db.session.scalar(query.order_by(ReportJob.created_at).limit(1).with_for_update(skip_locked=True))
    if item is None:
        # A worker that crashed on its final attempt must not leave PROCESSING forever.
        db.session.execute(db.update(ReportJob).where(ReportJob.status == 'PROCESSING',
            ReportJob.lease_until <= now, ReportJob.attempts >= 3).values(
                status='FAILED', finished_at=now, error='Obrada je prekinuta. Generišite novi izveštaj.', lease_token=None, lease_until=None))
        db.session.commit()
        return False
    item.status, item.started_at, item.error = 'PROCESSING', now, None
    item.attempts += 1
    item.lease_token = uuid.uuid4().hex
    item.lease_until = now + timedelta(seconds=current_app.config['REPORT_LEASE_SECONDS'])
    report_id, token, attempt = item.id, item.lease_token, item.attempts
    db.session.commit()
    try:
        content = build_pdf(statistics())
    except Exception as exc:
        current_app.logger.warning('Report generation failed: %s', type(exc).__name__)
        values = dict(status='PENDING' if attempt < 3 else 'FAILED', lease_token=None, lease_until=None,
                      next_attempt_at=utcnow() + timedelta(seconds=10 * attempt),
                      error='Generisanje nije uspelo. Pokušaj će biti ponovljen.' if attempt < 3 else 'Generisanje nije uspelo. Generišite novi izveštaj.',
                      finished_at=utcnow() if attempt >= 3 else None)
    else:
        values = dict(status='DONE', pdf_content=content, finished_at=utcnow(), error=None, lease_token=None, lease_until=None)
    db.session.execute(db.update(ReportJob).where(ReportJob.id == report_id,
        ReportJob.status == 'PROCESSING', ReportJob.lease_token == token).values(**values))
    db.session.commit()
    return True


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--once', action='store_true', help='Process one available PDF job and exit.')
    args = parser.parse_args()
    from run import app
    while True:
        with app.app_context():
            try:
                worked = process_one()
            except Exception as exc:
                db.session.rollback()
                print(f'Report worker: {type(exc).__name__}', flush=True)
                worked = False
        if args.once:
            break
        if not worked:
            time.sleep(3)


if __name__ == '__main__':
    main()
