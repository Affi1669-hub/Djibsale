from datetime import datetime
from slugify import slugify
from models import db


class Post(db.Model):
    """
    Modèle Post Simple

    Permet aux utilisateurs de publier un produit/service unique
    sans avoir besoin d'une boutique (gratuit).

    Différence avec Product:
    - Post: publication unique, gratuite, pas de boutique
    - Product: fait partie d'une boutique, gestion avancée
    """

    __tablename__ = 'posts'

    # Identifiants
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id', ondelete='CASCADE'),
                        nullable=False, index=True)

    # Informations de base
    title = db.Column(db.String(255), nullable=False)
    slug = db.Column(db.String(255), unique=True, nullable=False, index=True)
    description = db.Column(db.Text, nullable=False)

    # Type et prix
    post_type = db.Column(
        db.Enum('product', 'service', name='post_types'),
        nullable=False,
        index=True
    )
    price = db.Column(db.Numeric(10, 2), nullable=False)
    negotiable = db.Column(db.Boolean, default=False)

    # Catégorie
    category_id = db.Column(db.Integer, db.ForeignKey('categories.id',
                                                      ondelete='RESTRICT'), nullable=False, index=True)

    # Localisation
    city = db.Column(db.String(100))
    address = db.Column(db.Text)

    # Média principal
    main_image = db.Column(db.String(255))

    # Contact
    contact_phone = db.Column(db.String(20))
    contact_email = db.Column(db.String(255))

    # Statut et validation
    status = db.Column(
        db.Enum('pending', 'approved', 'rejected', 'sold', name='post_statuses'),
        default='pending',
        nullable=False,
        index=True
    )
    rejection_reason = db.Column(db.Text)

    is_featured = db.Column(db.Boolean, default=False)  # Mis en avant (payant?)
    is_active = db.Column(db.Boolean, default=True)

    # Statistiques
    views_count = db.Column(db.Integer, default=0)
    clicks_count = db.Column(db.Integer, default=0)

    # Timestamps
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow,
                           onupdate=datetime.utcnow, nullable=False)
    expires_at = db.Column(db.DateTime)  # Optionnel: expiration automatique

    # ============ RELATIONS ============

    # Relations
    author = db.relationship('User', foreign_keys='Post.user_id',  # ← Spécifier
                             back_populates='posts', lazy='joined')

    category = db.relationship('Category', backref='posts', lazy='joined')
    images = db.relationship('PostImage', back_populates='post', lazy='dynamic',
                             cascade='all, delete-orphan')

    # ============ MÉTHODES ============

    def generate_slug(self):
        """Génère un slug unique"""
        base_slug = slugify(self.title)
        slug = base_slug
        counter = 1

        while Post.query.filter_by(slug=slug).first() is not None:
            slug = f"{base_slug}-{counter}"
            counter += 1

        self.slug = slug
        return slug

    def increment_views(self):
        """Incrémente le compteur de vues"""
        self.views_count += 1
        db.session.commit()

    def increment_clicks(self):
        """Incrémente le compteur de clics (contact)"""
        self.clicks_count += 1
        db.session.commit()

    def mark_as_sold(self):
        """Marque le post comme vendu"""
        self.status = 'sold'
        self.is_active = False

    def approve(self):
        """Approuve le post"""
        self.status = 'approved'
        self.rejection_reason = None

    def reject(self, reason):
        """Rejette le post"""
        self.status = 'rejected'
        self.rejection_reason = reason
        self.is_active = False

    # ============ PROPRIÉTÉS ============

    @property
    def is_approved(self):
        return self.status == 'approved'

    @property
    def is_sold(self):
        return self.status == 'sold'

    @property
    def url(self):
        return f"/post/{self.slug}"

    @property
    def formatted_price(self):
        """Prix formaté avec devise"""
        price_str = f"{self.price:,.0f} FDJ"
        if self.negotiable:
            price_str += " (Négociable)"
        return price_str

    # ============ REPRÉSENTATION ============

    def __repr__(self):
        return f'<Post {self.title}>'

    def to_dict(self):
        return {
            'id': self.id,
            'title': self.title,
            'slug': self.slug,
            'description': self.description,
            'post_type': self.post_type,
            'price': float(self.price),
            'formatted_price': self.formatted_price,
            'negotiable': self.negotiable,
            'city': self.city,
            'main_image': self.main_image,
            'status': self.status,
            'is_active': self.is_active,
            'views_count': self.views_count,
            'url': self.url,
            'created_at': self.created_at.isoformat() if self.created_at else None,
            'author': {
                'id': self.author.id,
                'full_name': self.author.full_name,
                'avatar': self.author.avatar
            } if self.author else None
        }


class PostImage(db.Model):
    """Images supplémentaires pour un post"""

    __tablename__ = 'post_images'

    id = db.Column(db.Integer, primary_key=True)
    post_id = db.Column(db.Integer, db.ForeignKey('posts.id', ondelete='CASCADE'),
                        nullable=False, index=True)
    image_url = db.Column(db.String(255), nullable=False)
    display_order = db.Column(db.Integer, default=0)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    post = db.relationship('Post', back_populates='images')

    def __repr__(self):
        return f'<PostImage {self.id} for Post {self.post_id}>'