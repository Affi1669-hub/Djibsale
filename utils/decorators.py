"""
Décorateurs personnalisés pour la sécurité et les permissions
"""

from functools import wraps
from flask import redirect, url_for, flash, abort, request
from flask_login import current_user
from models.Activity_log import ActivityLog


def email_verified_required(f):
    """
    Décorateur : Nécessite que l'email soit vérifié

    Utilisation:
        @app.route('/protected')
        @login_required
        @email_verified_required
        def protected():
            ...
    """

    @wraps(f)
    def decorated_function(*args, **kwargs):
        if not current_user.is_authenticated:
            return redirect(url_for('auth.login'))

        if not current_user.is_email_verified:
            flash('Veuillez vérifier votre email avant de continuer', 'warning')
            return redirect(url_for('client.dashboard'))

        return f(*args, **kwargs)

    return decorated_function


def admin_required(f):
    """
    Décorateur : Nécessite les droits admin
    """

    @wraps(f)
    def decorated_function(*args, **kwargs):
        if not current_user.is_authenticated:
            flash('Veuillez vous connecter', 'warning')
            return redirect(url_for('auth.login'))

        if not current_user.is_admin:
            flash('Accès réservé aux administrateurs', 'danger')
            abort(403)

        return f(*args, **kwargs)

    return decorated_function


def vendor_required(f):
    """
    Décorateur : Nécessite une boutique active
    """

    @wraps(f)
    def decorated_function(*args, **kwargs):
        if not current_user.is_authenticated:
            flash('Veuillez vous connecter', 'warning')
            return redirect(url_for('auth.login'))

        if not current_user.has_shop:
            flash('Vous devez avoir une boutique pour accéder à cette page', 'warning')
            return redirect(url_for('client.dashboard'))

        return f(*args, **kwargs)

    return decorated_function


def log_activity(action):
    """
    Décorateur : Log automatique de l'activité

    Utilisation:
        @app.route('/product/delete/<id>')
        @login_required
        @log_activity('delete_product')
        def delete_product(id):
            ...
    """

    def decorator(f):
        @wraps(f)
        def decorated_function(*args, **kwargs):
            # Exécuter la fonction
            result = f(*args, **kwargs)

            # Logger l'activité
            if current_user.is_authenticated:
                from models import db
                ActivityLog.log_activity(
                    user_id=current_user.id,
                    action=action,
                    ip_address=request.remote_addr,
                    user_agent=request.headers.get('User-Agent'),
                    details={'args': args, 'kwargs': kwargs}
                )
                db.session.commit()

            return result

        return decorated_function

    return decorator


def rate_limit(max_requests=5, window=60):
    """
    Décorateur : Rate limiting simple (anti-spam)

    Args:
        max_requests: Nombre max de requêtes
        window: Fenêtre de temps en secondes

    Utilisation:
        @app.route('/api/search')
        @rate_limit(max_requests=10, window=60)  # 10 req/min max
        def search():
            ...

    Note: Pour la production, utiliser Redis + Flask-Limiter
    """

    def decorator(f):
        # Stockage en mémoire (simple mais non-persistant)
        # En production, utiliser Redis
        request_history = {}

        @wraps(f)
        def decorated_function(*args, **kwargs):
            from time import time

            # Identifier le client (IP ou user_id)
            if current_user.is_authenticated:
                client_id = f"user_{current_user.id}"
            else:
                client_id = request.remote_addr

            current_time = time()

            # Nettoyer l'historique ancien
            if client_id in request_history:
                request_history[client_id] = [
                    req_time for req_time in request_history[client_id]
                    if current_time - req_time < window
                ]
            else:
                request_history[client_id] = []

            # Vérifier la limite
            if len(request_history[client_id]) >= max_requests:
                flash('Trop de requêtes. Veuillez patienter.', 'warning')
                abort(429)  # HTTP 429 Too Many Requests

            # Ajouter cette requête
            request_history[client_id].append(current_time)

            return f(*args, **kwargs)

        return decorated_function

    return decorator


def ajax_required(f):
    """
    Décorateur : Nécessite une requête AJAX

    Utilisation:
        @app.route('/api/data')
        @ajax_required
        def get_data():
            ...
    """

    @wraps(f)
    def decorated_function(*args, **kwargs):
        if not request.is_json and not request.headers.get('X-Requested-With') == 'XMLHttpRequest':
            abort(400, "Cette route nécessite une requête AJAX")
        return f(*args, **kwargs)

    return decorated_function


def validate_json_fields(required_fields):
    """
    Décorateur : Valide la présence de champs dans une requête JSON

    Args:
        required_fields: Liste des champs requis

    Utilisation:
        @app.route('/api/create', methods=['POST'])
        @validate_json_fields(['name', 'email', 'price'])
        def create():
            data = request.get_json()
            ...
    """

    def decorator(f):
        @wraps(f)
        def decorated_function(*args, **kwargs):
            if not request.is_json:
                return {'error': 'Content-Type must be application/json'}, 400

            data = request.get_json()
            missing_fields = [field for field in required_fields if field not in data]

            if missing_fields:
                return {
                    'error': f'Champs manquants: {", ".join(missing_fields)}'
                }, 400

            return f(*args, **kwargs)

        return decorated_function

    return decorator


def ownership_required(model_class, id_param='id', owner_field='user_id'):
    """
    Décorateur : Vérifie que l'utilisateur est propriétaire de la ressource

    Args:
        model_class: Classe du modèle (Product, Shop, etc.)
        id_param: Nom du paramètre contenant l'ID
        owner_field: Champ du modèle contenant l'ID du propriétaire

    Utilisation:
        @app.route('/product/<int:id>/edit')
        @login_required
        @ownership_required(Product, id_param='id', owner_field='user_id')
        def edit_product(id):
            product = Product.query.get_or_404(id)
            # On est sûr que current_user est le propriétaire
            ...
    """

    def decorator(f):
        @wraps(f)
        def decorated_function(*args, **kwargs):
            if not current_user.is_authenticated:
                flash('Veuillez vous connecter', 'warning')
                return redirect(url_for('auth.login'))

            # Récupérer l'ID depuis les arguments
            resource_id = kwargs.get(id_param)
            if resource_id is None:
                abort(400, "ID manquant")

            # Charger la ressource
            resource = model_class.query.get_or_404(resource_id)

            # Vérifier la propriété (ou admin)
            resource_owner_id = getattr(resource, owner_field)
            if resource_owner_id != current_user.id and not current_user.is_admin:
                flash('Vous n\'avez pas les permissions pour cette action', 'danger')
                abort(403)

            return f(*args, **kwargs)

        return decorated_function

    return decorator


# ============================================
# MIDDLEWARE : Before/After Request
# ============================================

def setup_request_handlers(app):
    """
    Configure les handlers globaux (middleware)
    À appeler dans create_app()
    """

    @app.before_request
    def before_request():
        """
        Exécuté AVANT chaque requête

        Utilisations :
        - Vérifier les abonnements expirés
        - Logger les accès
        - Vérifier les maintenances
        """
        from models.Shop import Shop
        from models import db

        # Vérifier et mettre à jour les abonnements expirés
        # (Seulement sur certaines routes pour ne pas ralentir)
        if request.endpoint and 'vendor' in request.endpoint:
            if current_user.is_authenticated and current_user.has_shop:
                shop = current_user.active_shop
                if shop:
                    shop.check_subscription_validity()
                    db.session.commit()

    @app.after_request
    def after_request(response):
        """
        Exécuté APRÈS chaque requête

        Utilisations :
        - Ajouter des headers de sécurité
        - Logger les réponses
        - Modifier les réponses
        """

        # Headers de sécurité
        response.headers['X-Content-Type-Options'] = 'nosniff'
        response.headers['X-Frame-Options'] = 'SAMEORIGIN'
        response.headers['X-XSS-Protection'] = '1; mode=block'

        return response

    @app.teardown_request
    def teardown_request(exception=None):
        """
        Exécuté à la fin de chaque requête (même si erreur)

        Utilisations :
        - Fermer les connexions DB
        - Nettoyer les ressources
        """
        from models import db

        if exception:
            # En cas d'erreur, rollback la transaction
            db.session.rollback()

        # Retirer la session DB
        db.session.remove()