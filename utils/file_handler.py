"""
Gestionnaire de fichiers sécurisé
Gère les uploads d'images avec validation, redimensionnement, et stockage
"""

import os
import secrets
from datetime import datetime
from werkzeug.utils import secure_filename
from PIL import Image
from flask import current_app


class FileHandler:
    """
    Classe utilitaire pour gérer les uploads de fichiers

    Fonctionnalités :
    - Validation du type de fichier
    - Validation de la taille
    - Renommage sécurisé
    - Redimensionnement d'images
    - Création de thumbnails
    """

    # Extensions autorisées
    ALLOWED_EXTENSIONS = {'png', 'jpg', 'jpeg', 'gif', 'webp'}

    # Tailles d'images (en pixels)
    IMAGE_SIZES = {
        'thumbnail': (150, 150),  # Miniature carrée
        'small': (300, 300),  # Petite
        'medium': (600, 600),  # Moyenne
        'large': (1200, 1200),  # Grande
        'original': None  # Taille originale
    }

    @staticmethod
    def allowed_file(filename):
        """
        Vérifie si l'extension du fichier est autorisée

        Args:
            filename: Nom du fichier

        Returns:
            bool: True si autorisé, False sinon
        """
        return '.' in filename and \
            filename.rsplit('.', 1)[1].lower() in FileHandler.ALLOWED_EXTENSIONS

    @staticmethod
    def generate_unique_filename(original_filename):
        """
        Génère un nom de fichier unique et sécurisé

        Format: timestamp_random_extension
        Exemple: 20250125_abc123def456.jpg

        Args:
            original_filename: Nom original du fichier

        Returns:
            str: Nouveau nom de fichier unique
        """
        # Extraire l'extension
        ext = original_filename.rsplit('.', 1)[1].lower()

        # Générer un nom unique
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        random_string = secrets.token_hex(8)

        return f"{timestamp}_{random_string}.{ext}"

    @staticmethod
    def validate_file_size(file, max_size_mb=5):
        """
        Valide la taille du fichier

        Args:
            file: Objet fichier Flask
            max_size_mb: Taille max en MB

        Returns:
            tuple: (is_valid, error_message)
        """
        # Aller à la fin du fichier pour obtenir la taille
        file.seek(0, os.SEEK_END)
        file_size = file.tell()
        file.seek(0)  # Revenir au début

        max_size_bytes = max_size_mb * 1024 * 1024

        if file_size > max_size_bytes:
            return False, f"Le fichier dépasse la taille maximale de {max_size_mb}MB"

        return True, None

    @staticmethod
    def save_image(file, folder, sizes=['medium'], create_thumbnail=False):
        """
        Sauvegarde une image avec redimensionnement optionnel

        Args:
            file: Objet fichier Flask
            folder: Dossier de destination (ex: 'products', 'shops', 'profiles')
            sizes: Liste des tailles à générer
            create_thumbnail: Créer un thumbnail carré

        Returns:
            dict: {
                'filename': 'nom_du_fichier.jpg',
                'paths': {'medium': 'chemin/vers/medium.jpg', ...},
                'url': 'static/uploads/products/nom.jpg'
            }
            ou None si erreur
        """

        # Validation du fichier
        if not file or file.filename == '':
            return None

        if not FileHandler.allowed_file(file.filename):
            return None

        # Valider la taille
        is_valid, error = FileHandler.validate_file_size(
            file,
            max_size_mb=current_app.config.get('MAX_FILE_SIZE', 5242880) / 1024 / 1024
        )

        if not is_valid:
            print(f"Erreur taille fichier: {error}")
            return None

        try:
            # Générer un nom unique
            filename = FileHandler.generate_unique_filename(file.filename)

            # Créer le chemin complet
            upload_folder = current_app.config['UPLOAD_FOLDER']
            folder_path = os.path.join(upload_folder, folder)

            # Créer le dossier s'il n'existe pas
            os.makedirs(folder_path, exist_ok=True)

            # Chemin complet du fichier
            file_path = os.path.join(folder_path, filename)

            # Ouvrir l'image avec Pillow
            img = Image.open(file)

            # Convertir en RGB si nécessaire (pour JPG)
            if img.mode in ('RGBA', 'LA', 'P'):
                # Créer un fond blanc
                background = Image.new('RGB', img.size, (255, 255, 255))
                if img.mode == 'P':
                    img = img.convert('RGBA')
                background.paste(img, mask=img.split()[-1] if img.mode == 'RGBA' else None)
                img = background

            # Sauvegarder les différentes tailles
            saved_paths = {}

            for size_name in sizes:
                if size_name not in FileHandler.IMAGE_SIZES:
                    continue

                size = FileHandler.IMAGE_SIZES[size_name]

                if size is None:
                    # Taille originale
                    img.save(file_path, quality=90, optimize=True)
                    saved_paths[size_name] = file_path
                else:
                    # Redimensionner en conservant le ratio
                    img_copy = img.copy()
                    img_copy.thumbnail(size, Image.Resampling.LANCZOS)

                    # Nom avec suffixe
                    name_without_ext = filename.rsplit('.', 1)[0]
                    ext = filename.rsplit('.', 1)[1]
                    sized_filename = f"{name_without_ext}_{size_name}.{ext}"
                    sized_path = os.path.join(folder_path, sized_filename)

                    img_copy.save(sized_path, quality=85, optimize=True)
                    saved_paths[size_name] = sized_path

            # Créer le thumbnail si demandé
            if create_thumbnail:
                thumb_size = FileHandler.IMAGE_SIZES['thumbnail']
                thumb_img = img.copy()

                # Crop carré au centre
                width, height = thumb_img.size
                min_dimension = min(width, height)

                left = (width - min_dimension) / 2
                top = (height - min_dimension) / 2
                right = (width + min_dimension) / 2
                bottom = (height + min_dimension) / 2

                thumb_img = thumb_img.crop((left, top, right, bottom))
                thumb_img.thumbnail(thumb_size, Image.Resampling.LANCZOS)

                thumb_filename = f"{filename.rsplit('.', 1)[0]}_thumb.{filename.rsplit('.', 1)[1]}"
                thumb_path = os.path.join(folder_path, thumb_filename)
                thumb_img.save(thumb_path, quality=85, optimize=True)
                saved_paths['thumbnail'] = thumb_path

            # URL publique (pour affichage)
            public_url = f"static/uploads/{folder}/{filename}"

            return {
                'filename': filename,
                'paths': saved_paths,
                'url': public_url,
                'folder': folder
            }

        except Exception as e:
            print(f"Erreur lors de la sauvegarde de l'image: {e}")
            return None

    @staticmethod
    def delete_image(filename, folder):
        """
        Supprime une image et toutes ses variantes

        Args:
            filename: Nom du fichier
            folder: Dossier (ex: 'products')

        Returns:
            bool: True si succès, False sinon
        """
        try:
            upload_folder = current_app.config['UPLOAD_FOLDER']
            folder_path = os.path.join(upload_folder, folder)

            # Supprimer le fichier principal
            file_path = os.path.join(folder_path, filename)
            if os.path.exists(file_path):
                os.remove(file_path)

            # Supprimer les variantes (thumb, small, medium, etc.)
            name_without_ext = filename.rsplit('.', 1)[0]
            ext = filename.rsplit('.', 1)[1]

            for size_name in FileHandler.IMAGE_SIZES.keys():
                variant_filename = f"{name_without_ext}_{size_name}.{ext}"
                variant_path = os.path.join(folder_path, variant_filename)
                if os.path.exists(variant_path):
                    os.remove(variant_path)

            return True

        except Exception as e:
            print(f"Erreur lors de la suppression: {e}")
            return False

    @staticmethod
    def get_image_url(filename, folder, size='medium'):
        """
        Retourne l'URL d'une image pour une taille donnée

        Args:
            filename: Nom du fichier
            folder: Dossier
            size: Taille désirée

        Returns:
            str: URL de l'image
        """
        if not filename:
            return f"static/images/defaults/no-image.png"

        if size == 'original' or size not in FileHandler.IMAGE_SIZES:
            return f"static/uploads/{folder}/{filename}"

        name_without_ext = filename.rsplit('.', 1)[0]
        ext = filename.rsplit('.', 1)[1]
        sized_filename = f"{name_without_ext}_{size}.{ext}"

        return f"static/uploads/{folder}/{sized_filename}"


# ============================================
# FONCTIONS HELPER POUR FACILITER L'USAGE
# ============================================

def save_product_image(file):
    """Helper pour sauvegarder une image de produit"""
    return FileHandler.save_image(
        file,
        folder='products',
        sizes=['thumbnail', 'medium', 'large'],
        create_thumbnail=True
    )


def save_shop_logo(file):
    """Helper pour sauvegarder un logo de boutique"""
    return FileHandler.save_image(
        file,
        folder='shops/logos',
        sizes=['small', 'medium'],
        create_thumbnail=True
    )


def save_shop_banner(file):
    """Helper pour sauvegarder une bannière de boutique"""
    return FileHandler.save_image(
        file,
        folder='shops/banners',
        sizes=['large'],
        create_thumbnail=False
    )


def save_profile_avatar(file):
    """Helper pour sauvegarder un avatar de profil"""
    return FileHandler.save_image(
        file,
        folder='profiles',
        sizes=['thumbnail', 'small'],
        create_thumbnail=True
    )


def delete_product_image(filename):
    """Helper pour supprimer une image de produit"""
    return FileHandler.delete_image(filename, 'products')


def get_product_image_url(filename, size='medium'):
    """Helper pour obtenir l'URL d'une image produit"""
    return FileHandler.get_image_url(filename, 'products', size)