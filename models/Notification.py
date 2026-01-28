from datetime import datetime
from slugify import slugify
from models import db

class Notification(db.Model):
    """Notifications pour les utilisateurs"""

    __tablename__ = 'notifications'

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id', ondelete='CASCADE'),
                        nullable=False, index=True)

    # Type de notification
    type = db.Column(db.String(50), nullable=False, index=True)
    # Types possibles: 'order_received', 'product_approved', 'shop_approved',
    # 'order_status_changed', 'new_review', 'low_stock', etc.

    # Contenu
    title = db.Column(db.String(255), nullable=False)
    message = db.Column(db.Text, nullable=False)
    link = db.Column(db.String(255))  # URL vers la page concernée

    # Statut
    is_read = db.Column(db.Boolean, default=False, index=True)
    read_at = db.Column(db.DateTime)

    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)

    # Relation
    user = db.relationship('User', backref='notifications')

    def mark_as_read(self):
        """Marque la notification comme lue"""
        self.is_read = True
        self.read_at = datetime.utcnow()

    @staticmethod
    def create_notification(user_id, type, title, message, link=None):
        """Méthode helper pour créer une notification"""
        notif = Notification(
            user_id=user_id,
            type=type,
            title=title,
            message=message,
            link=link
        )
        db.session.add(notif)
        return notif

    def __repr__(self):
        return f'<Notification {self.type} for User:{self.user_id}>'

    def to_dict(self):
        return {
            'id': self.id,
            'type': self.type,
            'title': self.title,
            'message': self.message,
            'link': self.link,
            'is_read': self.is_read,
            'created_at': self.created_at.isoformat() if self.created_at else None
        }
