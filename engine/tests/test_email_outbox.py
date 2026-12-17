import unittest
from datetime import datetime, timedelta, timezone
from unittest.mock import patch
import uuid
from app import create_app
from app.extensions import db
from app.models import EmailNotification
from app.workers.email_worker import process_one


class EmailOutboxTests(unittest.TestCase):
    def test_retry_then_send(self):
        app = create_app()
        with app.app_context():
            # Run with the real email worker stopped to prevent competing delivery.
            item = EmailNotification(recipient=f'test-{uuid.uuid4().hex}@example.test',
                                     subject='Test', body='Test')
            db.session.add(item)
            db.session.commit()
            item_id = item.id
            try:
                with patch('app.workers.email_worker.send', side_effect=OSError('test')):
                    self.assertTrue(process_one(item_id))
                item = db.session.get(EmailNotification, item_id)
                self.assertIsNone(item.sent_at)
                self.assertEqual(item.attempts, 1)
                item.next_attempt_at = datetime.now(timezone.utc) - timedelta(seconds=1)
                db.session.commit()
                with patch('app.workers.email_worker.send') as smtp:
                    self.assertTrue(process_one(item_id))
                    smtp.assert_called_once()
                self.assertIsNotNone(db.session.get(EmailNotification, item_id).sent_at)
            finally:
                db.session.rollback()
                db.session.execute(db.delete(EmailNotification).where(EmailNotification.id == item_id))
                db.session.commit()
