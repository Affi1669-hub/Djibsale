"""Blueprint Posts - Publications simples"""

from flask import Blueprint, render_template, request, redirect, url_for, flash
from flask_login import login_required, current_user
from models import db
from models.Post import Post, PostImage
from models.Category import Category
from utils.file_handler import save_product_image

posts_bp = Blueprint('posts', __name__)


@posts_bp.route('/')
def posts_list():
    """Liste publique des posts"""

    page = request.args.get('page', 1, type=int)

    posts = Post.query.filter_by(
        is_active=True,
        status='approved'
    ).order_by(Post.created_at.desc()).paginate(
        page=page, per_page=12, error_out=False
    )

    return render_template(
        'shop/posts_list.html',
        posts=posts.items,
        pagination=posts
    )


@posts_bp.route('/<slug>')
def post_detail(slug):
    """Détail d'un post"""
    from flask import abort

    post = Post.query.filter_by(slug=slug).first_or_404()

    if not post.is_active or post.status != 'approved':
        abort(404)

    post.increment_views()

    return render_template('shop/post_detail.html', post=post)


@posts_bp.route('/create', methods=['GET', 'POST'])
@login_required
def create_post():
    """Créer un nouveau post"""

    if request.method == 'POST':
        try:
            # Récupérer les données
            title = request.form.get('title', '').strip()
            description = request.form.get('description', '').strip()
            post_type = request.form.get('post_type', 'product')
            price = request.form.get('price', type=float)
            negotiable = request.form.get('negotiable') == '1'
            category_id = request.form.get('category_id', type=int)
            city = request.form.get('city', '').strip()
            address = request.form.get('address', '').strip()
            contact_phone = request.form.get('contact_phone', '').strip()
            contact_email = request.form.get('contact_email', '').strip()

            # Validation
            if not title or len(title) < 10:
                flash('Le titre doit contenir au moins 10 caractères', 'danger')
                return redirect(url_for('posts.create_post'))

            if not description or len(description) < 20:
                flash('La description doit contenir au moins 20 caractères', 'danger')
                return redirect(url_for('posts.create_post'))

            if not price or price <= 0:
                flash('Le prix doit être supérieur à 0', 'danger')
                return redirect(url_for('posts.create_post'))

            if not category_id:
                flash('Veuillez sélectionner une catégorie', 'danger')
                return redirect(url_for('posts.create_post'))

            if not contact_phone:
                flash('Le numéro de téléphone est requis', 'danger')
                return redirect(url_for('posts.create_post'))

            # Créer le post
            post = Post(
                user_id=current_user.id,
                title=title,
                description=description,
                post_type=post_type,
                price=price,
                negotiable=negotiable,
                category_id=category_id,
                city=city,
                address=address,
                contact_phone=contact_phone,
                contact_email=contact_email,
                status='pending',  # En attente de validation
                is_active=True
            )
            post.generate_slug()
            db.session.add(post)
            db.session.flush()  # Pour obtenir l'ID

            # Gestion de l'image principale
            main_image = request.files.get('main_image')
            if main_image and main_image.filename:
                result = save_product_image(main_image)
                if result:
                    post.main_image = result['url']
                else:
                    flash('Erreur lors du téléchargement de l\'image', 'warning')

            # Gestion des images supplémentaires
            additional_images = request.files.getlist('additional_images')
            for img_file in additional_images[:4]:  # Max 4 images
                if img_file and img_file.filename:
                    result = save_product_image(img_file)
                    if result:
                        img = PostImage(
                            post_id=post.id,
                            image_url=result['url']
                        )
                        db.session.add(img)

            db.session.commit()

            flash('Annonce créée avec succès ! Elle sera visible après validation.', 'success')
            return redirect(url_for('posts.posts_list'))

        except Exception as e:
            db.session.rollback()
            print(f"Erreur création post: {e}")
            flash('Une erreur est survenue. Veuillez réessayer.', 'danger')

    # GET : Afficher le formulaire
    categories = Category.query.filter_by(is_active=True).all()
    return render_template('posts/create.html', categories=categories)