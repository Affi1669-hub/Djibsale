from datetime import datetime, timedelta
from flask_login import UserMixin
from werkzeug.security import generate_password_hash, check_password_hash
import secrets
from models import db


class User(db.Model, UserMixin):
    """
    Modèle Utilisateur

    UserMixin fournit les méthodes requises par Flask-Login :
    - is_authenticated, is_active, is_anonymous, get_id()
    """

    __tablename__ = 'users'

    # Colonnes de base
    id = db.Column(db.Integer, primary_key=True)
    email = db.Column(db.String(255), unique=True, nullable=False, index=True)
    password_hash = db.Column(db.String(255), nullable=False)
    first_name = db.Column(db.String(100), nullable=False)
    last_name = db.Column(db.String(100), nullable=False)
    phone = db.Column(db.String(20))
    avatar = db.Column(db.String(255), default='default-avatar.png')

    # Rôle et permissions
    role = db.Column(db.Enum('user', 'admin', 'vendor', name='user_roles'),
                     default='user', nullable=False)

    # Vérification email
    is_email_verified = db.Column(db.Boolean, default=False, index=True)
    email_verification_token = db.Column(db.String(255))
    email_verification_expires = db.Column(db.DateTime)

    # Réinitialisation mot de passe
    reset_password_token = db.Column(db.String(255))
    reset_password_expires = db.Column(db.DateTime)

    # Statut du compte
    is_active = db.Column(db.Boolean, default=True)

    # Timestamps
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow,
                           onupdate=datetime.utcnow, nullable=False)

    # ============ RELATIONS ============

    # Boutiques possédées par l'utilisateur
    shops = db.relationship('Shop', back_populates='owner', lazy='dynamic',
                            foreign_keys='Shop.user_id',
                            cascade='all, delete-orphan')

    # Posts simples de l'utilisateur
    posts = db.relationship('Post', back_populates='author', lazy='dynamic',
                            foreign_keys='Post.user_id',
                            cascade='all, delete-orphan')

    # Produits vendus par l'utilisateur
    products = db.relationship('Product', back_populates='seller', lazy='dynamic',
                               foreign_keys='Product.user_id')
    # ============ MÉTHODES DE SÉCURITÉ ============

    def set_password(self, password):
        """
        Hash le mot de passe avant stockage
        JAMAIS stocker un mot de passe en clair !

        Utilise bcrypt via werkzeug (lent = bien pour la sécurité)
        """
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        """Vérifie si le mot de passe est correct"""
        return check_password_hash(self.password_hash, password)

    # ============ GESTION EMAIL VERIFICATION ============

    def generate_email_verification_token(self):
        """
        Génère un token sécurisé pour la vérification email
        Valide pendant 24h
        """
        self.email_verification_token = secrets.token_urlsafe(32)
        self.email_verification_expires = datetime.utcnow() + timedelta(hours=24)
        return self.email_verification_token

    def verify_email(self, token):
        """
        Vérifie le token et active le compte
        Retourne True si succès, False sinon
        """
        if not self.email_verification_token:
            return False

        # Vérifier que le token correspond
        if self.email_verification_token != token:
            return False

        # Vérifier que le token n'a pas expiré
        if datetime.utcnow() > self.email_verification_expires:
            return False

        # Email vérifié !
        self.is_email_verified = True
        self.email_verification_token = None
        self.email_verification_expires = None
        return True

    # ============ GESTION RESET PASSWORD ============

    def generate_reset_token(self):
        """Génère un token pour réinitialiser le mot de passe (valide 1h)"""
        self.reset_password_token = secrets.token_urlsafe(32)
        self.reset_password_expires = datetime.utcnow() + timedelta(hours=1)
        return self.reset_password_token

    def reset_password(self, token, new_password):
        """Réinitialise le mot de passe si le token est valide"""
        if not self.reset_password_token or self.reset_password_token != token:
            return False

        if datetime.utcnow() > self.reset_password_expires:
            return False

        # Changer le mot de passe
        self.set_password(new_password)
        self.reset_password_token = None
        self.reset_password_expires = None
        return True

    # ============ PROPRIÉTÉS UTILES ============

    @property
    def full_name(self):
        """Retourne le nom complet"""
        return f"{self.first_name} {self.last_name}"

    @property
    def is_admin(self):
        """Vérifie si l'utilisateur est admin"""
        return self.role == 'admin'

    @property
    def has_shop(self):
        """Vérifie si l'utilisateur a une boutique active"""
        return self.shops.filter_by(
            is_active=True,
            approval_status='approved'
        ).count() > 0

    @property
    def active_shop(self):
        """Retourne la boutique active de l'utilisateur (s'il en a une)"""
        return self.shops.filter_by(
            is_active=True,
            approval_status='approved'
        ).first()

    # ============ MÉTHODES POUR FLASK-LOGIN ============

    def get_id(self):
        """Flask-Login utilise cette méthode pour récupérer l'ID"""
        return str(self.id)

    @property
    def is_authenticated(self):
        """Retourne True si l'utilisateur est authentifié"""
        return True

    @property
    def is_anonymous(self):
        """Retourne True si c'est un utilisateur anonyme"""
        return False

    # ============ REPRÉSENTATION ============

    def __repr__(self):
        """Représentation pour le debugging"""
        return f'<User {self.email}>'

    # ============ SÉRIALISATION (pour API JSON) ============

    def to_dict(self, include_email=False):
        """
        Convertit l'utilisateur en dictionnaire
        Utile pour les réponses API JSON
        """
        data = {
            'id': self.id,
            'first_name': self.first_name,
            'last_name': self.last_name,
            'full_name': self.full_name,
            'avatar': self.avatar,
            'is_email_verified': self.is_email_verified,
            'created_at': self.created_at.isoformat() if self.created_at else None
        }

        # On n'inclut l'email que si demandé (privacy)
        if include_email:
            data['email'] = self.email

        return data