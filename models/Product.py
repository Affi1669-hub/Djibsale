from datetime import datetime
from slugify import slugify
from models import db



class Product(db.Model):
    """
    Modèle Produit

    Produits vendus dans une boutique (nécessite un abonnement actif).
    Gestion avancée: stock, variantes, commandes multiples.
    """

    __tablename__ = 'products'

    # Identifiants
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id', ondelete='CASCADE'),
                        nullable=False, index=True)
    shop_id = db.Column(db.Integer, db.ForeignKey('shops.id', ondelete='CASCADE'),
                        nullable=False, index=True)
    category_id = db.Column(db.Integer, db.ForeignKey('categories.id',
                                                      ondelete='RESTRICT'), nullable=False, index=True)

    # Informations de base
    title = db.Column(db.String(255), nullable=False)
    slug = db.Column(db.String(255), unique=True, nullable=False, index=True)
    description = db.Column(db.Text, nullable=False)

    # Type et prix
    product_type = db.Column(
        db.Enum('product', 'service', name='product_types'),
        nullable=False,
        index=True
    )
    price = db.Column(db.Numeric(10, 2), nullable=False)
    negotiable = db.Column(db.Boolean, default=False)

    # Gestion du stock (pour produits physiques)
    stock_quantity = db.Column(db.Integer, default=0)
    low_stock_alert = db.Column(db.Integer, default=5)  # Alerte stock faible

    # Localisation
    city = db.Column(db.String(100))
    address = db.Column(db.Text)

    # Média principal
    main_image = db.Column(db.String(255))

    # Statut et validation
    status = db.Column(
        db.Enum('pending', 'approved', 'rejected', 'out_of_stock',
                name='product_statuses'),
        default='pending',
        nullable=False,
        index=True
    )
    rejection_reason = db.Column(db.Text)

    is_featured = db.Column(db.Boolean, default=False)
    is_active = db.Column(db.Boolean, default=True)

    # Statistiques
    views_count = db.Column(db.Integer, default=0)
    clicks_count = db.Column(db.Integer, default=0)
    sales_count = db.Column(db.Integer, default=0)  # Nombre de ventes

    # SEO et recherche
    meta_keywords = db.Column(db.String(255))  # Mots-clés pour recherche

    # Timestamps
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow,
                           onupdate=datetime.utcnow, nullable=False)

    # ============ RELATIONS ============
    # Relations
    seller = db.relationship('User', foreign_keys='Product.user_id',  # ← Spécifier
                             backref='sold_products', lazy='joined')

    shop = db.relationship('Shop', back_populates='products', lazy='joined')

    category = db.relationship('Category', backref='products', lazy='joined')

    images = db.relationship('ProductImage', back_populates='product',
                             lazy='dynamic', cascade='all, delete-orphan',
                             order_by='ProductImage.display_order')

    orders = db.relationship('Order', back_populates='product', lazy='dynamic')
    reviews = db.relationship('Review', back_populates='product', lazy='dynamic',
                              cascade='all, delete-orphan')
    favorites = db.relationship('Favorite', back_populates='product',
                                lazy='dynamic', cascade='all, delete-orphan')

    # ============ MÉTHODES DE GESTION ============

    def generate_slug(self):
        """Génère un slug unique"""
        base_slug = slugify(self.title)
        slug = base_slug
        counter = 1

        while Product.query.filter_by(slug=slug).first() is not None:
            slug = f"{base_slug}-{counter}"
            counter += 1

        self.slug = slug
        return slug

    def increment_views(self):
        """Incrémente les vues"""
        self.views_count += 1
        db.session.commit()

    def increment_clicks(self):
        """Incrémente les clics"""
        self.clicks_count += 1
        db.session.commit()

    def reduce_stock(self, quantity=1):
        """
        Réduit le stock après une vente
        Retourne True si succès, False si stock insuffisant
        """
        if self.product_type == 'service':
            return True  # Les services n'ont pas de stock

        if self.stock_quantity < quantity:
            return False

        self.stock_quantity -= quantity
        self.sales_count += 1

        # Marquer comme rupture si stock = 0
        if self.stock_quantity == 0:
            self.status = 'out_of_stock'
            self.is_active = False

        return True

    def restock(self, quantity):
        """Réapprovisionne le stock"""
        self.stock_quantity += quantity

        # Réactiver si était en rupture
        if self.status == 'out_of_stock' and self.stock_quantity > 0:
            self.status = 'approved'
            self.is_active = True

    def approve(self):
        """Approuve le produit"""
        self.status = 'approved'
        self.rejection_reason = None

    def reject(self, reason):
        """Rejette le produit"""
        self.status = 'rejected'
        self.rejection_reason = reason
        self.is_active = False

    # ============ STATISTIQUES ET ANALYTICS ============

    def get_average_rating(self):
        """Calcule la note moyenne du produit"""
        if self.reviews.count() == 0:
            return 0.0

        total = sum(review.rating for review in self.reviews.all())
        return round(total / self.reviews.count(), 1)

    def get_total_revenue(self):
        """Calcule le CA généré par ce produit"""
        result = db.session.query(
            db.func.sum(Order.total_price)
        ).filter(
            Order.product_id == self.id,
            Order.payment_status == 'paid'
        ).scalar()

        return float(result) if result else 0.0

    def get_conversion_rate(self):
        """
        Taux de conversion: (commandes / vues) * 100
        Indique l'efficacité du produit
        """
        if self.views_count == 0:
            return 0.0

        return round((self.sales_count / self.views_count) * 100, 2)

    # ============ PROPRIÉTÉS ============

    @property
    def is_approved(self):
        return self.status == 'approved'

    @property
    def is_in_stock(self):
        """Vérifie si en stock (pour produits physiques)"""
        if self.product_type == 'service':
            return True
        return self.stock_quantity > 0

    @property
    def is_low_stock(self):
        """Alerte stock faible"""
        if self.product_type == 'service':
            return False
        return 0 < self.stock_quantity <= self.low_stock_alert

    @property
    def url(self):
        return f"/product/{self.slug}"

    @property
    def formatted_price(self):
        price_str = f"{self.price:,.0f} FDJ"
        if self.negotiable:
            price_str += " (Négociable)"
        return price_str

    @property
    def average_rating(self):
        return self.get_average_rating()

    @property
    def reviews_count(self):
        return self.reviews.count()

    # ============ REPRÉSENTATION ============

    def __repr__(self):
        return f'<Product {self.title}>'

    def to_dict(self, include_shop=True, include_stats=False):
        data = {
            'id': self.id,
            'title': self.title,
            'slug': self.slug,
            'description': self.description,
            'product_type': self.product_type,
            'price': float(self.price),
            'formatted_price': self.formatted_price,
            'negotiable': self.negotiable,
            'stock_quantity': self.stock_quantity,
            'is_in_stock': self.is_in_stock,
            'city': self.city,
            'main_image': self.main_image,
            'status': self.status,
            'is_active': self.is_active,
            'average_rating': self.average_rating,
            'reviews_count': self.reviews_count,
            'url': self.url,
            'created_at': self.created_at.isoformat() if self.created_at else None
        }

        if include_shop and self.shop:
            data['shop'] = {
                'id': self.shop.id,
                'shop_name': self.shop.shop_name,
                'slug': self.shop.slug,
                'logo': self.shop.logo
            }

        if include_stats:
            data['stats'] = {
                'views': self.views_count,
                'clicks': self.clicks_count,
                'sales': self.sales_count,
                'revenue': self.get_total_revenue(),
                'conversion_rate': self.get_conversion_rate()
            }

        return data


class ProductImage(db.Model):
    """Images supplémentaires d'un produit"""

    __tablename__ = 'product_images'

    id = db.Column(db.Integer, primary_key=True)
    product_id = db.Column(db.Integer, db.ForeignKey('products.id',
                                                     ondelete='CASCADE'), nullable=False, index=True)
    image_url = db.Column(db.String(255), nullable=False)
    display_order = db.Column(db.Integer, default=0)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    product = db.relationship('Product', back_populates='images')

    def __repr__(self):
        return f'<ProductImage {self.id} for Product {self.product_id}>'