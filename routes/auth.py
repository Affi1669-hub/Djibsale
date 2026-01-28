"""
Blueprint d'authentification
Gère : register, login, logout, email verification, password reset
"""

from flask import Blueprint, render_template, redirect, url_for, flash, request
from flask_login import login_user, logout_user, current_user, login_required
from werkzeug.security import generate_password_hash
import secrets
from models import db
from models.User import User
from models.Activity_log import ActivityLog

# Créer le blueprint
auth_bp = Blueprint('auth', __name__)


@auth_bp.route('/register', methods=['GET', 'POST'])
def register():
    """
    Inscription d'un nouvel utilisateur

    GET: Affiche le formulaire
    POST: Traite l'inscription
    """

    # Si déjà connecté, rediriger vers dashboard
    if current_user.is_authenticated:
        return redirect(url_for('client.dashboard'))

    if request.method == 'POST':
        # Récupérer les données du formulaire
        email = request.form.get('email', '').strip().lower()
        password = request.form.get('password', '')
        password_confirm = request.form.get('password_confirm', '')
        first_name = request.form.get('first_name', '').strip()
        last_name = request.form.get('last_name', '').strip()
        phone = request.form.get('phone', '').strip()

        # ============ VALIDATIONS ============

        errors = []

        # Email requis et valide
        if not email:
            errors.append("L'email est requis")
        elif '@' not in email or '.' not in email.split('@')[-1]:
            errors.append("Email invalide")
        elif User.query.filter_by(email=email).first():
            errors.append("Cet email est déjà utilisé")

        # Mot de passe requis et fort
        if not password:
            errors.append("Le mot de passe est requis")
        elif len(password) < 8:
            errors.append("Le mot de passe doit contenir au moins 8 caractères")
        elif password != password_confirm:
            errors.append("Les mots de passe ne correspondent pas")

        # Nom et prénom requis
        if not first_name:
            errors.append("Le prénom est requis")
        if not last_name:
            errors.append("Le nom est requis")

        # Si erreurs, réafficher le formulaire
        if errors:
            for error in errors:
                flash(error, 'danger')
            return render_template('auth/register.html')

        # ============ CRÉATION DE L'UTILISATEUR ============

        try:
            # Créer le nouvel utilisateur
            user = User(
                email=email,
                first_name=first_name,
                last_name=last_name,
                phone=phone,
                is_email_verified=False  # Nécessite vérification
            )

            # Hash du mot de passe (JAMAIS en clair!)
            user.set_password(password)

            # Générer le token de vérification email
            verification_token = user.generate_email_verification_token()

            # Sauvegarder en BDD
            db.session.add(user)
            db.session.commit()

            # Log de l'activité
            ActivityLog.log_activity(
                user_id=user.id,
                action='register',
                ip_address=request.remote_addr,
                user_agent=request.headers.get('User-Agent')
            )
            db.session.commit()

            # TODO: Envoyer l'email de vérification
            # send_verification_email(user.email, verification_token)

            flash(
                'Inscription réussie! Un email de vérification vous a été envoyé.',
                'success'
            )

            # Connecter automatiquement l'utilisateur
            login_user(user)

            return redirect(url_for('client.dashboard'))

        except Exception as e:
            db.session.rollback()
            print(f"Erreur inscription: {e}")
            flash('Une erreur est survenue. Veuillez réessayer.', 'danger')
            return render_template('auth/register.html')

    # GET: Afficher le formulaire
    return render_template('auth/register.html')


@auth_bp.route('/login', methods=['GET', 'POST'])
def login():
    """
    Connexion d'un utilisateur existant

    GET: Affiche le formulaire
    POST: Authentifie l'utilisateur
    """

    # Si déjà connecté, rediriger
    if current_user.is_authenticated:
        return redirect(url_for('client.dashboard'))

    if request.method == 'POST':
        email = request.form.get('email', '').strip().lower()
        password = request.form.get('password', '')
        remember = request.form.get('remember', False) == 'on'

        # Validation basique
        if not email or not password:
            flash('Email et mot de passe requis', 'warning')
            return render_template('auth/login.html')

        # Chercher l'utilisateur
        user = User.query.filter_by(email=email).first()

        # Vérifier l'existence et le mot de passe
        if user is None or not user.check_password(password):
            # Message volontairement vague (sécurité)
            flash('Email ou mot de passe incorrect', 'danger')

            # Log tentative échouée
            if user:
                ActivityLog.log_activity(
                    user_id=user.id,
                    action='failed_login',
                    ip_address=request.remote_addr,
                    user_agent=request.headers.get('User-Agent')
                )
                db.session.commit()

            return render_template('auth/login.html')

        # Vérifier si le compte est actif
        if not user.is_active:
            flash('Votre compte a été désactivé. Contactez le support.', 'danger')
            return render_template('auth/login.html')

        # ============ CONNEXION RÉUSSIE ============

        # Connecter l'utilisateur avec Flask-Login
        login_user(user, remember=remember)

        # Log de connexion
        ActivityLog.log_activity(
            user_id=user.id,
            action='login',
            ip_address=request.remote_addr,
            user_agent=request.headers.get('User-Agent')
        )
        db.session.commit()

        flash(f'Bienvenue {user.first_name}!', 'success')

        # Redirection selon le rôle
        next_page = request.args.get('next')  # URL demandée avant login

        if next_page:
            return redirect(next_page)
        elif user.is_admin:
            return redirect(url_for('admin.dashboard'))
        elif user.has_shop:
            return redirect(url_for('vendor.dashboard'))
        else:
            return redirect(url_for('client.dashboard'))

    # GET: Afficher le formulaire
    return render_template('auth/login.html')


@auth_bp.route('/logout')
def logout():
    """
    Déconnexion de l'utilisateur
    """

    if current_user.is_authenticated:
        # Log de déconnexion
        ActivityLog.log_activity(
            user_id=current_user.id,
            action='logout',
            ip_address=request.remote_addr,
            user_agent=request.headers.get('User-Agent')
        )
        db.session.commit()

    # Déconnecter avec Flask-Login
    logout_user()

    flash('Vous avez été déconnecté avec succès', 'info')
    return redirect(url_for('index'))


@auth_bp.route('/verify-email/<token>')
def verify_email(token):
    """
    Vérification de l'email via le token envoyé par email

    URL exemple: /auth/verify-email/abc123def456...
    """

    # Chercher l'utilisateur avec ce token
    user = User.query.filter_by(email_verification_token=token).first()

    if user is None:
        flash('Token de vérification invalide ou expiré', 'danger')
        return redirect(url_for('auth.login'))

    # Vérifier le token (vérifie aussi l'expiration)
    if user.verify_email(token):
        db.session.commit()
        flash('Email vérifié avec succès! Vous pouvez maintenant vous connecter.', 'success')

        # Log
        ActivityLog.log_activity(
            user_id=user.id,
            action='email_verified',
            ip_address=request.remote_addr
        )
        db.session.commit()
    else:
        flash('Le lien de vérification a expiré. Demandez un nouveau lien.', 'warning')

    return redirect(url_for('auth.login'))


@auth_bp.route('/forgot-password', methods=['GET', 'POST'])
def forgot_password():
    """
    Demande de réinitialisation du mot de passe

    GET: Affiche le formulaire
    POST: Envoie l'email de reset
    """

    if current_user.is_authenticated:
        return redirect(url_for('client.dashboard'))

    if request.method == 'POST':
        email = request.form.get('email', '').strip().lower()

        if not email:
            flash('Email requis', 'warning')
            return render_template('auth/forgot_password.html')

        # Chercher l'utilisateur
        user = User.query.filter_by(email=email).first()

        # Message générique (sécurité: ne pas révéler si l'email existe)
        flash(
            'Si cet email existe, un lien de réinitialisation vous a été envoyé.',
            'info'
        )

        if user:
            # Générer le token
            reset_token = user.generate_reset_token()
            db.session.commit()

            # TODO: Envoyer l'email avec le lien
            #send_reset_password_email(user.email, reset_token)

            # Log
            ActivityLog.log_activity(
                user_id=user.id,
                action='password_reset_requested',
                ip_address=request.remote_addr
            )
            db.session.commit()

        return redirect(url_for('auth.login'))

    return render_template('auth/forgot_password.html')


@auth_bp.route('/reset-password/<token>', methods=['GET', 'POST'])
def reset_password(token):
    """
    Réinitialisation du mot de passe avec token

    GET: Affiche le formulaire
    POST: Change le mot de passe
    """

    if current_user.is_authenticated:
        return redirect(url_for('client.dashboard'))

    # Chercher l'utilisateur avec ce token
    user = User.query.filter_by(reset_password_token=token).first()

    if user is None:
        flash('Token invalide ou expiré', 'danger')
        return redirect(url_for('auth.forgot_password'))

    if request.method == 'POST':
        password = request.form.get('password', '')
        password_confirm = request.form.get('password_confirm', '')

        # Validation
        if not password or len(password) < 8:
            flash('Le mot de passe doit contenir au moins 8 caractères', 'danger')
            return render_template('auth/reset_password.html', token=token)

        if password != password_confirm:
            flash('Les mots de passe ne correspondent pas', 'danger')
            return render_template('auth/reset_password.html', token=token)

        # Réinitialiser le mot de passe
        if user.reset_password(token, password):
            db.session.commit()

            # Log
            ActivityLog.log_activity(
                user_id=user.id,
                action='password_reset_completed',
                ip_address=request.remote_addr
            )
            db.session.commit()

            flash('Mot de passe réinitialisé avec succès!', 'success')
            return redirect(url_for('auth.login'))
        else:
            flash('Le lien a expiré. Demandez un nouveau lien.', 'danger')
            return redirect(url_for('auth.forgot_password'))

    return render_template('auth/reset_password.html', token=token)



@auth_bp.route('/resend-verification', methods=['POST'])
@login_required
def resend_verification():
    """Renvoyer l'email de vérification"""
    from models import db

    # Vérifier si déjà vérifié
    if current_user.is_email_verified:
        flash('Votre email est déjà vérifié', 'info')
        return redirect(url_for('client.dashboard'))

    try:
        # Générer un nouveau token
        verification_token = current_user.generate_email_verification_token()
        db.session.commit()

        # Envoyer l'email
        from utils.email_service import send_verification_email
        send_verification_email(current_user)

        flash('Email de vérification renvoyé avec succès. Vérifiez votre boîte mail.', 'success')

    except Exception as e:
        print(f"Erreur envoi email: {e}")
        flash('Erreur lors de l\'envoi de l\'email', 'danger')

    return redirect(url_for('client.profile'))