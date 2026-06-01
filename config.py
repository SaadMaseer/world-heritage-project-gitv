import os
from dotenv import load_dotenv

load_dotenv()


class Config:
    # basic Flask setup
    SECRET_KEY = os.getenv("SECRET_KEY", "dev-secret-key-change-later")
    DEBUG = os.getenv("FLASK_DEBUG", "False").lower() == "true"

    # database
    SQLALCHEMY_DATABASE_URI = os.getenv("DATABASE_URL", "sqlite:///world_heritage.db")
    SQLALCHEMY_TRACK_MODIFICATIONS = False

    # external services
    GOOGLE_API_KEY = os.getenv("GOOGLE_API_KEY", "")
    GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-2.5-flash")
    AI_ANSWER_MODE = os.getenv("AI_ANSWER_MODE", "auto")

    STRIPE_SECRET_KEY = os.getenv("STRIPE_SECRET_KEY", "")
    STRIPE_PUBLISHABLE_KEY = os.getenv("STRIPE_PUBLISHABLE_KEY", "")
    STRIPE_CA_BUNDLE = os.getenv("STRIPE_CA_BUNDLE", "")
    STRIPE_RELAX_X509_STRICT = os.getenv("STRIPE_RELAX_X509_STRICT", "False").lower() == "true"
    DOMAIN = os.getenv("DOMAIN", "http://127.0.0.1:5000")

    BANKID_API_BASE_URL = os.getenv("BANKID_API_BASE_URL", "https://appapi2.test.bankid.com/rp/v6.0")
    BANKID_CERT_PATH = os.getenv("BANKID_CERT_PATH", "certs/rp_cert.pem")
    BANKID_KEY_PATH = os.getenv("BANKID_KEY_PATH", "certs/rp_key.pem")
    BANKID_CA_PATH = os.getenv("BANKID_CA_PATH", "certs/bankid_ca.pem")
    BANKID_END_USER_IP = os.getenv("BANKID_END_USER_IP", "127.0.0.1")
    BANKID_REQUEST_TIMEOUT_SECONDS = int(os.getenv("BANKID_REQUEST_TIMEOUT_SECONDS", "15"))
    BANKID_VERIFICATION_TTL_SECONDS = int(os.getenv("BANKID_VERIFICATION_TTL_SECONDS", "600"))

    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"
    SESSION_COOKIE_SECURE = os.getenv("SESSION_COOKIE_SECURE", "False").lower() == "true"

    MYMEMORY_EMAIL = os.getenv("MYMEMORY_EMAIL", "")

    # notification service
    NOTIFICATION_MODE = os.getenv("NOTIFICATION_MODE", "console")
    NOTIFICATION_RADIUS_KM = float(os.getenv("NOTIFICATION_RADIUS_KM", "150"))
    NOTIFICATION_COOLDOWN_HOURS = int(os.getenv("NOTIFICATION_COOLDOWN_HOURS", "24"))

    # optional email settings for later real email sending
    SMTP_HOST = os.getenv("SMTP_HOST", "")
    SMTP_PORT = int(os.getenv("SMTP_PORT", "587"))
    SMTP_USERNAME = os.getenv("SMTP_USERNAME", "")
    SMTP_PASSWORD = os.getenv("SMTP_PASSWORD", "")
    SMTP_FROM_EMAIL = os.getenv("SMTP_FROM_EMAIL", "")

    # SMS settings
    HELLOSMS_USERNAME = os.getenv("HELLOSMS_USERNAME", "")
    HELLOSMS_PASSWORD = os.getenv("HELLOSMS_PASSWORD", "")
    HELLOSMS_FROM = os.getenv("HELLOSMS_FROM", "WorldHeritage")
    HELLOSMS_DRY_RUN = os.getenv("HELLOSMS_DRY_RUN", "true").lower() == "true"
