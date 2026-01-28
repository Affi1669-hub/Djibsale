"""
Application Flask Marketplace
Point d'entrée principal de l'application
"""

from flask import Flask, render_template, request
from flask_login import LoginManager
from flask_migrate import Migrate
from flask_mail import Mail
from flask_bcrypt import Bcrypt
import os

from config import get_config
from models import db
from models.User import User
from utils.decorators import setup_request_handlers

# Instances globales des extensions
# Initialisation ici, configuration dans create_app()
login_manager = LoginManager()
migrate = Migrate()
mail = Mail()
bcrypt = Bcrypt()


def create_app(config_name=None):
    """
    Factory Pattern : Crée et configure l'application Flask

    Args:
        config_name: 'development', 'production', 'testing'

    Returns:
        app: Instance Flask configurée
    """

    # Créer l'instance Flask
    app = Flask(__name__)

    # Charger la configuration
    if config_name is None:
        config_name = os.getenv('FLASK_ENV', 'development')

    app.config.from_object(get_config())

    # Créer les dossiers nécessaires
    create_upload_folders(app)

    # Initialiser les extensions avec l'app
    init_extensions(app)

    # Enregistrer les blueprints (routes)
    register_blueprints(app)

    # Enregistrer les gestionnaires d'erreurs
    register_error_handlers(app)

    # Enregistrer les context processors (variables globales templates)
    register_context_processors(app)

    # Enregistrer les filtres Jinja personnalisés
    register_template_filters(app)

    # Configurer les middlewares (before/after request)
    setup_request_handlers(app)

    # Logs et debug
    configure_logging(app)

    return app


def create_upload_folders(app):
    """Crée les dossiers d'upload s'ils n'existent pas"""
    upload_base = app.config['UPLOAD_FOLDER']
    folders = [
        'products',
        'shops/logos',
        'shops/banners',
        'profiles',
        'posts'
    ]

    for folder in folders:
        folder_path = os.path.join(upload_base, folder)
        os.makedirs(folder_path, exist_ok=True)

    print(f"✅ Dossiers d'upload créés!")


def init_extensions(app):
    """
    Initialise toutes les extensions Flask avec l'app

    Pattern : Chaque extension est initialisée séparément pour faciliter
    les tests et la configuration
    """

    # Base de données SQLAlchemy
    db.init_app(app)

    # Migrations de BDD (gère les changements de schéma)
    migrate.init_app(app, db)

    # Gestion des sessions utilisateur
    login_manager.init_app(app)
    login_manager.login_view = 'auth.login'  # Page de login
    login_manager.login_message = 'Veuillez vous connecter pour accéder à cette page.'
    login_manager.login_message_category = 'warning'

    # Configuration du user loader pour Flask-Login
    @login_manager.user_loader
    def load_user(user_id):
        """
        Callback requis par Flask-Login
        Charge l'utilisateur depuis la BDD à chaque requête
        """
        return User.query.get(int(user_id))

    # Email
    mail.init_app(app)

    # Bcrypt pour les mots de passe
    bcrypt.init_app(app)

    print(f"✅ Extensions initialisées avec succès!")


def register_blueprints(app):
    """
    Enregistre tous les blueprints (modules de routes)
    """

    # Import des blueprints
    from routes.auth import auth_bp
    from routes.client import client_bp
    from routes.vendor import vendor_bp
    from routes.admin import admin_bp
    from routes.shops import shops_bp
    from routes.products import products_bp
    from routes.posts import posts_bp
    from routes.orders import orders_bp

    # Enregistrer chaque blueprint avec son préfixe URL
    app.register_blueprint(auth_bp, url_prefix='/auth')
    app.register_blueprint(client_bp, url_prefix='/client')
    app.register_blueprint(vendor_bp, url_prefix='/vendor')
    app.register_blueprint(admin_bp, url_prefix='/admin')
    app.register_blueprint(shops_bp, url_prefix='/shops')
    app.register_blueprint(products_bp, url_prefix='/products')
    app.register_blueprint(posts_bp, url_prefix='/posts')
    app.register_blueprint(orders_bp, url_prefix='/orders')

    # Route principale (page d'accueil)
    @app.route('/')
    def index():
        """Page d'accueil du marketplace"""
        from models.Category import Category
        from models.Product import Product

        # Catégories populaires
        categories = Category.query.filter_by(is_active=True).order_by(
            Category.display_order
        ).all()

        # Produits récents
        recent_products = Product.query.filter_by(
            is_active=True,
            status='approved'
        ).order_by(Product.created_at.desc()).limit(8).all()

        return render_template(
            'shop/home.html',
            categories=categories,
            recent_products=recent_products
        )

    # Route de test pour vérifier que tout fonctionne
    @app.route('/health')
    def health_check():
        """Endpoint de santé pour monitoring"""
        return {'status': 'ok', 'message': 'Application running'}, 200

    print(f"✅ Blueprints enregistrés avec succès!")

def register_error_handlers(app):
    """
    Enregistre les gestionnaires d'erreurs personnalisés

    Fournit des pages d'erreur conviviales au lieu des pages par défaut
    """

    @app.errorhandler(404)
    def not_found_error(error):
        """Erreur 404 - Page non trouvée"""
        return render_template('errors/404.html'), 404

    @app.errorhandler(500)
    def internal_error(error):
        """Erreur 500 - Erreur serveur interne"""
        db.session.rollback()  # Annuler toute transaction en cours
        return render_template('errors/500.html'), 500

    @app.errorhandler(403)
    def forbidden_error(error):
        """Erreur 403 - Accès interdit"""
        return render_template('errors/403.html'), 403

    print(f"✅ Gestionnaires d'erreurs enregistrés!")


def register_context_processors(app):
    """
    Context Processors : Variables disponibles dans TOUS les templates

    Utile pour les infos qui doivent être partout (user, notifs, config)
    """

    @app.context_processor
    def inject_global_vars():
        """Variables globales injectées dans tous les templates"""
        from flask_login import current_user

        data = {
            'app_name': 'Djibsale',
            'current_year': 2026,
        }

        # Si utilisateur connecté, ajouter ses notifications non lues
        if current_user.is_authenticated:
            from models.Notification import Notification
            unread_count = Notification.query.filter_by(
                user_id=current_user.id,
                is_read=False
            ).count()
            data['unread_notifications_count'] = unread_count

        return data

    print(f"✅ Context processors enregistrés!")


def register_template_filters(app):
    """
    Filtres Jinja personnalisés pour les templates

    Permet d'utiliser des fonctions directement dans les templates
    Exemple: {{ price|format_currency }}
    """

    @app.template_filter('format_currency')
    def format_currency(value):
        """Formate un nombre en devise (ex: 10000 -> 10 000 DJF)"""
        if value is None:
            return '0 DJF'
        return f"{value:,.0f} DJF".replace(',', ' ')

    @app.template_filter('timeago')
    def timeago(dt):
        """Convertit une date en temps relatif (il y a 2 heures)"""
        if not dt:
            return ''

        from datetime import datetime
        now = datetime.utcnow()
        diff = now - dt

        seconds = diff.total_seconds()

        if seconds < 60:
            return "À l'instant"
        elif seconds < 3600:
            minutes = int(seconds / 60)
            return f"Il y a {minutes} min"
        elif seconds < 86400:
            hours = int(seconds / 3600)
            return f"Il y a {hours}h"
        elif seconds < 604800:
            days = int(seconds / 86400)
            return f"Il y a {days}j"
        else:
            return dt.strftime('%d/%m/%Y')

    @app.template_filter('nl2br')
    def nl2br(value):
        """Convertit les sauts de ligne en <br>"""
        if not value:
            return ''
        from markupsafe import Markup
        return Markup(value.replace('\n', '<br>\n'))

    print(f"✅ Filtres de template enregistrés!")


def configure_logging(app):
    """
    Configure le système de logging

    Important pour le debugging et le monitoring en production
    """

    if not app.debug:
        import logging
        from logging.handlers import RotatingFileHandler

        # Créer le dossier logs s'il n'existe pas
        if not os.path.exists('logs'):
            os.mkdir('logs')

        # Handler pour fichier (rotation automatique)
        file_handler = RotatingFileHandler(
            'logs/marketplace.log',
            maxBytes=10240000,  # 10MB
            backupCount=10
        )

        file_handler.setFormatter(logging.Formatter(
            '%(asctime)s %(levelname)s: %(message)s [in %(pathname)s:%(lineno)d]'
        ))

        file_handler.setLevel(logging.INFO)
        app.logger.addHandler(file_handler)
        app.logger.setLevel(logging.INFO)
        app.logger.info('Marketplace startup')


# Point d'entrée pour lancer l'applicationa
if __name__ == '__main__':
    app = create_app()
    app.run(debug=True, host='127.0.0.1', port=5000)