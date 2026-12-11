import os
from flask import Flask
from .utils import fmt_time, block_style, seats_open, fill_risk

def create_app(config=None):
    app = Flask(__name__)
    app.config["SECRET_KEY"] = os.environ.get("SECRET_KEY", "dev-only-change-me")
    if config:
        app.config.update(config)

    app.jinja_env.filters["fmt_time"] = fmt_time
    app.jinja_env.globals["block_style"] = block_style
    app.jinja_env.globals["seats_open"] = seats_open
    app.jinja_env.globals["fill_risk"] = fill_risk

    from .routes import bp
    app.register_blueprint(bp)
    return app