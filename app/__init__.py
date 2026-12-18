
import os
import secrets

from flask import Flask


def create_app(test_config=None):

    app = Flask(
        __name__,
        instance_relative_config=True
    )

    app.config.from_mapping(
        DATABASE=os.path.join(
            app.instance_path,
            "inventory.db"
        ),
        SECRET_KEY=(
            os.environ.get("INVENTORY_SECRET_KEY")
            or secrets.token_hex(32)
        )
    )

    # Apply configuration overrides for testing.
    if test_config is not None:
        app.config.update(test_config)

    # Ensure the instance directory exists.
    os.makedirs(
        app.instance_path,
        exist_ok=True
    )

    # Initialize database services.
    from app.models import init_app

    init_app(app)

    # Register application routes.
    from app.routes import register_routes

    register_routes(app)

    return app
