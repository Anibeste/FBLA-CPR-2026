"""Flask application factory for Byte-Sized Business Boost."""
import os
from flask import Flask
from flask_sqlalchemy import SQLAlchemy
from flask_login import LoginManager

db = SQLAlchemy()
DB_NAME = "bizboost.db"


def create_app():
    app = Flask(__name__, instance_relative_config=True)
    os.makedirs(app.instance_path, exist_ok=True)

    default_db_path      = os.path.join(app.instance_path, DB_NAME)
    default_upload_folder = os.path.join(app.root_path, "static", "uploads")

    app.config["SECRET_KEY"]                  = os.getenv("SECRET_KEY", "dev-secret-biz")
    app.config["SQLALCHEMY_DATABASE_URI"]     = os.getenv("DATABASE_URL", f"sqlite:///{default_db_path}")
    app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False
    app.config["UPLOAD_FOLDER"]               = os.getenv("UPLOAD_FOLDER", default_upload_folder)
    os.makedirs(app.config["UPLOAD_FOLDER"], exist_ok=True)

    db.init_app(app)

    from .views import views
    from .auth  import auth

    app.register_blueprint(views, url_prefix="/")
    app.register_blueprint(auth,  url_prefix="/")

    from .models import User
    with app.app_context():
        db.create_all()
        print("Database ready!")

    login_manager = LoginManager()
    login_manager.login_view = "auth.login"
    login_manager.init_app(app)

    @login_manager.user_loader
    def load_user(user_id):
        return User.query.get(int(user_id))

    return app
