"""
Service d'envoi d'emails
Gère tous les types d'emails de l'application
"""

from flask import current_app, render_template, url_for
from flask_mail import Message
from threading import Thread


def send_async_email(app, msg):
    """
    Envoie l'email de manière asynchrone

    Pourquoi asynchrone ?
    - L'envoi d'email peut prendre 1-3 secondes
    - On ne veut pas bloquer la requête HTTP
    - Meilleure UX : réponse instantanée
    """
    with app.app_context():
        from app import mail
        mail.send(msg)


def send_email(subject, recipients, html_body, text_body=None):
    """
    Fonction générique d'envoi d'email

    Args:
        subject: Sujet de l'email
        recipients: Liste d'emails destinataires
        html_body: Corps HTML
        text_body: Corps texte (fallback)
    """

    msg = Message(
        subject=subject,
        recipients=recipients if isinstance(recipients, list) else [recipients],
        html=html_body,
        body=text_body or html_body
    )

    # Envoyer en arrière-plan
    app = current_app._get_current_object()
    Thread(target=send_async_email, args=(app, msg)).start()


# ============================================
# EMAILS SPÉCIFIQUES
# ============================================

def send_verification_email(user):
    """
    Email de vérification lors de l'inscription

    Args:
        user: Objet User avec email_verification_token généré
    """

    # Générer le lien de vérification
    verification_url = url_for(
        'auth.verify_email',
        token=user.email_verification_token,
        _external=True  # URL complète avec domaine
    )

    subject = "Vérifiez votre adresse email - Marketplace"

    # Corps HTML (à améliorer avec un vrai template)
    html_body = f"""
    <html>
        <body style="font-family: Arial, sans-serif; line-height: 1.6; color: #333;">
            <div style="max-width: 600px; margin: 0 auto; padding: 20px;">
                <h2 style="color: #2c3e50;">Bienvenue sur Marketplace, {user.first_name}!</h2>
                
                <p>Merci de vous être inscrit. Pour activer votre compte, veuillez vérifier votre adresse email en cliquant sur le lien ci-dessous :</p>
                
                <div style="text-align: center; margin: 30px 0;">
                    <a href="{verification_url}" 
                       style="background-color: #3498db; color: white; padding: 12px 30px; 
                              text-decoration: none; border-radius: 5px; display: inline-block;">
                        Vérifier mon email
                    </a>
                </div>
                
                <p style="color: #7f8c8d; font-size: 14px;">
                    Ce lien est valide pendant 24 heures. Si vous n'avez pas créé de compte, 
                    vous pouvez ignorer cet email.
                </p>
                
                <hr style="border: none; border-top: 1px solid #ecf0f1; margin: 30px 0;">
                
                <p style="color: #7f8c8d; font-size: 12px;">
                    Marketplace - Votre plateforme de vente en ligne
                </p>
            </div>
        </body>
    </html>
    """

    text_body = f"""
    Bienvenue sur Marketplace, {user.first_name}!
    
    Pour vérifier votre email, cliquez sur ce lien :
    {verification_url}
    
    Ce lien expire dans 24 heures.
    """

    send_email(subject, user.email, html_body, text_body)


def send_password_reset_email(user):
    """
    Email de réinitialisation de mot de passe

    Args:
        user: Objet User avec reset_password_token généré
    """

    reset_url = url_for(
        'auth.reset_password',
        token=user.reset_password_token,
        _external=True
    )

    subject = "Réinitialisation de votre mot de passe - Marketplace"

    html_body = f"""
    <html>
        <body style="font-family: Arial, sans-serif; line-height: 1.6; color: #333;">
            <div style="max-width: 600px; margin: 0 auto; padding: 20px;">
                <h2 style="color: #2c3e50;">Réinitialisation de mot de passe</h2>
                
                <p>Bonjour {user.first_name},</p>
                
                <p>Vous avez demandé la réinitialisation de votre mot de passe. 
                   Cliquez sur le bouton ci-dessous pour créer un nouveau mot de passe :</p>
                
                <div style="text-align: center; margin: 30px 0;">
                    <a href="{reset_url}" 
                       style="background-color: #e74c3c; color: white; padding: 12px 30px; 
                              text-decoration: none; border-radius: 5px; display: inline-block;">
                        Réinitialiser mon mot de passe
                    </a>
                </div>
                
                <p style="color: #7f8c8d; font-size: 14px;">
                    Ce lien est valide pendant 1 heure. Si vous n'avez pas demandé cette 
                    réinitialisation, vous pouvez ignorer cet email en toute sécurité.
                </p>
            </div>
        </body>
    </html>
    """

    send_email(subject, user.email, html_body)


def send_order_notification_to_seller(order):
    """
    Notifie le vendeur qu'il a reçu une nouvelle commande

    Args:
        order: Objet Order
    """

    seller = order.seller

    subject = f"Nouvelle commande #{order.order_number} - Marketplace"

    html_body = f"""
    <html>
        <body style="font-family: Arial, sans-serif;">
            <div style="max-width: 600px; margin: 0 auto; padding: 20px;">
                <h2 style="color: #27ae60;">🎉 Nouvelle commande reçue!</h2>
                
                <p>Bonjour {seller.first_name},</p>
                
                <p>Vous avez reçu une nouvelle commande :</p>
                
                <div style="background-color: #f8f9fa; padding: 20px; border-radius: 5px; margin: 20px 0;">
                    <p><strong>Commande #:</strong> {order.order_number}</p>
                    <p><strong>Produit:</strong> {order.product.title}</p>
                    <p><strong>Quantité:</strong> {order.quantity}</p>
                    <p><strong>Total:</strong> {order.formatted_total}</p>
                    <p><strong>Client:</strong> {order.delivery_name}</p>
                    <p><strong>Téléphone:</strong> {order.delivery_phone}</p>
                    <p><strong>Adresse:</strong> {order.delivery_address}, {order.delivery_city}</p>
                </div>
                
                <p>Connectez-vous à votre espace vendeur pour gérer cette commande.</p>
            </div>
        </body>
    </html>
    """

    send_email(subject, seller.email, html_body)


def send_order_confirmation_to_buyer(order):
    """
    Confirme la commande à l'acheteur

    Args:
        order: Objet Order
    """

    buyer = order.buyer

    subject = f"Confirmation de commande #{order.order_number} - Marketplace"

    html_body = f"""
    <html>
        <body style="font-family: Arial, sans-serif;">
            <div style="max-width: 600px; margin: 0 auto; padding: 20px;">
                <h2 style="color: #3498db;">Commande confirmée ✓</h2>
                
                <p>Bonjour {buyer.first_name},</p>
                
                <p>Votre commande a été enregistrée avec succès :</p>
                
                <div style="background-color: #f8f9fa; padding: 20px; border-radius: 5px; margin: 20px 0;">
                    <p><strong>Commande #:</strong> {order.order_number}</p>
                    <p><strong>Produit:</strong> {order.product.title}</p>
                    <p><strong>Quantité:</strong> {order.quantity}</p>
                    <p><strong>Total:</strong> {order.formatted_total}</p>
                    <p><strong>Paiement:</strong> À la livraison (COD)</p>
                </div>
                
                <p><strong>Livraison à :</strong><br>
                {order.delivery_name}<br>
                {order.delivery_address}<br>
                {order.delivery_city}<br>
                Tél: {order.delivery_phone}</p>
                
                <p>Le vendeur va traiter votre commande rapidement. Vous recevrez une notification 
                   lors du changement de statut.</p>
            </div>
        </body>
    </html>
    """

    send_email(subject, buyer.email, html_body)


def send_shop_approval_notification(shop):
    """
    Notifie le propriétaire que sa boutique a été approuvée

    Args:
        shop: Objet Shop
    """

    owner = shop.owner

    subject = "Votre boutique a été approuvée! - Marketplace"

    html_body = f"""
    <html>
        <body style="font-family: Arial, sans-serif;">
            <div style="max-width: 600px; margin: 0 auto; padding: 20px;">
                <h2 style="color: #27ae60;">🎉 Félicitations!</h2>
                
                <p>Bonjour {owner.first_name},</p>
                
                <p>Excellente nouvelle! Votre boutique <strong>{shop.shop_name}</strong> 
                   a été approuvée par notre équipe.</p>
                
                <p>Vous pouvez maintenant :</p>
                <ul>
                    <li>Ajouter vos produits</li>
                    <li>Gérer vos commandes</li>
                    <li>Consulter vos statistiques</li>
                </ul>
                
                <div style="text-align: center; margin: 30px 0;">
                    <a href="{url_for('vendor.dashboard', _external=True)}" 
                       style="background-color: #27ae60; color: white; padding: 12px 30px; 
                              text-decoration: none; border-radius: 5px; display: inline-block;">
                        Accéder à ma boutique
                    </a>
                </div>
                
                <p>N'oubliez pas de renouveler votre abonnement avant son expiration 
                   (dans {shop.days_until_expiration} jours).</p>
            </div>
        </body>
    </html>
    """

    send_email(subject, owner.email, html_body)


def send_shop_rejection_notification(shop):
    """
    Notifie le propriétaire que sa boutique a été rejetée

    Args:
        shop: Objet Shop avec rejection_reason
    """

    owner = shop.owner

    subject = "Mise à jour concernant votre boutique - Marketplace"

    html_body = f"""
    <html>
        <body style="font-family: Arial, sans-serif;">
            <div style="max-width: 600px; margin: 0 auto; padding: 20px;">
                <h2 style="color: #e74c3c;">Boutique non approuvée</h2>
                
                <p>Bonjour {owner.first_name},</p>
                
                <p>Malheureusement, votre demande de boutique <strong>{shop.shop_name}</strong> 
                   n'a pas pu être approuvée pour la raison suivante :</p>
                
                <div style="background-color: #fff3cd; padding: 15px; border-left: 4px solid #ffc107; margin: 20px 0;">
                    <p style="margin: 0;"><strong>Raison:</strong> {shop.rejection_reason}</p>
                </div>
                
                <p>Vous pouvez modifier les informations de votre boutique et soumettre 
                   une nouvelle demande.</p>
                
                <p>Si vous avez des questions, n'hésitez pas à nous contacter.</p>
            </div>
        </body>
    </html>
    """

    send_email(subject, owner.email, html_body)


def send_low_stock_alert(product):
    """
    Alerte le vendeur quand le stock est bas

    Args:
        product: Objet Product avec stock faible
    """

    seller = product.seller

    subject = f"⚠️ Stock faible : {product.title}"

    html_body = f"""
    <html>
        <body style="font-family: Arial, sans-serif;">
            <div style="max-width: 600px; margin: 0 auto; padding: 20px;">
                <h2 style="color: #f39c12;">⚠️ Alerte stock faible</h2>
                
                <p>Bonjour {seller.first_name},</p>
                
                <p>Le stock du produit suivant est faible :</p>
                
                <div style="background-color: #fff3cd; padding: 15px; border-radius: 5px; margin: 20px 0;">
                    <p><strong>Produit:</strong> {product.title}</p>
                    <p><strong>Stock restant:</strong> {product.stock_quantity} unités</p>
                    <p><strong>Seuil d'alerte:</strong> {product.low_stock_alert} unités</p>
                </div>
                
                <p>Pensez à réapprovisionner pour ne pas manquer de ventes!</p>
            </div>
        </body>
    </html>
    """

    send_email(subject, seller.email, html_body)