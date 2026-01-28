"""
Package utils - Fonctions utilitaires
"""

from utils.file_handler import *

from utils.search import SearchEngine

from utils.email_service import *


from utils.decorators import *


__all__ = [
    # File handling
    'FileHandler',
    'save_product_image',
    'save_shop_logo',
    'save_shop_banner',
    'save_profile_avatar',
    'delete_product_image',
    'get_product_image_url',

    # Search
    'SearchEngine',

    # Email
    'send_email',
    'send_verification_email',
    'send_password_reset_email',
    'send_order_notification_to_seller',
    'send_order_confirmation_to_buyer',
    'send_shop_approval_notification',
    'send_shop_rejection_notification',
    'send_low_stock_alert',

    # Decorators
    'email_verified_required',
    'admin_required',
    'vendor_required',
    'log_activity',
    'rate_limit',
    'ajax_required',
    'validate_json_fields',
    'ownership_required',
    'setup_request_handlers'
]