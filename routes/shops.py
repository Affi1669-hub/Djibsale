"""Blueprint Shops - Pages publiques des boutiques"""

from flask import Blueprint, render_template, abort, request
from models.Shop import Shop
from models.Product import Product
from utils.search import SearchEngine

shops_bp = Blueprint('shops', __name__)


@shops_bp.route('/')
def all():
    """Liste de toutes les boutiques"""

    page = request.args.get('page', 1, type=int)
    search_query = request.args.get('q', '')
    city = request.args.get('city', '')
    sort_by = request.args.get('sort', 'recent')

    # Utiliser le moteur de recherche
    result = SearchEngine.search_shops(
        query=search_query,
        city=city,
        sort_by=sort_by,
        page=page,
        per_page=12
    )

    # Créer objet pagination - FIX: utiliser current_page au lieu de page
    class Pagination:
        def __init__(self, items, total, current_page, per_page):
            self.items = items
            self.total = total
            self.page = current_page  # Stocké comme .page
            self.per_page = per_page
            self.pages = (total + per_page - 1) // per_page if per_page > 0 else 0
            self.has_prev = current_page > 1
            self.has_next = current_page < self.pages
            self.prev_num = current_page - 1 if self.has_prev else None
            self.next_num = current_page + 1 if self.has_next else None

    pagination = Pagination(
        items=result['items'],
        total=result['total'],
        current_page=result['page'],  # FIX: renamed parameter
        per_page=result['per_page']
    )

    return render_template(
        'shop/shops_all.html',
        shops=result['items'],
        pagination=pagination
    )


@shops_bp.route('/<slug>')
def shop_profile(slug):
    """Page publique d'une boutique"""

    shop = Shop.query.filter_by(slug=slug).first_or_404()

    # Vérifier que la boutique est accessible
    if not shop.is_fully_operational:
        abort(404)

    # Produits de la boutique
    products = Product.query.filter_by(
        shop_id=shop.id,
        is_active=True,
        status='approved'
    ).order_by(Product.created_at.desc()).limit(12).all()

    return render_template(
        'shop/shop_profile.html',
        shop=shop,
        products=products
    )