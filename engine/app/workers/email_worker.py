"""Independent Engine worker: durable outbox, SMTP and retry with backoff."""
import os
import smtplib
import ssl
import time
from datetime import datetime, timedelta, timezone
from email.message import EmailMessage
from app.extensions import db
from app.models import EmailNotification


def send(item):
    msg = EmailMessage()
    msg['From'] = os.getenv('SMTP_FROM', 'platforma@example.test')
    msg['To'] = item.recipient
    msg['Subject'] = item.subject
    msg.set_content(item.body)
    host = os.getenv('SMTP_HOST', 'mailpit')
    port = int(os.getenv('SMTP_PORT', '1025'))
    use_ssl = os.getenv('SMTP_SSL', 'false').lower() == 'true'
    smtp_class = smtplib.SMTP_SSL if use_ssl else smtplib.SMTP
    kwargs = {'context': ssl.create_default_context()} if use_ssl else {}
    with smtp_class(host, port, timeout=10, **kwargs) as smtp:
        if not use_ssl and os.getenv('SMTP_TLS', 'false').lower() == 'true':
            smtp.starttls(context=ssl.create_default_context())
        username = os.getenv('SMTP_USERNAME')
        if username:
            smtp.login(username, os.environ['SMTP_PASSWORD'])
        smtp.send_message(msg)


def process_one(notification_id=None):
    now = datetime.now(timezone.utc)
    query = db.select(EmailNotification).where(
        EmailNotification.sent_at.is_(None), EmailNotification.next_attempt_at <= now)
    if notification_id is not None:
        query = query.where(EmailNotification.id == notification_id)
    item = db.session.scalar(query.order_by(EmailNotification.id).limit(1).with_for_update(skip_locked=True))
    if item is None:
        db.session.rollback()
        return False
    item.attempts += 1
    try:
        send(item)
    except Exception as exc:
        # Durable retry: don't print mail credentials or message body.
        print(f'Mail #{item.id}: retry after {type(exc).__name__}', flush=True)
        item.next_attempt_at = now + timedelta(seconds=min(300, 5 * 2 ** min(item.attempts, 6)))
    else:
        item.sent_at = datetime.now(timezone.utc)
        print(f'Mail #{item.id}: delivered to SMTP', flush=True)
    db.session.commit()
    return True


def main():
    from run import app
    while True:
        with app.app_context():
            try:
                worked = process_one()
            except Exception as exc:
                db.session.rollback()
                print(f'Email worker: {type(exc).__name__}', flush=True)
                worked = False
        if not worked:
            time.sleep(3)


if __name__ == '__main__':
    main()
