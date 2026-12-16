from flask import Flask
from flask_cors import CORS
from app.config import load_config
from app.extensions import db, migrate, socketio, init_redis, jwt


def create_app():
    app = Flask(__name__)
    app.config.from_mapping(load_config())

    db.init_app(app)
    migrate.init_app(app, db)
    init_redis(app)
    jwt.init_app(app)
    CORS(app, resources={r'/api/*': {'origins': app.config['CLIENT_ORIGINS']}})
    socketio.init_app(app, cors_allowed_origins=app.config['CLIENT_ORIGINS'])

    from app.blueprints.health.routes import health_bp
    app.register_blueprint(health_bp, url_prefix='/api')
    from app.blueprints.auth.routes import auth_bp
    from app.models import User
    from redis.exceptions import RedisError
    from flask import jsonify
    app.register_blueprint(auth_bp, url_prefix='/api/auth')

    @app.errorhandler(RedisError)
    def redis_unavailable(error):
        return jsonify(message='Redis trenutno nije dostupan.'), 503

    @app.cli.command('init-db')
    def init_db():
        db.create_all()
        print('Database tables initialized.')

    return app
