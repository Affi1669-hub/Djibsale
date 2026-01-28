from datetime import datetime
from models import db

class Favorite(db.Model):
    """Liste de favoris des utilisateurs"""

    __tablename__ = 'favorites'

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id', ondelete='CASCADE'),
                        nullable=False, index=True)
    product_id = db.Column(db.Integer, db.ForeignKey('products.id',
                                                     ondelete='CASCADE'), nullable=False, index=True)

    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    # Contrainte unique: un utilisateur ne peut favoriser qu'une fois le même produit
    __table_args__ = (
        db.UniqueConstraint('user_id', 'product_id', name='unique_favorite'),
    )

    # Relations
    user = db.relationship('User', backref='favorites')
    product = db.relationship('Product', back_populates='favorites')

    def __repr__(self):
        return f'<Favorite User:{self.user_id} Product:{self.product_id}>'

