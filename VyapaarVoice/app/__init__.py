import logging
from flask import Flask
from app.database import init_db

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s [%(levelname)s] %(name)s: %(message)s'
)
logger = logging.getLogger('vyapaarvoice')


def create_app():
    """Application factory for VyapaarVoice."""
    app = Flask(__name__, template_folder='templates', static_folder='static')

    # Initialize SQLite database schema and seed data
    try:
        init_db(seed=True)
        logger.info("VyapaarVoice database initialized.")
    except Exception as e:
        logger.error("Failed to initialize database: %s", e)

    # Register Blueprints
    from app.routes.views import views_bp
    from app.routes.api import api_bp

    app.register_blueprint(views_bp)
    app.register_blueprint(api_bp)

    return app
