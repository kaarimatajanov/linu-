from flask import Flask
from flask_socketio import SocketIO
from .db import init_db
from .routes import bp
from .admin import admin_bp
import os

socketio = SocketIO()

def create_app():
    app = Flask(__name__, instance_relative_config=True)
    app.config['SECRET_KEY'] = 'messenger-pro-secret-key'
    app.config['DATABASE'] = app.instance_path + '/messenger.db'
    app.config['UPLOAD_FOLDER'] = os.path.join(app.root_path, 'static', 'uploads')
    os.makedirs(app.instance_path, exist_ok=True)
    os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)
    init_db(app.config['DATABASE'])
    app.register_blueprint(bp)
    app.register_blueprint(admin_bp, url_prefix='/admin')
    socketio.init_app(app, cors_allowed_origins='*', async_mode='eventlet')
    from . import sockets
    return app
