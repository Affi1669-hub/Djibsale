"""
Moteur de recherche avancé
Recherche multi-critères sur produits, posts, et boutiques
"""

from sqlalchemy import or_, and_, func
from models.Product import Product
from models.Post import Post
from models.Shop import Shop
from models.Category import Category


class SearchEngine:
    """
    Moteur de recherche avec filtres avancés

    Fonctionnalités :
    - Recherche full-text (titre + description)
    - Filtres multiples (catégorie, prix, ville, type)
    - Tri personnalisable
    - Pagination
    """

    @staticmethod
    def search_products(
            query='',
            category_id=None,
            min_price=None,
            max_price=None,
            city=None,
            product_type=None,
            sort_by='recent',
            page=1,
            per_page=12,
            shop_id=None
    ):
        """
        Recherche avancée de produits

        Args:
            query: Texte de recherche
            category_id: ID de catégorie
            min_price: Prix minimum
            max_price: Prix maximum
            city: Ville
            product_type: 'product' ou 'service'
            sort_by: 'recent', 'price_asc', 'price_desc', 'popular'
            page: Numéro de page
            per_page: Éléments par page
            shop_id: Filtrer par boutique

        Returns:
            dict: {
                'items': Liste des produits,
                'total': Nombre total,
                'page': Page actuelle,
                'pages': Nombre de pages,
                'has_next': bool,
                'has_prev': bool
            }
        """

        # Base query - Seulement produits actifs et approuvés
        base_query = Product.query.filter_by(
            is_active=True,
            status='approved'
        )

        # ============ FILTRES ============

        # Recherche textuelle
        if query:
            # Utiliser LIKE pour recherche partielle
            search_filter = or_(
                Product.title.ilike(f'%{query}%'),
                Product.description.ilike(f'%{query}%'),
                Product.meta_keywords.ilike(f'%{query}%')
            )
            base_query = base_query.filter(search_filter)

        # Filtre catégorie
        if category_id:
            # Inclure les sous-catégories
            category = Category.query.get(category_id)
            if category:
                if category.is_parent:
                    # Si catégorie parent, chercher dans elle + sous-catégories
                    subcategory_ids = [sub.id for sub in category.subcategories]
                    category_ids = [category_id] + subcategory_ids
                    base_query = base_query.filter(Product.category_id.in_(category_ids))
                else:
                    base_query = base_query.filter_by(category_id=category_id)

        # Filtre prix
        if min_price is not None:
            base_query = base_query.filter(Product.price >= min_price)

        if max_price is not None:
            base_query = base_query.filter(Product.price <= max_price)

        # Filtre ville
        if city:
            base_query = base_query.filter(Product.city.ilike(f'%{city}%'))

        # Filtre type (produit vs service)
        if product_type:
            base_query = base_query.filter_by(product_type=product_type)

        # Filtre boutique
        if shop_id:
            base_query = base_query.filter_by(shop_id=shop_id)

        # ============ TRI ============

        if sort_by == 'recent':
            base_query = base_query.order_by(Product.created_at.desc())
        elif sort_by == 'price_asc':
            base_query = base_query.order_by(Product.price.asc())
        elif sort_by == 'price_desc':
            base_query = base_query.order_by(Product.price.desc())
        elif sort_by == 'popular':
            base_query = base_query.order_by(Product.views_count.desc())
        elif sort_by == 'best_selling':
            base_query = base_query.order_by(Product.sales_count.desc())

        # ============ PAGINATION ============

        paginated = base_query.paginate(
            page=page,
            per_page=per_page,
            error_out=False
        )

        return {
            'items': paginated.items,
            'total': paginated.total,
            'page': paginated.page,
            'pages': paginated.pages,
            'has_next': paginated.has_next,
            'has_prev': paginated.has_prev,
            'per_page': per_page
        }

    @staticmethod
    def search_posts(
            query='',
            category_id=None,
            min_price=None,
            max_price=None,
            city=None,
            post_type=None,
            sort_by='recent',
            page=1,
            per_page=12
    ):
        """
        Recherche avancée de posts simples
        Même logique que search_products
        """

        base_query = Post.query.filter_by(
            is_active=True,
            status='approved'
        )

        # Recherche textuelle
        if query:
            search_filter = or_(
                Post.title.ilike(f'%{query}%'),
                Post.description.ilike(f'%{query}%')
            )
            base_query = base_query.filter(search_filter)

        # Filtres
        if category_id:
            base_query = base_query.filter_by(category_id=category_id)

        if min_price is not None:
            base_query = base_query.filter(Post.price >= min_price)

        if max_price is not None:
            base_query = base_query.filter(Post.price <= max_price)

        if city:
            base_query = base_query.filter(Post.city.ilike(f'%{city}%'))

        if post_type:
            base_query = base_query.filter_by(post_type=post_type)

        # Tri
        if sort_by == 'recent':
            base_query = base_query.order_by(Post.created_at.desc())
        elif sort_by == 'price_asc':
            base_query = base_query.order_by(Post.price.asc())
        elif sort_by == 'price_desc':
            base_query = base_query.order_by(Post.price.desc())
        elif sort_by == 'popular':
            base_query = base_query.order_by(Post.views_count.desc())

        # Pagination
        paginated = base_query.paginate(
            page=page,
            per_page=per_page,
            error_out=False
        )

        return {
            'items': paginated.items,
            'total': paginated.total,
            'page': paginated.page,
            'pages': paginated.pages,
            'has_next': paginated.has_next,
            'has_prev': paginated.has_prev,
            'per_page': per_page
        }

    @staticmethod
    def search_shops(
            query='',
            city=None,
            sort_by='recent',
            page=1,
            per_page=12
    ):
        """
        Recherche de boutiques

        Args:
            query: Nom de boutique
            city: Ville
            sort_by: Critère de tri
            page: Page
            per_page: Éléments par page
        """

        base_query = Shop.query.filter_by(
            is_active=True,
            approval_status='approved',
            subscription_status='active'
        )

        # Recherche textuelle
        if query:
            search_filter = or_(
                Shop.shop_name.ilike(f'%{query}%'),
                Shop.description.ilike(f'%{query}%')
            )
            base_query = base_query.filter(search_filter)

        # Filtre ville
        if city:
            base_query = base_query.filter(Shop.city.ilike(f'%{city}%'))

        # Tri
        if sort_by == 'recent':
            base_query = base_query.order_by(Shop.created_at.desc())
        elif sort_by == 'name':
            base_query = base_query.order_by(Shop.shop_name.asc())

        # Pagination
        paginated = base_query.paginate(
            page=page,
            per_page=per_page,
            error_out=False
        )

        return {
            'items': paginated.items,
            'total': paginated.total,
            'page': paginated.page,
            'pages': paginated.pages,
            'has_next': paginated.has_next,
            'has_prev': paginated.has_prev,
            'per_page': per_page
        }

    @staticmethod
    def get_search_suggestions(query, limit=5):
        """
        Suggestions de recherche (autocomplétion)

        Args:
            query: Début de la recherche
            limit: Nombre de suggestions

        Returns:
            list: Liste de suggestions
        """

        if not query or len(query) < 2:
            return []

        # Chercher dans les titres de produits
        products = Product.query.filter(
            Product.title.ilike(f'{query}%'),
            Product.is_active == True,
            Product.status == 'approved'
        ).limit(limit).all()

        suggestions = [p.title for p in products]

        # Ajouter des catégories si pas assez de résultats
        if len(suggestions) < limit:
            categories = Category.query.filter(
                Category.name.ilike(f'{query}%'),
                Category.is_active == True
            ).limit(limit - len(suggestions)).all()

            suggestions.extend([c.name for c in categories])

        return suggestions

    @staticmethod
    def get_filter_options(search_type='products'):
        """
        Retourne les options disponibles pour les filtres

        Returns:
            dict: {
                'categories': [...],
                'cities': [...],
                'price_ranges': [...]
            }
        """

        # Catégories
        categories = Category.query.filter_by(
            is_active=True
        ).order_by(Category.display_order).all()

        # Villes uniques (depuis les produits)
        if search_type == 'products':
            cities_query = Product.query.with_entities(
                Product.city
            ).filter(
                Product.city.isnot(None),
                Product.is_active == True
            ).distinct()
        else:
            cities_query = Post.query.with_entities(
                Post.city
            ).filter(
                Post.city.isnot(None),
                Post.is_active == True
            ).distinct()

        cities = [c[0] for c in cities_query.all() if c[0]]

        # Ranges de prix prédéfinis
        price_ranges = [
            {'label': 'Moins de 10 000 DJF', 'min': 0, 'max': 10000},
            {'label': '10 000 - 50 000 DJF', 'min': 10000, 'max': 50000},
            {'label': '50 000 - 100 000 DJF', 'min': 50000, 'max': 100000},
            {'label': '100 000 - 500 000 DJF', 'min': 100000, 'max': 500000},
            {'label': 'Plus de 500 000 DJF', 'min': 500000, 'max': None},
        ]

        return {
            'categories': categories,
            'cities': sorted(cities),
            'price_ranges': price_ranges
        }