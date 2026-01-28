from datetime import datetime
from models import db
import string
import random


class Order(db.Model):
    """
    Modèle Commande

    Gère les commandes avec paiement COD (Cash On Delivery).
    Workflow: pending -> confirmed -> in_delivery -> delivered
    """

    __tablename__ = 'orders'

    # Identifiants
    id = db.Column(db.Integer, primary_key=True)
    order_number = db.Column(db.String(50), unique=True, nullable=False, index=True)

    # Acteurs
    buyer_id = db.Column(db.Integer, db.ForeignKey('users.id', ondelete='RESTRICT'),
                         nullable=False, index=True)
    seller_id = db.Column(db.Integer, db.ForeignKey('users.id', ondelete='RESTRICT'),
                          nullable=False, index=True)
    product_id = db.Column(db.Integer, db.ForeignKey('products.id',
                                                     ondelete='RESTRICT'), nullable=False, index=True)

    # Détails de la commande
    quantity = db.Column(db.Integer, default=1, nullable=False)
    unit_price = db.Column(db.Numeric(10, 2), nullable=False)
    total_price = db.Column(db.Numeric(10, 2), nullable=False)

    # ✅ AJOUT : Informations de livraison (MANQUANT DANS VOTRE VERSION)
    delivery_name = db.Column(db.String(200), nullable=False)
    delivery_phone = db.Column(db.String(20), nullable=False)
    delivery_address = db.Column(db.Text, nullable=False)
    delivery_city = db.Column(db.String(100), nullable=False)

    # Statut de la commande
    status = db.Column(
        db.Enum('pending', 'confirmed', 'in_delivery', 'delivered', 'cancelled',
                name='order_statuses'),
        default='pending',
        nullable=False,
        index=True
    )

    # Paiement (COD uniquement pour l'instant)
    payment_method = db.Column(
        db.Enum('cod', name='payment_methods'),
        default='cod',
        nullable=False
    )
    payment_status = db.Column(
        db.Enum('unpaid', 'paid', name='payment_statuses'),
        default='unpaid',
        nullable=False
    )
    paid_at = db.Column(db.DateTime)

    # Notes et commentaires
    notes = db.Column(db.Text)  # Notes du client
    cancellation_reason = db.Column(db.Text)  # Raison d'annulation

    # Timestamps
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow,
                           onupdate=datetime.utcnow, nullable=False)
    confirmed_at = db.Column(db.DateTime)
    delivered_at = db.Column(db.DateTime)

    # ============ RELATIONS ============

    buyer = db.relationship('User', foreign_keys='Order.buyer_id',
                            backref='purchases', lazy='joined')

    seller = db.relationship('User', foreign_keys='Order.seller_id',
                             backref='sales', lazy='joined')

    product = db.relationship('Product', back_populates='orders', lazy='joined')

    status_history = db.relationship('OrderStatusHistory', back_populates='order',
                                     lazy='dynamic', cascade='all, delete-orphan',
                                     order_by='OrderStatusHistory.created_at.desc()')

    # ============ MÉTHODES STATIQUES ============

    @staticmethod
    def generate_order_number():
        """
        Génère un numéro de commande unique
        Format: ORD-YYYYMMDD-XXXX
        Exemple: ORD-20250125-A3F2
        """
        date_part = datetime.utcnow().strftime('%Y%m%d')

        # Générer un code aléatoire de 4 caractères
        chars = string.ascii_uppercase + string.digits
        random_part = ''.join(random.choices(chars, k=4))

        order_number = f"ORD-{date_part}-{random_part}"

        # Vérifier l'unicité (très improbable de collision)
        while Order.query.filter_by(order_number=order_number).first():
            random_part = ''.join(random.choices(chars, k=4))
            order_number = f"ORD-{date_part}-{random_part}"

        return order_number

    # ============ GESTION DU WORKFLOW ============

    def confirm(self, user_id=None):
        """Confirme la commande (vendeur)"""
        if self.status != 'pending':
            return False

        old_status = self.status
        self.status = 'confirmed'
        self.confirmed_at = datetime.utcnow()

        # Enregistrer l'historique
        self._add_status_history(old_status, 'confirmed', user_id)
        return True

    def mark_in_delivery(self, user_id=None):
        """Marque en cours de livraison"""
        if self.status != 'confirmed':
            return False

        old_status = self.status
        self.status = 'in_delivery'

        self._add_status_history(old_status, 'in_delivery', user_id)
        return True

    def mark_delivered(self, user_id=None):
        """Marque comme livrée et payée"""
        if self.status not in ['confirmed', 'in_delivery']:
            return False

        old_status = self.status
        self.status = 'delivered'
        self.delivered_at = datetime.utcnow()

        # COD: paiement effectué à la livraison
        self.payment_status = 'paid'
        self.paid_at = datetime.utcnow()

        self._add_status_history(old_status, 'delivered', user_id)
        return True

    def cancel(self, reason, user_id=None):
        """Annule la commande"""
        if self.status in ['delivered', 'cancelled']:
            return False

        old_status = self.status
        self.status = 'cancelled'
        self.cancellation_reason = reason

        # Remettre le stock si annulation
        if self.product.product_type == 'product':
            self.product.restock(self.quantity)

        self._add_status_history(old_status, 'cancelled', user_id, reason)
        return True

    def _add_status_history(self, old_status, new_status, user_id=None, notes=None):
        """Ajoute une entrée dans l'historique des statuts"""
        history = OrderStatusHistory(
            order_id=self.id,
            old_status=old_status,
            new_status=new_status,
            changed_by=user_id,
            notes=notes
        )
        db.session.add(history)

    # ============ PROPRIÉTÉS ============

    @property
    def is_pending(self):
        return self.status == 'pending'

    @property
    def is_confirmed(self):
        return self.status == 'confirmed'

    @property
    def is_delivered(self):
        return self.status == 'delivered'

    @property
    def is_cancelled(self):
        return self.status == 'cancelled'

    @property
    def can_be_cancelled(self):
        """Peut être annulée si pas encore livrée"""
        return self.status not in ['delivered', 'cancelled']

    @property
    def formatted_total(self):
        return f"{self.total_price:,.0f} FDJ"

    # ============ REPRÉSENTATION ============

    def __repr__(self):
        return f'<Order {self.order_number}>'

    def to_dict(self, include_product=True, include_history=False):
        data = {
            'id': self.id,
            'order_number': self.order_number,
            'quantity': self.quantity,
            'unit_price': float(self.unit_price),
            'total_price': float(self.total_price),
            'formatted_total': self.formatted_total,
            'delivery_name': self.delivery_name,
            'delivery_phone': self.delivery_phone,
            'delivery_address': self.delivery_address,
            'delivery_city': self.delivery_city,
            'status': self.status,
            'payment_method': self.payment_method,
            'payment_status': self.payment_status,
            'notes': self.notes,
            'created_at': self.created_at.isoformat() if self.created_at else None,
            'buyer': {
                'id': self.buyer.id,
                'full_name': self.buyer.full_name,
                'email': self.buyer.email
            } if self.buyer else None,
            'seller': {
                'id': self.seller.id,
                'full_name': self.seller.full_name
            } if self.seller else None
        }

        if include_product and self.product:
            data['product'] = {
                'id': self.product.id,
                'title': self.product.title,
                'slug': self.product.slug,
                'main_image': self.product.main_image
            }

        if include_history:
            data['history'] = [
                {
                    'old_status': h.old_status,
                    'new_status': h.new_status,
                    'created_at': h.created_at.isoformat(),
                    'notes': h.notes
                }
                for h in self.status_history.all()
            ]

        return data


class OrderStatusHistory(db.Model):
    """
    Historique des changements de statut de commande
    Permet de tracer toutes les modifications pour audit et suivi
    """

    __tablename__ = 'order_status_history'

    id = db.Column(db.Integer, primary_key=True)
    order_id = db.Column(db.Integer, db.ForeignKey('orders.id', ondelete='CASCADE'),
                         nullable=False, index=True)

    old_status = db.Column(db.String(50))
    new_status = db.Column(db.String(50), nullable=False)

    changed_by = db.Column(db.Integer, db.ForeignKey('users.id', ondelete='SET NULL'))
    notes = db.Column(db.Text)

    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)

    # Relations
    order = db.relationship('Order', back_populates='status_history')
    user = db.relationship('User', backref='order_changes')

    def __repr__(self):
        return f'<OrderStatusHistory {self.order_id}: {self.old_status} -> {self.new_status}>'