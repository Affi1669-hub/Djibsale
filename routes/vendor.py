"""
Blueprint Vendor (Vendeur)
Gestion complète de la boutique, produits, commandes
"""

from flask import Blueprint, render_template, redirect, url_for, flash, request, jsonify
from flask_login import login_required, current_user
from functools import wraps
from werkzeug.utils import secure_filename

from models import db
from models.Shop import Shop
from models.Product import Product, ProductImage
from models.Order import Order
from models.Category import Category
from utils.file_handler import save_product_image, delete_product_image

# Créer le blueprint
vendor_bp = Blueprint('vendor', __name__)


def vendor_required(f):
    """Décorateur : vérifie que l'utilisateur a une boutique"""
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if not current_user.is_authenticated:
            flash('Veuillez vous connecter', 'warning')
            return redirect(url_for('auth.login'))

        if not current_user.has_shop:
            flash('Vous devez avoir une boutique pour accéder à cette page', 'warning')
            return redirect(url_for('client.dashboard'))

        return f(*args, **kwargs)
    return decorated_function


@vendor_bp.route('/dashboard')
@login_required
@vendor_required
def dashboard():
    """Dashboard vendeur avec statistiques"""

    shop = current_user.active_shop

    # Statistiques
    stats = {
        'total_products': shop.get_total_products(),
        'active_products': shop.get_active_products(),
        'total_orders': shop.get_total_orders(),
        'total_revenue': shop.get_total_revenue(),
        'days_until_expiration': shop.days_until_expiration
    }

    # Dernières commandes
    recent_orders = Order.query.filter_by(
        seller_id=current_user.id
    ).order_by(Order.created_at.desc()).limit(5).all()

    # Produits les plus vendus
    best_products = shop.get_best_selling_products(limit=5)

    return render_template(
        'vendor/dashboard.html',
        shop=shop,
        stats=stats,
        recent_orders=recent_orders,
        best_products=best_products
    )


@vendor_bp.route('/products')
@login_required
@vendor_required
def products_list():
    """Liste des produits de la boutique"""

    shop = current_user.active_shop
    page = request.args.get('page', 1, type=int)
    status_filter = request.args.get('status', '')

    # Base query
    query = Product.query.filter_by(shop_id=shop.id)

    # Filtre par statut
    if status_filter:
        query = query.filter_by(status=status_filter)

    # Pagination
    products_paginated = query.order_by(
        Product.created_at.desc()
    ).paginate(page=page, per_page=12, error_out=False)

    return render_template(
        'vendor/products_list.html',
        products=products_paginated.items,
        pagination=products_paginated
    )


@vendor_bp.route('/products/new', methods=['GET', 'POST'])
@login_required
@vendor_required
def product_form():
    """Formulaire de création/édition de produit"""

    # Récupérer le produit si édition
    product_id = request.args.get('product_id', type=int)
    product = None

    if product_id:
        product = Product.query.get_or_404(product_id)
        # Vérifier que c'est bien son produit
        if product.shop_id != current_user.active_shop.id:
            flash('Produit non trouvé', 'danger')
            return redirect(url_for('vendor.products_list'))

    if request.method == 'POST':
        try:
            # Récupérer les données du formulaire
            title = request.form.get('title', '').strip()
            description = request.form.get('description', '').strip()
            category_id = request.form.get('category_id', type=int)
            product_type = request.form.get('product_type', 'product')
            price = request.form.get('price', type=float)
            negotiable = request.form.get('negotiable') == '1'
            stock_quantity = request.form.get('stock_quantity', 0, type=int)
            low_stock_alert = request.form.get('low_stock_alert', 5, type=int)
            city = request.form.get('city', '').strip()
            address = request.form.get('address', '').strip()
            meta_keywords = request.form.get('meta_keywords', '').strip()

            # Validation
            if not title or len(title) < 10:
                flash('Le titre doit contenir au moins 10 caractères', 'danger')
                return render_template('vendor/product_form.html',
                                      product=product,
                                      categories=Category.query.filter_by(is_active=True).all())

            if not description or len(description) < 20:
                flash('La description doit contenir au moins 20 caractères', 'danger')
                return render_template('vendor/product_form.html',
                                      product=product,
                                      categories=Category.query.filter_by(is_active=True).all())

            if not price or price <= 0:
                flash('Le prix doit être supérieur à 0', 'danger')
                return render_template('vendor/product_form.html',
                                      product=product,
                                      categories=Category.query.filter_by(is_active=True).all())

            # Créer ou mettre à jour le produit
            if product:
                # Mise à jour
                product.title = title
                product.description = description
                product.category_id = category_id
                product.product_type = product_type
                product.price = price
                product.negotiable = negotiable
                product.stock_quantity = stock_quantity if product_type == 'product' else 0
                product.low_stock_alert = low_stock_alert
                product.city = city
                product.address = address
                product.meta_keywords = meta_keywords

                # Régénérer le slug si le titre a changé
                if title != product.title:
                    product.generate_slug()

                message = 'Produit mis à jour avec succès'
            else:
                # Création
                product = Product(
                    user_id=current_user.id,
                    shop_id=current_user.active_shop.id,
                    title=title,
                    description=description,
                    category_id=category_id,
                    product_type=product_type,
                    price=price,
                    negotiable=negotiable,
                    stock_quantity=stock_quantity if product_type == 'product' else 0,
                    low_stock_alert=low_stock_alert,
                    city=city,
                    address=address,
                    meta_keywords=meta_keywords,
                    status='pending',  # En attente de validation
                    is_active=True
                )
                product.generate_slug()
                db.session.add(product)
                message = 'Produit créé avec succès ! En attente de validation.'

            # Gestion de l'image principale
            main_image = request.files.get('main_image')
            if main_image and main_image.filename:
                # Supprimer l'ancienne image si mise à jour
                if product.main_image:
                    delete_product_image(product.main_image)

                # Sauvegarder la nouvelle image
                result = save_product_image(main_image)
                if result:
                    product.main_image = result['url']
                else:
                    flash('Erreur lors du téléchargement de l\'image', 'warning')

            # Gestion des images supplémentaires
            additional_images = request.files.getlist('additional_images')
            for img_file in additional_images:
                if img_file and img_file.filename:
                    result = save_product_image(img_file)
                    if result:
                        img = ProductImage(
                            product_id=product.id,
                            image_url=result['url']
                        )
                        db.session.add(img)

            db.session.commit()

            flash(message, 'success')
            return redirect(url_for('vendor.products_list'))

        except Exception as e:
            db.session.rollback()
            print(f"Erreur création/édition produit: {e}")
            flash('Une erreur est survenue. Veuillez réessayer.', 'danger')

    # GET : Afficher le formulaire
    categories = Category.query.filter_by(is_active=True).all()
    return render_template(
        'vendor/product_form.html',
        product=product,
        categories=categories
    )


@vendor_bp.route('/products/<int:product_id>/delete', methods=['POST'])
@login_required
@vendor_required
def delete_product(product_id):
    """Supprimer un produit"""

    product = Product.query.get_or_404(product_id)

    # Vérifier que c'est bien son produit
    if product.shop_id != current_user.active_shop.id:
        return jsonify({'success': False, 'error': 'Non autorisé'}), 403

    try:
        # Supprimer les images
        if product.main_image:
            delete_product_image(product.main_image)

        for img in product.images.all():
            delete_product_image(img.image_url)

        # Supprimer le produit
        db.session.delete(product)
        db.session.commit()

        return jsonify({'success': True, 'message': 'Produit supprimé'})

    except Exception as e:
        db.session.rollback()
        print(f"Erreur suppression produit: {e}")
        return jsonify({'success': False, 'error': 'Erreur lors de la suppression'}), 500


@vendor_bp.route('/products/<int:product_id>/restock', methods=['POST'])
@login_required
@vendor_required
def restock_product(product_id):
    """Réapprovisionner un produit"""

    product = Product.query.get_or_404(product_id)

    # Vérifier que c'est bien son produit
    if product.shop_id != current_user.active_shop.id:
        return jsonify({'success': False, 'error': 'Non autorisé'}), 403

    try:
        data = request.get_json()
        quantity = data.get('quantity', 0)

        if quantity <= 0:
            return jsonify({'success': False, 'error': 'Quantité invalide'}), 400

        # Réapprovisionner
        product.restock(quantity)
        db.session.commit()

        return jsonify({
            'success': True,
            'message': 'Stock mis à jour',
            'new_stock': product.stock_quantity
        })

    except Exception as e:
        db.session.rollback()
        print(f"Erreur réapprovisionnement: {e}")
        return jsonify({'success': False, 'error': 'Erreur'}), 500


@vendor_bp.route('/orders')
@login_required
@vendor_required
def orders_list():
    """Liste des commandes reçues"""

    page = request.args.get('page', 1, type=int)
    status_filter = request.args.get('status', 'all')

    query = Order.query.filter_by(seller_id=current_user.id)

    if status_filter != 'all':
        query = query.filter_by(status=status_filter)

    orders = query.order_by(Order.created_at.desc()).paginate(
        page=page, per_page=20, error_out=False
    )

    return render_template(
        'vendor/orders.html',
        orders=orders.items,
        pagination=orders,
        status_filter=status_filter
    )


@vendor_bp.route('/orders/<int:order_id>/update-status', methods=['POST'])
@login_required
@vendor_required
def update_order_status(order_id):
    """Mettre à jour le statut d'une commande"""

    order = Order.query.get_or_404(order_id)

    # Vérifier que c'est bien sa commande
    if order.seller_id != current_user.id:
        return jsonify({'success': False, 'error': 'Non autorisé'}), 403

    try:
        data = request.get_json()
        new_status = data.get('status')

        # Mettre à jour selon le statut
        if new_status == 'confirmed':
            success = order.confirm(current_user.id)
        elif new_status == 'in_delivery':
            success = order.mark_in_delivery(current_user.id)
        elif new_status == 'delivered':
            success = order.mark_delivered(current_user.id)
        else:
            return jsonify({'success': False, 'error': 'Statut invalide'}), 400

        if success:
            db.session.commit()
            return jsonify({'success': True, 'message': 'Statut mis à jour'})
        else:
            return jsonify({'success': False, 'error': 'Impossible de changer le statut'}), 400

    except Exception as e:
        db.session.rollback()
        print(f"Erreur mise à jour statut: {e}")
        return jsonify({'success': False, 'error': 'Erreur'}), 500


@vendor_bp.route('/analytics')
@login_required
@vendor_required
def analytics():
    """Analytics et statistiques détaillées"""

    shop = current_user.active_shop

    # Stats globales
    stats = {
        'total_products': shop.get_total_products(),
        'active_products': shop.get_active_products(),
        'total_orders': shop.get_total_orders(),
        'total_revenue': shop.get_total_revenue()
    }

    # Top 10 produits
    best_products = shop.get_best_selling_products(limit=10)

    # Commandes par statut
    orders_by_status = db.session.query(
        Order.status,
        db.func.count(Order.id)
    ).filter(
        Order.seller_id == current_user.id
    ).group_by(Order.status).all()

    return render_template(
        'vendor/analytics.html',
        shop=shop,
        stats=stats,
        best_products=best_products,
        orders_by_status=orders_by_status
    )


@vendor_bp.route('/shop/settings', methods=['GET', 'POST'])
@login_required
@vendor_required
def shop_settings():
    """Paramètres de la boutique"""

    shop = current_user.active_shop

    if request.method == 'POST':
        try:
            # Récupérer les données
            shop_name = request.form.get('shop_name', '').strip()
            description = request.form.get('description', '').strip()
            phone = request.form.get('phone', '').strip()
            city = request.form.get('city', '').strip()
            address = request.form.get('address', '').strip()

            # Validation
            if not shop_name or len(shop_name) < 3:
                flash('Le nom de la boutique doit contenir au moins 3 caractères', 'danger')
                return render_template('vendor/shop_settings.html', shop=shop)

            # Mise à jour
            shop.shop_name = shop_name
            shop.description = description
            shop.phone = phone
            shop.city = city
            shop.address = address

            # Gestion du logo
            logo = request.files.get('logo')
            if logo and logo.filename:
                from utils.file_handler import save_shop_logo
                result = save_shop_logo(logo)
                if result:
                    shop.logo = result['url']

            # Gestion de la bannière
            banner = request.files.get('banner')
            if banner and banner.filename:
                from utils.file_handler import save_shop_banner
                result = save_shop_banner(banner)
                if result:
                    shop.banner = result['url']

            db.session.commit()

            flash('Paramètres mis à jour avec succès', 'success')
            return redirect(url_for('vendor.shop_settings'))

        except Exception as e:
            db.session.rollback()
            print(f"Erreur mise à jour boutique: {e}")
            flash('Erreur lors de la mise à jour', 'danger')

    return render_template('vendor/shop_settings.html', shop=shop)