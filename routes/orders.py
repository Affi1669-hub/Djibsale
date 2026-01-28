
"""Blueprint Orders - Gestion des commandes"""

from flask import Blueprint, render_template, request, redirect, url_for, flash, jsonify
from flask_login import login_required, current_user
from models import db
from models.Order import Order
from models.Product import Product
from models.Notification import Notification

orders_bp = Blueprint('orders', __name__)


@orders_bp.route('/checkout/<int:product_id>', methods=['GET', 'POST'])
@login_required
def checkout(product_id):
    """Page de commande (checkout)"""

    product = Product.query.get_or_404(product_id)

    # Vérifier disponibilité
    if not product.is_active or not product.is_in_stock:
        flash('Ce produit n\'est plus disponible', 'warning')
        return redirect(url_for('products.catalog'))

    if request.method == 'POST':
        # Récupérer les données
        quantity = int(request.form.get('quantity', 1))
        delivery_name = request.form.get('delivery_name', '').strip()
        delivery_phone = request.form.get('delivery_phone', '').strip()
        delivery_address = request.form.get('delivery_address', '').strip()
        delivery_city = request.form.get('delivery_city', '').strip()
        notes = request.form.get('notes', '').strip()

        # Validation
        if not all([delivery_name, delivery_phone, delivery_address, delivery_city]):
            flash('Tous les champs de livraison sont requis', 'danger')
            return render_template('shop/checkout.html', product=product)

        # Vérifier le stock
        if not product.reduce_stock(quantity):
            flash('Stock insuffisant', 'danger')
            return render_template('shop/checkout.html', product=product)

        try:
            # Créer la commande
            order = Order(
                order_number=Order.generate_order_number(),
                buyer_id=current_user.id,
                seller_id=product.user_id,
                product_id=product.id,
                quantity=quantity,
                unit_price=product.price,
                total_price=product.price * quantity,
                delivery_name=delivery_name,
                delivery_phone=delivery_phone,
                delivery_address=delivery_address,
                delivery_city=delivery_city,
                notes=notes
            )

            db.session.add(order)
            db.session.commit()

            # Notification au vendeur
            Notification.create_notification(
                user_id=product.user_id,
                type='order_received',
                title='Nouvelle commande!',
                message=f'Vous avez reçu une commande pour {product.title}',
                link=url_for('vendor.orders_list')
            )
            db.session.commit()

            flash('Commande passée avec succès!', 'success')
            return redirect(url_for('client.order_detail', order_id=order.id))

        except Exception as e:
            db.session.rollback()
            # Remettre le stock
            product.restock(quantity)
            db.session.commit()

            flash('Erreur lors de la commande', 'danger')
            return render_template('shop/checkout.html', product=product)

    return render_template('shop/checkout.html', product=product)


@orders_bp.route('/<int:order_id>/cancel', methods=['POST'])
@login_required
def cancel_order(order_id):
    """Annuler une commande"""

    order = Order.query.get_or_404(order_id)

    # Vérifier les permissions
    if order.buyer_id != current_user.id and order.seller_id != current_user.id:
        return jsonify({'error': 'Non autorisé'}), 403

    if not order.can_be_cancelled:
        return jsonify({'error': 'Cette commande ne peut plus être annulée'}), 400

    reason = request.form.get('reason', 'Annulation par l\'utilisateur')

    if order.cancel(reason, current_user.id):
        db.session.commit()
        return jsonify({'success': True, 'message': 'Commande annulée'})

    return jsonify({'error': 'Erreur lors de l\'annulation'}), 500