"""Periodic forecast checks run outside the web server process."""
import argparse
import json
import time
from app.extensions import db
from app.services.weather_alert_service import run_cycle


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--once', action='store_true', help='Check followed trails once and exit.')
    args = parser.parse_args()
    from run import app
    while True:
        with app.app_context():
            try:
                print(json.dumps(run_cycle()), flush=True)
            except Exception as exc:
                db.session.rollback()
                print(f'Weather worker: {type(exc).__name__}', flush=True)
        if args.once:
            break
        time.sleep(app.config['WEATHER_CHECK_INTERVAL_SECONDS'])


if __name__ == '__main__':
    main()
