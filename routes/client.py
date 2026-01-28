"""
Blueprint Client
Espace personnel de l'acheteur : dashboard, profil, commandes, favoris
"""

from flask import Blueprint, render_template, redirect, url_for, flash, request
from flask_login import login_required, current_user
import jsonify
from models import db
from models.Order import Order
from models.Favorite import Favorite
from models.Product import Product
from models.Notification import Notification

# Créer le blueprint
client_bp = Blueprint('client', __name__)


@client_bp.route('/dashboard')
@login_required
def dashboard():
    """
    Dashboard client
    Vue d'ensemble : commandes récentes, favoris, notifications
    """

    # Statistiques rapides
    total_orders = Order.query.filter_by(buyer_id=current_user.id).count()
    pending_orders = Order.query.filter_by(
        buyer_id=current_user.id,
        status='pending'
    ).count()

    # Dernières commandes (5 plus récentes)
    recent_orders = Order.query.filter_by(
        buyer_id=current_user.id
    ).order_by(Order.created_at.desc()).limit(5).all()

    # Favoris
    favorites_count = Favorite.query.filter_by(user_id=current_user.id).count()

    # Notifications non lues
    unread_notifications = Notification.query.filter_by(
        user_id=current_user.id,
        is_read=False
    ).count()

    return render_template(
        'client/dashboard.html',
        total_orders=total_orders,
        pending_orders=pending_orders,
        recent_orders=recent_orders,
        favorites_count=favorites_count,
        unread_notifications=unread_notifications
    )


@client_bp.route('/profile', methods=['GET', 'POST'])
@login_required
def profile():
    """
    Profil utilisateur
    Permet de modifier ses informations personnelles
    """

    if request.method == 'POST':
        # Récupérer les données
        first_name = request.form.get('first_name', '').strip()
        last_name = request.form.get('last_name', '').strip()
        phone = request.form.get('phone', '').strip()

        # Validation
        if not first_name or not last_name:
            flash('Prénom et nom requis', 'danger')
            return render_template('client/profile.html')

        # Mise à jour
        try:
            current_user.first_name = first_name
            current_user.last_name = last_name
            current_user.phone = phone

            db.session.commit()

            flash('Profil mis à jour avec succès!', 'success')
            return redirect(url_for('client.profile'))

        except Exception as e:
            db.session.rollback()
            flash('Erreur lors de la mise à jour', 'danger')

    return render_template('client/profile.html')


# AJOUTER CES 3 ROUTES À LA FIN DE routes/client.py

@client_bp.route('/change-password', methods=['POST'])
@login_required
def change_password():
    """Changer le mot de passe"""
    from models import db

    current_password = request.form.get('current_password')
    new_password = request.form.get('new_password')
    confirm_password = request.form.get('confirm_password')

    # Validation
    if not current_password or not new_password:
        flash('Tous les champs sont requis', 'danger')
        return redirect(url_for('client.profile'))

    # Vérifier le mot de passe actuel
    if not current_user.check_password(current_password):
        flash('Mot de passe actuel incorrect', 'danger')
        return redirect(url_for('client.profile'))

    # Vérifier la longueur du nouveau mot de passe
    if len(new_password) < 8:
        flash('Le nouveau mot de passe doit contenir au moins 8 caractères', 'danger')
        return redirect(url_for('client.profile'))

    # Vérifier la confirmation
    if new_password != confirm_password:
        flash('Les mots de passe ne correspondent pas', 'danger')
        return redirect(url_for('client.profile'))

    # Changer le mot de passe
    current_user.set_password(new_password)
    db.session.commit()

    flash('Mot de passe changé avec succès', 'success')
    return redirect(url_for('client.profile'))


@client_bp.route('/upload-avatar', methods=['POST'])
@login_required
def upload_avatar():
    """Upload de l'avatar utilisateur"""
    from models import db
    from utils.file_handler import save_profile_avatar, FileHandler

    avatar_file = request.files.get('avatar')

    if not avatar_file or avatar_file.filename == '':
        flash('Aucun fichier sélectionné', 'warning')
        return redirect(url_for('client.profile'))

    # Vérifier le type de fichier
    if not FileHandler.allowed_file(avatar_file.filename):
        flash('Format de fichier non autorisé. Utilisez PNG, JPG, JPEG ou GIF', 'danger')
        return redirect(url_for('client.profile'))

    try:
        # Supprimer l'ancien avatar si ce n'est pas celui par défaut
        if current_user.avatar and current_user.avatar != 'default-avatar.png':
            from utils.file_handler import FileHandler
            FileHandler.delete_image(current_user.avatar, 'profiles')

        # Sauvegarder le nouveau
        result = save_profile_avatar(avatar_file)

        if result:
            current_user.avatar = result['filename']
            db.session.commit()
            flash('Photo de profil mise à jour avec succès', 'success')
        else:
            flash('Erreur lors de l\'upload de l\'image', 'danger')

    except Exception as e:
        db.session.rollback()
        print(f"Erreur upload avatar: {e}")
        flash('Erreur lors de l\'upload', 'danger')

    return redirect(url_for('client.profile'))


@client_bp.route('/delete-account', methods=['POST'])
@login_required
def delete_account():
    """Supprimer le compte utilisateur"""
    from models import db
    from flask_login import logout_user

    confirm_email = request.form.get('confirm_email', '').strip().lower()

    # Vérifier que l'email correspond
    if confirm_email != current_user.email:
        flash('L\'email ne correspond pas', 'danger')
        return redirect(url_for('client.profile'))

    try:
        user_name = current_user.full_name

        # Supprimer l'avatar si ce n'est pas celui par défaut
        if current_user.avatar and current_user.avatar != 'default-avatar.png':
            from utils.file_handler import FileHandler
            FileHandler.delete_image(current_user.avatar, 'profiles')

        # Supprimer l'utilisateur (les relations en cascade supprimeront le reste)
        db.session.delete(current_user)
        db.session.commit()

        # Déconnecter
        logout_user()

        flash(f'Compte de {user_name} supprimé avec succès', 'info')
        return redirect(url_for('index'))

    except Exception as e:
        db.session.rollback()
        print(f"Erreur suppression compte: {e}")
        flash('Erreur lors de la suppression du compte', 'danger')
        return redirect(url_for('client.profile'))
@client_bp.route('/orders')
@login_required
def orders():
    """
    Liste de toutes les commandes du client
    Avec pagination
    """

    page = request.args.get('page', 1, type=int)
    status_filter = request.args.get('status', 'all')

    # Base query
    query = Order.query.filter_by(buyer_id=current_user.id)

    # Filtrer par statut si demandé
    if status_filter != 'all':
        query = query.filter_by(status=status_filter)

    # Pagination
    orders_paginated = query.order_by(
        Order.created_at.desc()
    ).paginate(page=page, per_page=10, error_out=False)

    return render_template(
        'client/orders.html',
        orders=orders_paginated.items,
        pagination=orders_paginated,
        status_filter=status_filter
    )


@client_bp.route('/orders/<int:order_id>')
@login_required
def order_detail(order_id):
    """
    Détail d'une commande spécifique
    """

    order = Order.query.get_or_404(order_id)

    # Vérifier que c'est bien sa commande
    if order.buyer_id != current_user.id:
        flash('Commande non trouvée', 'danger')
        return redirect(url_for('client.orders'))

    return render_template('client/order_detail.html', order=order)


@client_bp.route('/favorites')
@login_required
def favorites():
    """
    Liste des produits favoris
    """

    page = request.args.get('page', 1, type=int)

    # Récupérer les favoris avec les produits
    favorites_query = Favorite.query.filter_by(
        user_id=current_user.id
    ).join(Product).filter(
        Product.is_active == True,
        Product.status == 'approved'
    )

    favorites_paginated = favorites_query.order_by(
        Favorite.created_at.desc()
    ).paginate(page=page, per_page=12, error_out=False)

    return render_template(
        'client/favorites.html',
        favorites=favorites_paginated.items,
        pagination=favorites_paginated
    )


@client_bp.route('/notifications')
@login_required
def notifications():
    """
    Toutes les notifications de l'utilisateur
    """

    page = request.args.get('page', 1, type=int)

    notifications_paginated = notifications.query.filter_by(
        user_id=current_user.id
    ).order_by(notifications.created_at.desc()).paginate(
        page=page, per_page=20, error_out=False
    )

    # Marquer toutes comme lues
    notifications.query.filter_by(
        user_id=current_user.id,
        is_read=False
    ).update({'is_read': True})
    db.session.commit()

    return render_template(
        'client/notifications.html',
        notifications=notifications_paginated.items,
        pagination=notifications_paginated
    )


@client_bp.route('/favorites/<int:favorite_id>/remove', methods=['POST'])
@login_required
def remove_favorite(favorite_id):
    """Retirer un produit des favoris"""
    from models import db
    from models.Favorite import Favorite

    favorite = Favorite.query.get_or_404(favorite_id)

    # Vérifier que c'est bien son favori
    if favorite.user_id != current_user.id:
        return jsonify({'success': False, 'error': 'Non autorisé'}), 403

    try:
        db.session.delete(favorite)
        db.session.commit()

        return jsonify({
            'success': True,
            'message': 'Produit retiré des favoris'
        })

    except Exception as e:
        db.session.rollback()
        print(f"Erreur suppression favori: {e}")
        return jsonify({
            'success': False,
            'error': 'Erreur lors de la suppression'
        }), 500


@client_bp.route('/favorites/clear-all', methods=['POST'])
@login_required
def clear_all_favorites():
    """Supprimer tous les favoris"""
    from models import db
    from models.Favorite import Favorite

    try:
        # Supprimer tous les favoris de l'utilisateur
        deleted_count = Favorite.query.filter_by(user_id=current_user.id).delete()
        db.session.commit()

        return jsonify({
            'success': True,
            'message': f'{deleted_count} favori(s) supprimé(s)',
            'count': deleted_count
        })

    except Exception as e:
        db.session.rollback()
        print(f"Erreur suppression tous favoris: {e}")
        return jsonify({
            'success': False,
            'error': 'Erreur lors de la suppression'
        }), 500


# AJOUTER CETTE ROUTE À LA FIN DE routes/client.py

@client_bp.route('/create-shop', methods=['GET', 'POST'])
@login_required
def create_shop():
    """Créer une boutique"""
    from models import db
    from models.Shop import Shop
    from utils.file_handler import save_shop_logo, save_shop_banner

    # Vérifier si l'utilisateur a déjà une boutique
    if current_user.has_shop:
        flash('Vous avez déjà une boutique', 'info')
        return redirect(url_for('vendor.dashboard'))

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
                return render_template('client/create_shop.html')

            if not description or len(description) < 20:
                flash('La description doit contenir au moins 20 caractères', 'danger')
                return render_template('client/create_shop.html')

            if not phone or not city:
                flash('Téléphone et ville sont requis', 'danger')
                return render_template('client/create_shop.html')

            # Créer la boutique
            shop = Shop(
                user_id=current_user.id,
                shop_name=shop_name,
                description=description,
                phone=phone,
                city=city,
                address=address,
                subscription_status='pending',  # En attente de paiement
                approval_status='pending',  # En attente de validation admin
                is_active=True
            )
            shop.generate_slug()
            db.session.add(shop)
            db.session.flush()  # Pour obtenir l'ID

            # Gestion du logo
            logo = request.files.get('logo')
            if logo and logo.filename:
                result = save_shop_logo(logo)
                if result:
                    shop.logo = result['url']

            # Gestion de la bannière
            banner = request.files.get('banner')
            if banner and banner.filename:
                result = save_shop_banner(banner)
                if result:
                    shop.banner = result['url']

            # Changer le rôle de l'utilisateur
            if current_user.role == 'user':
                current_user.role = 'vendor'

            db.session.commit()

            flash('Demande de boutique enregistrée ! Notre équipe vous contactera pour finaliser le paiement.',
                  'success')
            return redirect(url_for('client.dashboard'))

        except Exception as e:
            db.session.rollback()
            print(f"Erreur création boutique: {e}")
            flash('Une erreur est survenue. Veuillez réessayer.', 'danger')

    # GET : Afficher le formulaire
    return render_template('client/create_shop.html')