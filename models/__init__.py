from flask_sqlalchemy import SQLAlchemy

# Instance SQLAlchemy globale
db = SQLAlchemy()

# Importer tous les modèles dans le bon ordre
# L'ordre est CRITIQUE pour éviter les erreurs de dépendances circulaires

# 1. Modèles de base (sans dépendances)
from models.User import User
from models.Category import Category
from models.Activity_log import ActivityLog
from models.Notification import Notification
from models.Review import Review
from models.Favorite import Favorite

# 2. Modèles avec dépendances simples
from models.Shop import Shop
from models.Post import Post, PostImage

# 3. Modèles avec dépendances multiples
from models.Product import Product, ProductImage

# 4. Modèles finaux (dépendent de tout)
from models.Order import Order, OrderStatusHistory

# Liste pour faciliter les imports
__all__ = [
    'db',
    'User',
    'Category',
    'Review',
    'Favorite',
    'Notification',
    'ActivityLog',
    'Shop',
    'Post',
    'PostImage',
    'Product',
    'ProductImage',
    'Order',
    'OrderStatusHistory'
]