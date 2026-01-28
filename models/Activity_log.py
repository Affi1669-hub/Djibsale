from datetime import datetime
from slugify import slugify
from models import db

class ActivityLog(db.Model):
    """
    Logs d'activité pour sécurité et audit
    Trace les actions importantes des utilisateurs
    """

    __tablename__ = 'activity_logs'

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id', ondelete='SET NULL'),
                        index=True)

    # Action effectuée
    action = db.Column(db.String(100), nullable=False, index=True)
    # Exemples: 'login', 'logout', 'create_product', 'update_shop',
    # 'delete_order', 'failed_login', etc.

    # Détails techniques
    ip_address = db.Column(db.String(45))  # IPv4 ou IPv6
    user_agent = db.Column(db.Text)  # Navigateur/Appareil

    # Données supplémentaires (JSON)
    details = db.Column(db.JSON)
    # Exemple: {'product_id': 123, 'old_price': 5000, 'new_price': 4500}

    created_at = db.Column(db.DateTime, default=datetime.utcnow,
                           nullable=False, index=True)

    # Relation
    user = db.relationship('User', backref='activity_logs')

    @staticmethod
    def log_activity(user_id, action, ip_address=None, user_agent=None, details=None):
        """Helper pour créer un log d'activité"""
        log = ActivityLog(
            user_id=user_id,
            action=action,
            ip_address=ip_address,
            user_agent=user_agent,
            details=details
        )
        db.session.add(log)
        return log

    def __repr__(self):
        return f'<ActivityLog {self.action} by User:{self.user_id}>'