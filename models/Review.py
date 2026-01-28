from models import db
from datetime import datetime


class Review(db.Model):
    """Avis et notes sur les produits"""

    __tablename__ = 'reviews'

    id = db.Column(db.Integer, primary_key=True)
    product_id = db.Column(db.Integer, db.ForeignKey('products.id',
                                                     ondelete='CASCADE'), nullable=False, index=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id',
                                                  ondelete='CASCADE'), nullable=False, index=True)
    order_id = db.Column(db.Integer, db.ForeignKey('orders.id',
                                                   ondelete='SET NULL'), index=True)

    # Note et commentaire
    rating = db.Column(db.Integer, nullable=False)  # 1-5 étoiles
    comment = db.Column(db.Text)

    # Vérification
    is_verified_purchase = db.Column(db.Boolean, default=False)

    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow,
                           onupdate=datetime.utcnow)

    # Relations
    product = db.relationship('Product', back_populates='reviews')
    user = db.relationship('User', backref='reviews')
    order = db.relationship('Order', backref='review')

    def __repr__(self):
        return f'<Review {self.id} - {self.rating}★>'

    def to_dict(self):
        return {
            'id': self.id,
            'rating': self.rating,
            'comment': self.comment,
            'is_verified_purchase': self.is_verified_purchase,
            'created_at': self.created_at.isoformat() if self.created_at else None,
            'user': {
                'id': self.user.id,
                'full_name': self.user.full_name,
                'avatar': self.user.avatar
            } if self.user else None
        }

