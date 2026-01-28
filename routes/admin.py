"""
Blueprint Admin
Gestion complète de la plateforme
"""

from flask import Blueprint, render_template, redirect, url_for, flash, request, jsonify
from flask_login import login_required, current_user
from functools import wraps

from models import db
from models import Post
from models.User import User
from models.Shop import Shop
from models.Product import Product
from models.Post import Post
from models.Order import Order
from models.Notification import Notification
from utils.email_service import send_shop_approval_notification, send_shop_rejection_notification

# Créer le blueprint
admin_bp = Blueprint('admin', __name__)


def admin_required(f):
    """Décorateur : vérifie que l'utilisateur est admin"""
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if not current_user.is_authenticated:
            flash('Veuillez vous connecter', 'warning')
            return redirect(url_for('auth.login'))

        if not current_user.is_admin:
            flash('Accès réservé aux administrateurs', 'danger')
            return redirect(url_for('client.dashboard'))

        return f(*args, **kwargs)
    return decorated_function


@admin_bp.route('/dashboard')
@login_required
@admin_required
def dashboard():
    """Dashboard admin avec statistiques globales"""

    # Statistiques générales
    stats = {
        'total_users': User.query.count(),
        'total_shops': Shop.query.count(),
        'pending_shops': Shop.query.filter_by(approval_status='pending').count(),
        'total_products': Product.query.count(),
        'pending_products': Product.query.filter_by(status='pending').count(),
        'total_posts': Post.query.count(),
        'pending_posts': Post.query.filter_by(status='pending').count(),
        'total_orders': Order.query.count(),
        'total_revenue': db.session.query(
            db.func.sum(Order.total_price)
        ).filter(Order.payment_status == 'paid').scalar() or 0
    }

    # Dernières inscriptions
    recent_users = User.query.order_by(User.created_at.desc()).limit(5).all()

    # Boutiques en attente
    pending_shops = Shop.query.filter_by(
        approval_status='pending'
    ).order_by(Shop.created_at.desc()).limit(5).all()

    return render_template(
        'admin/dashboard.html',
        stats=stats,
        recent_users=recent_users,
        pending_shops=pending_shops
    )


@admin_bp.route('/users')
@login_required
@admin_required
def users():
    """Gestion des utilisateurs"""

    page = request.args.get('page', 1, type=int)
    search = request.args.get('search', '')
    role_filter = request.args.get('role', '')

    # Base query
    query = User.query

    # Recherche
    if search:
        query = query.filter(
            db.or_(
                User.email.ilike(f'%{search}%'),
                User.first_name.ilike(f'%{search}%'),
                User.last_name.ilike(f'%{search}%')
            )
        )

    # Filtre par rôle
    if role_filter:
        query = query.filter_by(role=role_filter)

    # Pagination
    users_paginated = query.order_by(User.created_at.desc()).paginate(
        page=page, per_page=20, error_out=False
    )

    return render_template(
        'admin/users.html',
        users=users_paginated.items,
        pagination=users_paginated,
        search=search,
        role_filter=role_filter
    )


@admin_bp.route('/users/<int:user_id>/toggle-status', methods=['POST'])
@login_required
@admin_required
def toggle_user_status(user_id):
    """Activer/Désactiver un utilisateur"""

    user = User.query.get_or_404(user_id)

    # Ne pas se désactiver soi-même
    if user.id == current_user.id:
        return jsonify({'success': False, 'error': 'Vous ne pouvez pas vous désactiver'}), 400

    try:
        user.is_active = not user.is_active
        db.session.commit()

        status = 'activé' if user.is_active else 'désactivé'
        return jsonify({'success': True, 'message': f'Utilisateur {status}', 'is_active': user.is_active})

    except Exception as e:
        db.session.rollback()
        print(f"Erreur toggle user status: {e}")
        return jsonify({'success': False, 'error': 'Erreur'}), 500


@admin_bp.route('/shops')
@login_required
@admin_required
def shops():
    """Gestion des boutiques"""

    page = request.args.get('page', 1, type=int)
    status = request.args.get('status', 'all')

    # Base query
    query = Shop.query

    # Filtre par statut
    if status != 'all':
        query = query.filter_by(approval_status=status)

    # Pagination
    shops_paginated = query.order_by(Shop.created_at.desc()).paginate(
        page=page, per_page=12, error_out=False
    )

    return render_template(
        'admin/shops.html',
        shops=shops_paginated.items,
        pagination=shops_paginated,
        status_filter=status
    )


@admin_bp.route('/shops/<int:shop_id>/approve', methods=['POST'])
@login_required
@admin_required
def approve_shop(shop_id):
    """Approuver une boutique"""

    shop = Shop.query.get_or_404(shop_id)

    if shop.approval_status == 'approved':
        return jsonify({'success': False, 'error': 'Déjà approuvée'}), 400

    try:
        # Approuver
        shop.approve(current_user.id)

        # Créer notification
        Notification.create_notification(
            user_id=shop.user_id,
            type='shop_approved',
            title='Boutique approuvée !',
            message=f'Félicitations ! Votre boutique "{shop.shop_name}" a été approuvée.',
            link=url_for('vendor.dashboard')
        )

        db.session.commit()

        # Envoyer email
        try:
            send_shop_approval_notification(shop)
        except Exception as e:
            print(f"Erreur envoi email: {e}")

        return jsonify({'success': True, 'message': 'Boutique approuvée'})

    except Exception as e:
        db.session.rollback()
        print(f"Erreur approbation boutique: {e}")
        return jsonify({'success': False, 'error': 'Erreur'}), 500


@admin_bp.route('/shops/<int:shop_id>/reject', methods=['POST'])
@login_required
@admin_required
def reject_shop(shop_id):
    """Rejeter une boutique"""

    shop = Shop.query.get_or_404(shop_id)

    try:
        data = request.get_json()
        reason = data.get('reason', '').strip()

        if not reason:
            return jsonify({'success': False, 'error': 'Raison requise'}), 400

        # Rejeter
        shop.reject(current_user.id, reason)

        # Créer notification
        Notification.create_notification(
            user_id=shop.user_id,
            type='shop_rejected',
            title='Boutique non approuvée',
            message=f'Votre boutique "{shop.shop_name}" n\'a pas été approuvée. Raison: {reason}',
            link=url_for('vendor.shop_settings')
        )

        db.session.commit()

        # Envoyer email
        try:
            send_shop_rejection_notification(shop)
        except Exception as e:
            print(f"Erreur envoi email: {e}")

        return jsonify({'success': True, 'message': 'Boutique rejetée'})

    except Exception as e:
        db.session.rollback()
        print(f"Erreur rejet boutique: {e}")
        return jsonify({'success': False, 'error': 'Erreur'}), 500


@admin_bp.route('/shops/<int:shop_id>/suspend', methods=['POST'])
@login_required
@admin_required
def suspend_shop(shop_id):
    """Suspendre une boutique"""

    shop = Shop.query.get_or_404(shop_id)

    try:
        shop.is_active = False

        # Désactiver aussi tous ses produits
        Product.query.filter_by(shop_id=shop.id).update({'is_active': False})

        # Notification
        Notification.create_notification(
            user_id=shop.user_id,
            type='shop_suspended',
            title='Boutique suspendue',
            message=f'Votre boutique "{shop.shop_name}" a été suspendue. Contactez le support.',
            link=None
        )

        db.session.commit()

        return jsonify({'success': True, 'message': 'Boutique suspendue'})

    except Exception as e:
        db.session.rollback()
        print(f"Erreur suspension boutique: {e}")
        return jsonify({'success': False, 'error': 'Erreur'}), 500


@admin_bp.route('/products')
@login_required
@admin_required
def products():
    """Gestion des produits"""

    page = request.args.get('page', 1, type=int)
    status = request.args.get('status', '')

    # Base query
    query = Product.query

    # Filtre par statut
    if status:
        query = query.filter_by(status=status)

    # Pagination
    products_paginated = query.order_by(Product.created_at.desc()).paginate(
        page=page, per_page=24, error_out=False
    )

    return render_template(
        'admin/products.html',
        products=products_paginated.items,
        pagination=products_paginated
    )


@admin_bp.route('/products/<int:product_id>/approve', methods=['POST'])
@login_required
@admin_required
def approve_product(product_id):
    """Approuver un produit"""

    product = Product.query.get_or_404(product_id)

    if product.status == 'approved':
        return jsonify({'success': False, 'error': 'Déjà approuvé'}), 400

    try:
        product.approve()

        # Notification au vendeur
        Notification.create_notification(
            user_id=product.user_id,
            type='product_approved',
            title='Produit approuvé !',
            message=f'Votre produit "{product.title}" est maintenant visible publiquement.',
            link=url_for('products.product_detail', slug=product.slug)
        )

        db.session.commit()

        return jsonify({'success': True, 'message': 'Produit approuvé'})

    except Exception as e:
        db.session.rollback()
        print(f"Erreur approbation produit: {e}")
        return jsonify({'success': False, 'error': 'Erreur'}), 500


@admin_bp.route('/products/<int:product_id>/reject', methods=['POST'])
@login_required
@admin_required
def reject_product(product_id):
    """Rejeter un produit"""

    product = Product.query.get_or_404(product_id)

    try:
        data = request.get_json()
        reason = data.get('reason', '').strip()

        if not reason:
            return jsonify({'success': False, 'error': 'Raison requise'}), 400

        product.reject(reason)

        # Notification au vendeur
        Notification.create_notification(
            user_id=product.user_id,
            type='product_rejected',
            title='Produit non approuvé',
            message=f'Votre produit "{product.title}" n\'a pas été approuvé. Raison: {reason}',
            link=url_for('vendor.product_form', product_id=product.id)
        )

        db.session.commit()

        return jsonify({'success': True, 'message': 'Produit rejeté'})

    except Exception as e:
        db.session.rollback()
        print(f"Erreur rejet produit: {e}")
        return jsonify({'success': False, 'error': 'Erreur'}), 500


@admin_bp.route('/products/<int:product_id>/delete', methods=['POST'])
@login_required
@admin_required
def delete_product(product_id):
    """Supprimer un produit"""

    product = Product.query.get_or_404(product_id)

    try:
        # Supprimer les images
        from utils.file_handler import delete_product_image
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
        return jsonify({'success': False, 'error': 'Erreur'}), 500


@admin_bp.route('/orders')
@login_required
@admin_required
def orders():
    """Vue globale des commandes"""

    page = request.args.get('page', 1, type=int)
    status = request.args.get('status', '')

    # Base query
    query = Order.query

    # Filtre par statut
    if status:
        query = query.filter_by(status=status)

    # Pagination
    orders_paginated = query.order_by(Order.created_at.desc()).paginate(
        page=page, per_page=20, error_out=False
    )

    return render_template(
        'admin/orders.html',
        orders=orders_paginated.items,
        pagination=orders_paginated
    )


@admin_bp.route('/settings')
@login_required
@admin_required
def settings():
    """Paramètres de la plateforme"""

    # Stats pour les paramètres
    stats = {
        'total_users': User.query.count(),
        'active_users': User.query.filter_by(is_active=True).count(),
        'total_shops': Shop.query.count(),
        'active_shops': Shop.query.filter_by(
            is_active=True,
            approval_status='approved'
        ).count(),
        'total_products': Product.query.count(),
        'active_products': Product.query.filter_by(
            is_active=True,
            status='approved'
        ).count(),
        'total_orders': Order.query.count(),
        'total_revenue': db.session.query(
            db.func.sum(Order.total_price)
        ).filter(Order.payment_status == 'paid').scalar() or 0
    }

    return render_template('admin/settings.html', stats=stats)


@admin_bp.route('/posts')
@login_required
@admin_required
def posts():
    """Gestion des posts (annonces simples)"""

    page = request.args.get('page', 1, type=int)
    status = request.args.get('status', '')

    # Base query
    query = Post.query

    # Filtre par statut
    if status:
        query = query.filter_by(status=status)

    # Pagination
    posts_paginated = query.order_by(Post.created_at.desc()).paginate(
        page=page, per_page=24, error_out=False
    )

    return render_template(
        'admin/posts.html',
        posts=posts_paginated.items,
        pagination=posts_paginated
    )


@admin_bp.route('/posts/<int:post_id>/approve', methods=['POST'])
@login_required
@admin_required
def approve_post(post_id):
    """Approuver un post"""

    post = Post.query.get_or_404(post_id)

    if post.status == 'approved':
        return jsonify({'success': False, 'error': 'Déjà approuvé'}), 400

    try:
        post.approve()

        # Notification à l'auteur
        Notification.create_notification(
            user_id=post.user_id,
            type='post_approved',
            title='Annonce approuvée !',
            message=f'Votre annonce "{post.title}" est maintenant visible publiquement.',
            link=url_for('posts.post_detail', slug=post.slug)
        )

        db.session.commit()

        return jsonify({'success': True, 'message': 'Post approuvé'})

    except Exception as e:
        db.session.rollback()
        print(f"Erreur approbation post: {e}")
        return jsonify({'success': False, 'error': 'Erreur'}), 500


@admin_bp.route('/posts/<int:post_id>/reject', methods=['POST'])
@login_required
@admin_required
def reject_post(post_id):
    """Rejeter un post"""

    post = Post.query.get_or_404(post_id)

    try:
        data = request.get_json()
        reason = data.get('reason', '').strip()

        if not reason:
            return jsonify({'success': False, 'error': 'Raison requise'}), 400

        post.reject(reason)

        # Notification à l'auteur
        Notification.create_notification(
            user_id=post.user_id,
            type='post_rejected',
            title='Annonce non approuvée',
            message=f'Votre annonce "{post.title}" n\'a pas été approuvée. Raison: {reason}',
            link=url_for('posts.create_post')
        )

        db.session.commit()

        return jsonify({'success': True, 'message': 'Post rejeté'})

    except Exception as e:
        db.session.rollback()
        print(f"Erreur rejet post: {e}")
        return jsonify({'success': False, 'error': 'Erreur'}), 500


@admin_bp.route('/posts/<int:post_id>/delete', methods=['POST'])
@login_required
@admin_required
def delete_post(post_id):
    """Supprimer un post"""

    post = Post.query.get_or_404(post_id)

    try:
        # Supprimer les images
        from utils.file_handler import delete_product_image
        if post.main_image:
            delete_product_image(post.main_image)

        for img in post.images.all():
            delete_product_image(img.image_url)

        # Supprimer le post
        db.session.delete(post)
        db.session.commit()

        return jsonify({'success': True, 'message': 'Post supprimé'})

    except Exception as e:
        db.session.rollback()
        print(f"Erreur suppression post: {e}")
        return jsonify({'success': False, 'error': 'Erreur'}), 500