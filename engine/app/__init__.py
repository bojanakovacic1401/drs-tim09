from flask import Flask, jsonify
from flask_cors import CORS
from app.config import load_config
from app.extensions import db, migrate, socketio, init_redis, jwt


def create_app(test_config=None):
    app = Flask(__name__)
    app.config.from_mapping(load_config())
    if test_config:
        app.config.update(test_config)

    db.init_app(app)
    migrate.init_app(app, db)
    init_redis(app)
    jwt.init_app(app)
    CORS(app, resources={r'/api/*': {'origins': app.config['CLIENT_ORIGINS']}})
    queue = app.config['SOCKETIO_MESSAGE_QUEUE']
    # Reset a previous manager when a test creates an app without Redis pub/sub.
    socket_options = {'message_queue': queue}
    if not queue:
        socket_options['client_manager'] = None
    socketio.init_app(app, cors_allowed_origins=app.config['CLIENT_ORIGINS'], **socket_options)

    from app.blueprints.health.routes import health_bp
    app.register_blueprint(health_bp, url_prefix='/api')
    from app.blueprints.auth.routes import auth_bp
    from app.models import User
    from redis.exceptions import RedisError
    app.register_blueprint(auth_bp, url_prefix='/api/auth')

    from app.blueprints.users.routes import users_bp
    from app.blueprints.admin.routes import admin_bp
    from app.blueprints.admin.socket_events import register_socket_events
    from app.services.auth_service import AuthError
    from app.commands import create_admin, seed_demo_command
    app.register_blueprint(users_bp, url_prefix='/api/users')
    app.register_blueprint(admin_bp, url_prefix='/api/admin')
    from app.blueprints.trails.routes import trails_bp
    app.register_blueprint(trails_bp, url_prefix='/api/trails')
    from app.blueprints.activity.routes import activity_bp
    app.register_blueprint(activity_bp, url_prefix='/api')
    from app.blueprints.platform.routes import platform_bp
    app.register_blueprint(platform_bp, url_prefix='/api')
    register_socket_events()
    app.cli.add_command(create_admin)
    app.cli.add_command(seed_demo_command)
    app.config['MAX_CONTENT_LENGTH'] = 6 * 1024 * 1024

    @app.errorhandler(ValueError)
    def bad_value(error):
        return jsonify(message=str(error)), 400

    @app.errorhandler(AuthError)
    def denied(error):
        return jsonify(message=str(error)), error.status

    @app.errorhandler(413)
    def too_large(error):
        return jsonify(message='Fajl je prevelik.'), 413

    @app.errorhandler(RedisError)
    def redis_unavailable(error):
        return jsonify(message='Redis trenutno nije dostupan.'), 503

    @app.cli.command('init-db')
    def init_db():
        db.create_all()
        print('Database tables initialized.')

    return app
