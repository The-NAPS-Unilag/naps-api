from datetime import timedelta

from decouple import Csv, config


def _db_url(value):
    """Normalise a database URL so SQLAlchemy 2 accepts it.

    Hosts like Heroku, Render and some Neon/Supabase dashboards hand out
    ``postgres://`` URLs. SQLAlchemy 2 only knows ``postgresql://``.
    """
    if value and value.startswith("postgres://"):
        return "postgresql://" + value[len("postgres://"):]
    return value


# Origins that may call /api/* from a browser. Extra origins can be added with
# CORS_ORIGINS=https://a.example,https://b.example (comma separated).
DEFAULT_CORS_ORIGINS = [
    # Any port on localhost / 127.0.0.1, for local dev servers (vite, preview).
    r"^https?://(localhost|127\.0\.0\.1)(:\d+)?$",
    "https://naps-web-ten.vercel.app",
    "https://admin-dashboard-mu-inky-66.vercel.app",
]


class Base:
    SECRET_KEY = config("SECRET_KEY", default="dev-secret-change-me")
    SQLALCHEMY_DATABASE_URI = _db_url(config("DATABASE_URI", default=""))
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    # Neon and other serverless Postgres hosts drop idle connections.
    # pre_ping replaces dead pooled connections instead of failing a request.
    SQLALCHEMY_ENGINE_OPTIONS = {"pool_pre_ping": True, "pool_recycle": 280}

    JWT_SECRET_KEY = config("JWT_SECRET_KEY", default="dev-jwt-secret-change-me")
    JWT_ACCESS_TOKEN_EXPIRES = timedelta(days=7)
    # Tokens carry the numeric user id as "sub". PyJWT >= 2.10 rejects a
    # non-string sub unless this is off, which would log everyone out (422)
    # on the next dependency upgrade.
    JWT_VERIFY_SUB = False

    # Mail settings (Gmail SMTP by default)
    MAIL_SERVER = config("MAIL_SERVER", default="smtp.gmail.com")
    MAIL_PORT = config("MAIL_PORT", default=465, cast=int)
    MAIL_USE_TLS = config("MAIL_USE_TLS", default=False, cast=bool)
    MAIL_USE_SSL = config("MAIL_USE_SSL", default=True, cast=bool)
    MAIL_DEBUG = False
    MAIL_USERNAME = config("EMAIL_USER", default="")
    MAIL_PASSWORD = config("EMAIL_PASSWORD", default="")
    # Address emails come from. Defaults to the account that sends them.
    MAIL_DEFAULT_SENDER = config("MAIL_DEFAULT_SENDER", default=config("EMAIL_USER", default=""))

    # Cloudinary
    CLOUDINARY_CLOUD_NAME = config("CLOUDINARY_CLOUD_NAME", default="")
    CLOUDINARY_API_KEY = config("CLOUDINARY_API_KEY", default="")
    CLOUDINARY_API_SECRET = config("CLOUDINARY_API_SECRET", default="")

    # File uploads
    MAX_CONTENT_LENGTH = 5 * 1024 * 1024  # 5MB

    CORS_ORIGINS = DEFAULT_CORS_ORIGINS + [
        o.strip().rstrip("/")
        for o in config("CORS_ORIGINS", default="", cast=Csv())
        if o.strip()
    ]


class Development(Base):
    DEBUG = True


class Staging(Base):
    """Used by pytest and CI."""

    TESTING = True
    MAIL_SUPPRESS_SEND = True  # never send real email from tests
    # Emails still need a sender to be built (and recorded) when EMAIL_USER is unset, as in CI.
    MAIL_DEFAULT_SENDER = config("EMAIL_USER", default="naps-tests@example.com")
    SECRET_KEY = config("TEST_SECRET_KEY", default="test-secret")
    SQLALCHEMY_DATABASE_URI = _db_url(
        config("TEST_DATABASE_URI", default="postgresql://naps:naps@localhost:5432/naps_test")
    )
    # Tests run against a throwaway local database; no pooling tricks needed.
    SQLALCHEMY_ENGINE_OPTIONS = {}


class Production(Base):
    # Fall back to the plain variables so a single set of env vars works too.
    SECRET_KEY = config("PROD_SECRET_KEY", default=Base.SECRET_KEY)
    SQLALCHEMY_DATABASE_URI = _db_url(
        config("PROD_DATABASE_URI", default="") or Base.SQLALCHEMY_DATABASE_URI
    )


CONFIGS = {
    "development": "app.config.Development",
    "dev": "app.config.Development",
    "staging": "app.config.Staging",
    "testing": "app.config.Staging",
    "test": "app.config.Staging",
    "production": "app.config.Production",
    "prod": "app.config.Production",
}


def config_from_env():
    """Pick the config class from APP_ENV (or FLASK_ENV). Defaults to development."""
    name = config("APP_ENV", default="") or config("FLASK_ENV", default="development")
    return CONFIGS.get(name.strip().lower(), "app.config.Development")
