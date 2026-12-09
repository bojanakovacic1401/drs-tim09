from flask import Flask
from flask_cors import CORS
from app.config import load_config
from app.extensions import db, migrate, socketio, init_redis


def create_app():
    app = Flask(__name__)
    app.config.from_mapping(load_config())

    db.init_app(app)
    migrate.init_app(app, db)
    init_redis(app)
    CORS(app, resources={r'/api/*': {'origins': app.config['CLIENT_ORIGINS']}})
    socketio.init_app(app, cors_allowed_origins=app.config['CLIENT_ORIGINS'])

    from app.blueprints.health.routes import health_bp
    app.register_blueprint(health_bp, url_prefix='/api')
    return app
