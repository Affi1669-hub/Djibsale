import os
from datetime import timedelta
from dotenv import load_dotenv

# Charger les variables d'environnement depuis .env
load_dotenv()


class Config:
    """Configuration de base - héritée par les autres configs"""

    # Flask Configuration
    SECRET_KEY = os.getenv('SECRET_KEY')

    # Database Configuration
    SQLALCHEMY_DATABASE_URI = (
        f"mysql+pymysql://{os.getenv('DB_USER')}:{os.getenv('DB_PASSWORD')}"
        f"@{os.getenv('DB_HOST')}:{os.getenv('DB_PORT')}/{os.getenv('DB_NAME')}"
        "?charset=utf8mb4"
    )
    SQLALCHEMY_TRACK_MODIFICATIONS = False  # Désactive les alertes inutiles
    SQLALCHEMY_ECHO = False  # Si True, affiche toutes les requêtes SQL (debug)

    # JWT Configuration
    JWT_SECRET_KEY = os.getenv('JWT_SECRET_KEY')
    JWT_ACCESS_TOKEN_EXPIRES = timedelta(
        seconds=int(os.getenv('JWT_ACCESS_TOKEN_EXPIRES'))
    )

    # Mail Configuration
    MAIL_SERVER = os.getenv('MAIL_SERVER')
    MAIL_PORT = int(os.getenv('MAIL_PORT'))
    MAIL_USE_TLS = os.getenv('MAIL_USE_TLS') == 'True'
    MAIL_USERNAME = os.getenv('MAIL_USERNAME')
    MAIL_PASSWORD = os.getenv('MAIL_PASSWORD')
    MAIL_DEFAULT_SENDER = os.getenv('MAIL_DEFAULT_SENDER')

    # Upload Configuration
    UPLOAD_FOLDER = os.path.join(os.path.dirname(__file__),
                                 os.getenv('UPLOAD_FOLDER'))
    MAX_FILE_SIZE = int(os.getenv('MAX_FILE_SIZE'))  # 5MB
    ALLOWED_EXTENSIONS = {'png', 'jpg', 'jpeg', 'gif', 'webp'}

    # Pagination
    ITEMS_PER_PAGE = int(os.getenv('ITEMS_PER_PAGE'))

    # Business Rules
    SHOP_SUBSCRIPTION_PRICE = float(os.getenv('SHOP_SUBSCRIPTION_PRICE'))

    # Session Configuration
    PERMANENT_SESSION_LIFETIME = timedelta(days=7)
    SESSION_COOKIE_SECURE = False  # True en production avec HTTPS
    SESSION_COOKIE_HTTPONLY = True  # Protection XSS
    SESSION_COOKIE_SAMESITE = 'Lax'  # Protection CSRF

    # CSRF Protection
    WTF_CSRF_ENABLED = True
    WTF_CSRF_TIME_LIMIT = None  # Pas d'expiration du token CSRF


class DevelopmentConfig(Config):
    """Configuration pour le développement"""
    DEBUG = True
    TESTING = False
    SQLALCHEMY_ECHO = True  # Voir les requêtes SQL en dev


class ProductionConfig(Config):
    """Configuration pour la production"""
    DEBUG = False
    TESTING = False
    SESSION_COOKIE_SECURE = True  # HTTPS obligatoire

    # En production, forcer la présence de la vraie clé secrète
    if Config.SECRET_KEY == 'dev-secret-key-change-this':
        raise ValueError("SECRET_KEY doit être définie en production!")


class TestingConfig(Config):
    """Configuration pour les tests"""
    TESTING = True
    WTF_CSRF_ENABLED = False  # Désactiver CSRF pour les tests
    SQLALCHEMY_DATABASE_URI = 'sqlite:///:memory:'  # BDD en mémoire


# Dictionnaire pour sélectionner la config selon l'environnement
config = {
    'development': DevelopmentConfig,
    'production': ProductionConfig,
    'testing': TestingConfig,
    'default': DevelopmentConfig
}


def get_config():
    """Retourne la configuration selon FLASK_ENV"""
    env = os.getenv('FLASK_ENV')
    return config.get(env)