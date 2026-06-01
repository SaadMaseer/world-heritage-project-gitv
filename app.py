import logging

from flask import Flask, jsonify
from flask_cors import CORS
from werkzeug.middleware.proxy_fix import ProxyFix

from config import Config
from models.database import db
from routes.gdpr_routes import gdpr_bp

from routes.frontend_routes import frontend_bp
from routes.sites_routes import sites_bp
from routes.payment_routes import payment_bp
from routes.subscription_routes import subscription_bp
from routes.translation_routes import translation_bp
from routes.ai_routes import ai_bp
from routes.location_routes import location_bp
from routes.notification_routes import notification_bp, notification_api_bp
from bankid.bankid_routes import bankid_bp



def create_app(testing=False):
    app = Flask(
        __name__,
        static_folder="frontend",
        static_url_path="",
        template_folder="frontend",
    )

    app.config.from_object(Config)

    # Behind the PythonAnywhere proxy, honor the forwarded scheme/host so
    # request-derived URLs (Stripe redirects, landing links) use the real
    # https://*.pythonanywhere.com host instead of the internal http one.
    app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1, x_host=1)

    logging.basicConfig(
        level=logging.DEBUG if app.config.get("DEBUG") else logging.INFO,
        format="%(asctime)s %(levelname)s [%(name)s] %(message)s",
    )

    if testing:
        app.config["TESTING"] = True
        app.config["SQLALCHEMY_DATABASE_URI"] = "sqlite:///:memory:"

    CORS(app)

    db.init_app(app)

    app.register_blueprint(frontend_bp)
    app.register_blueprint(sites_bp, url_prefix="/api/sites")
    app.register_blueprint(payment_bp, url_prefix="/api/payments")
    app.register_blueprint(subscription_bp, url_prefix="/api/subscriptions")
    app.register_blueprint(translation_bp, url_prefix="/api/translation")
    app.register_blueprint(ai_bp, url_prefix="/api/ai")
    app.register_blueprint(location_bp, url_prefix="/api/location")
    app.register_blueprint(notification_bp, url_prefix="/api/notifications")
    app.register_blueprint(notification_api_bp, url_prefix="/api/notification")
    app.register_blueprint(gdpr_bp, url_prefix="/api/gdpr")
    app.register_blueprint(bankid_bp, url_prefix="/bankid")

    @app.get("/api/health")
    def health_check():
        return jsonify({
            "status": "ok",
            "message": "World Heritage Project backend is running"
        })

    with app.app_context():
        db.create_all()

    return app


app = create_app()


if __name__ == "__main__":
    app.run(debug=app.config["DEBUG"])
