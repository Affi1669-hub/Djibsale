from flask import Blueprint, render_template, request
from models.Product import Product
from models.Category import Category

products_bp = Blueprint('products', __name__)


@products_bp.route('/')
def catalog():
    """Catalogue de tous les produits avec filtres avancés"""

    from utils.search import SearchEngine

    # Récupérer les paramètres
    page = request.args.get('page', 1, type=int)
    category_id = request.args.get('category', type=int)
    search = request.args.get('q', '')
    min_price = request.args.get('min_price', type=float)
    max_price = request.args.get('max_price', type=float)
    city = request.args.get('city', '')
    product_type = request.args.get('product_type', '')
    sort_by = request.args.get('sort_by', 'recent')

    # Utiliser le moteur de recherche
    result = SearchEngine.search_products(
        query=search,
        category_id=category_id,
        min_price=min_price,
        max_price=max_price,
        city=city,
        product_type=product_type,
        sort_by=sort_by,
        page=page,
        per_page=12
    )

    # Catégories pour le filtre
    categories = Category.query.filter_by(
        is_active=True,
        parent_id=None
    ).order_by(Category.display_order).all()

    # Créer un objet pagination compatible
    class Pagination:
        def __init__(self, items, total, page, per_page):
            self.items = items
            self.total = total
            self.page = page
            self.per_page = per_page
            self.pages = (total + per_page - 1) // per_page
            self.has_prev = page > 1
            self.has_next = page < self.pages
            self.prev_num = page - 1 if self.has_prev else None
            self.next_num = page + 1 if self.has_next else None

    pagination = Pagination(
        result['items'],
        result['total'],
        result['page'],
        result['per_page']
    )

    return render_template(
        'shop/catalog.html',
        products=result['items'],
        pagination=pagination,
        categories=categories
    )


@products_bp.route('/<slug>')
def product_detail(slug):
    """Détail d'un produit"""

    product = Product.query.filter_by(slug=slug).first_or_404()

    # Vérifier que le produit est accessible
    if not product.is_active or product.status != 'approved':
        from flask import abort
        abort(404)

    # Incrémenter les vues
    product.increment_views()

    # Produits similaires (même catégorie)
    similar_products = Product.query.filter(
        Product.category_id == product.category_id,
        Product.id != product.id,
        Product.is_active == True,
        Product.status == 'approved'
    ).limit(4).all()

    return render_template(
        'shop/product_detail.html',
        product=product,
        similar_products=similar_products
    )


# AJOUTER CETTE ROUTE À LA FIN DE routes/products.py

from flask_login import login_required, current_user
from flask import jsonify


@products_bp.route('/<int:product_id>/toggle-favorite', methods=['POST'])
@login_required
def toggle_favorite(product_id):
    """Ajouter ou retirer un produit des favoris"""
    from models import db
    from models.Product import Product
    from models.Favorite import Favorite

    product = Product.query.get_or_404(product_id)

    # Vérifier si déjà en favori
    existing_favorite = Favorite.query.filter_by(
        user_id=current_user.id,
        product_id=product_id
    ).first()

    try:
        if existing_favorite:
            # Retirer des favoris
            db.session.delete(existing_favorite)
            db.session.commit()

            return jsonify({
                'success': True,
                'action': 'removed',
                'message': 'Produit retiré des favoris',
                'is_favorite': False
            })
        else:
            # Ajouter aux favoris
            favorite = Favorite(
                user_id=current_user.id,
                product_id=product_id
            )
            db.session.add(favorite)
            db.session.commit()

            return jsonify({
                'success': True,
                'action': 'added',
                'message': 'Produit ajouté aux favoris',
                'is_favorite': True
            })

    except Exception as e:
        db.session.rollback()
        print(f"Erreur toggle favorite: {e}")
        return jsonify({
            'success': False,
            'error': 'Erreur lors de l\'opération'
        }), 500