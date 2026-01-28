from datetime import datetime, timedelta
from slugify import slugify
from models import db
from models.Product import Product


class Shop(db.Model):
    """
    Modèle Boutique Premium

    Une boutique permet à un utilisateur de vendre plusieurs produits
    sous une même enseigne moyennant un abonnement annuel.
    """

    __tablename__ = 'shops'

    # Identifiants
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id', ondelete='CASCADE'),
                        nullable=False, index=True)

    # Informations de base
    shop_name = db.Column(db.String(200), nullable=False)
    slug = db.Column(db.String(200), unique=True, nullable=False, index=True)
    description = db.Column(db.Text)

    # Visuels
    logo = db.Column(db.String(255))
    banner = db.Column(db.String(255))

    # Localisation
    address = db.Column(db.Text)
    city = db.Column(db.String(100))
    phone = db.Column(db.String(20))

    # ============ GESTION ABONNEMENT ============

    subscription_status = db.Column(
        db.Enum('pending', 'active', 'expired', 'cancelled',
                name='subscription_statuses'),
        default='pending',
        nullable=False,
        index=True
    )
    subscription_start_date = db.Column(db.Date)
    subscription_end_date = db.Column(db.Date)
    subscription_amount = db.Column(db.Numeric(10, 2), default=10000.00)

    # ============ VALIDATION ADMIN ============

    approval_status = db.Column(
        db.Enum('pending', 'approved', 'rejected', name='approval_statuses'),
        default='pending',
        nullable=False,
        index=True
    )
    rejection_reason = db.Column(db.Text)
    approved_at = db.Column(db.DateTime)
    approved_by = db.Column(db.Integer, db.ForeignKey('users.id', ondelete='SET NULL'))

    # Statut
    is_active = db.Column(db.Boolean, default=True)

    # Timestamps
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow,
                           onupdate=datetime.utcnow, nullable=False)

    # ============ RELATIONS ============

    # Relation avec le propriétaire de la boutique
    owner = db.relationship('User', foreign_keys='Shop.user_id',
                            back_populates='shops', lazy='joined')

    # Admin qui a approuvé la boutique (si applicable)
    approver = db.relationship('User', foreign_keys='Shop.approved_by',
                               lazy='joined')

    # Produits de la boutique
    products = db.relationship('Product', back_populates='shop', lazy='dynamic',
                               cascade='all, delete-orphan')
    # ============ MÉTHODES MÉTIER ============

    def generate_slug(self):
        """
        Génère un slug unique à partir du nom de la boutique

        Exemple: "Ma Super Boutique" -> "ma-super-boutique"
        Si existe déjà: "ma-super-boutique-2"
        """
        base_slug = slugify(self.shop_name)
        slug = base_slug
        counter = 1

        # Vérifier l'unicité
        while Shop.query.filter_by(slug=slug).first() is not None:
            slug = f"{base_slug}-{counter}"
            counter += 1

        self.slug = slug
        return slug

    def activate_subscription(self, duration_days=365):
        """
        Active l'abonnement pour une durée donnée (défaut: 1 an)

        Appelée après paiement confirmé
        """
        self.subscription_status = 'active'
        self.subscription_start_date = datetime.utcnow().date()
        self.subscription_end_date = (
                datetime.utcnow() + timedelta(days=duration_days)
        ).date()

    def check_subscription_validity(self):
        """
        Vérifie si l'abonnement est toujours valide
        Met à jour le statut si expiré

        À appeler régulièrement (cron job ou middleware)
        """
        if self.subscription_status != 'active':
            return False

        if not self.subscription_end_date:
            return False

        # Vérifier l'expiration
        if datetime.utcnow().date() > self.subscription_end_date:
            self.subscription_status = 'expired'
            db.session.commit()
            return False

        return True

    def approve(self, admin_user_id):
        """Approuve la boutique (action admin)"""
        self.approval_status = 'approved'
        self.approved_at = datetime.utcnow()
        self.approved_by = admin_user_id

    def reject(self, admin_user_id, reason):
        """Rejette la boutique avec une raison"""
        self.approval_status = 'rejected'
        self.rejection_reason = reason
        self.approved_by = admin_user_id

    # ============ STATISTIQUES ============

    def get_total_products(self):
        """Nombre total de produits"""
        return self.products.count()

    def get_active_products(self):
        """Nombre de produits actifs et approuvés"""
        return self.products.filter_by(
            is_active=True,
            status='approved'
        ).count()

    def get_total_orders(self):
        """Nombre total de commandes (via relation Product)"""
        from models.Order import Order
        return Order.query.join(Product).filter(
            Product.shop_id == self.id
        ).count()

    def get_total_revenue(self):
        """Chiffre d'affaires total (commandes payées)"""
        from models.Order import Order
        result = db.session.query(
            db.func.sum(Order.total_price)
        ).join(Product).filter(
            Product.shop_id == self.id,
            Order.payment_status == 'paid'
        ).scalar()

        return float(result) if result else 0.0

    def get_best_selling_products(self, limit=5):
        """Top produits les plus vendus"""
        from models.Order import Order

        # Requête complexe : compter les commandes par produit
        products = db.session.query(
            Product,
            db.func.count(Order.id).label('order_count')
        ).join(Order).filter(
            Product.shop_id == self.id
        ).group_by(Product.id).order_by(
            db.desc('order_count')
        ).limit(limit).all()

        return products

    # ============ PROPRIÉTÉS ============

    @property
    def is_subscription_active(self):
        """Vérifie si l'abonnement est actif"""
        return self.check_subscription_validity()

    @property
    def is_approved(self):
        """Vérifie si la boutique est approuvée"""
        return self.approval_status == 'approved'

    @property
    def is_fully_operational(self):
        """Vérifie si la boutique est complètement opérationnelle"""
        return (
                self.is_active and
                self.is_approved and
                self.is_subscription_active
        )

    @property
    def days_until_expiration(self):
        """Jours restants avant expiration de l'abonnement"""
        if not self.subscription_end_date:
            return None

        delta = self.subscription_end_date - datetime.utcnow().date()
        return delta.days if delta.days > 0 else 0

    @property
    def url(self):
        """URL de la boutique"""
        return f"/shop/{self.slug}"

    # ============ REPRÉSENTATION ============

    def __repr__(self):
        return f'<Shop {self.shop_name}>'

    # ============ SÉRIALISATION ============

    def to_dict(self, include_stats=False):
        """Convertit la boutique en dictionnaire"""
        data = {
            'id': self.id,
            'shop_name': self.shop_name,
            'slug': self.slug,
            'description': self.description,
            'logo': self.logo,
            'banner': self.banner,
            'city': self.city,
            'phone': self.phone,
            'subscription_status': self.subscription_status,
            'approval_status': self.approval_status,
            'is_active': self.is_active,
            'url': self.url,
            'created_at': self.created_at.isoformat() if self.created_at else None
        }

        # Inclure les stats si demandé (pour dashboard vendeur)
        if include_stats:
            data['stats'] = {
                'total_products': self.get_total_products(),
                'active_products': self.get_active_products(),
                'total_orders': self.get_total_orders(),
                'total_revenue': self.get_total_revenue(),
                'days_until_expiration': self.days_until_expiration
            }

        return data