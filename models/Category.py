from datetime import datetime
from slugify import slugify
from models import db



class Category(db.Model):
    """
    Modèle Catégorie

    Hiérarchique: permet des catégories et sous-catégories
    Exemple: Électronique > Smartphones > iPhone
    """

    __tablename__ = 'categories'

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    slug = db.Column(db.String(100), unique=True, nullable=False, index=True)

    # Hiérarchie
    parent_id = db.Column(db.Integer, db.ForeignKey('categories.id',
                                                    ondelete='SET NULL'), index=True)

    # Visuel et description
    icon = db.Column(db.String(100))  # Classe icon (ex: 'fa-laptop')
    description = db.Column(db.Text)
    image = db.Column(db.String(255))

    # Affichage
    is_active = db.Column(db.Boolean, default=True)
    display_order = db.Column(db.Integer, default=0)  # Pour trier l'affichage

    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    # Relations
    parent = db.relationship('Category', remote_side=[id], backref='subcategories')

    def generate_slug(self):
        """Génère un slug unique"""
        base_slug = slugify(self.name)
        slug = base_slug
        counter = 1

        while Category.query.filter_by(slug=slug).first() is not None:
            slug = f"{base_slug}-{counter}"
            counter += 1

        self.slug = slug
        return slug

    @property
    def is_parent(self):
        """Vérifie si c'est une catégorie parent"""
        return self.parent_id is None

    @property
    def full_path(self):
        """Retourne le chemin complet (Parent > Enfant)"""
        if self.parent:
            return f"{self.parent.name} > {self.name}"
        return self.name

    def get_all_products_count(self):
        """Compte tous les produits (y compris sous-catégories)"""
        from models.Product import Product

        if self.is_parent:
            # Compter dans cette catégorie ET toutes les sous-catégories
            subcategory_ids = [sub.id for sub in self.subcategories]
            category_ids = [self.id] + subcategory_ids
            return Product.query.filter(Product.category_id.in_(category_ids)).count()
        else:
            return Product.query.filter_by(category_id=self.id).count()

    def __repr__(self):
        return f'<Category {self.name}>'

    def to_dict(self, include_count=False):
        data = {
            'id': self.id,
            'name': self.name,
            'slug': self.slug,
            'icon': self.icon,
            'description': self.description,
            'is_parent': self.is_parent,
            'full_path': self.full_path
        }

        if include_count:
            data['products_count'] = self.get_all_products_count()

        return data



