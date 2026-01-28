"""
Script d'initialisation REALISTE pour DjibSale
Données Djiboutiennes + grande base de test.
"""

from app import create_app
from models import db
from models.User import User
from models.Shop import Shop
from models.Category import Category
from models.Product import Product
from models.Post import Post


def init_database():
    app = create_app()

    with app.app_context():
        print("🔄 Création des tables...")
        db.drop_all()
        db.create_all()
        print("✅ Tables recréées !")

        print("🔄 Ajout de données réalistes Djibouti...")
        create_test_data()
        print("🎉 Base de données de test générée avec succès !")


# -----------------------------------------------------------
#   DONNÉES DJIBOUTI RÉALISTES
# -----------------------------------------------------------

def create_test_data():

    # ===================== UTILISATEURS =====================

    admin = User(
        email="admin@djibsale.com",
        first_name="Admin",
        last_name="System",
        phone="77112233",
        role="admin",
        is_email_verified=True,
        is_active=True
    )
    admin.set_password("admin123")
    db.session.add(admin)

    # 6 vendeurs Djiboutiens
    vendor_list = [
        ("Ali", "Hassan", "77223344"),
        ("Fatouma", "Youssouf", "77334455"),
        ("Ismail", "Omar", "77445566"),
        ("Khadra", "Ahmed", "77556677"),
        ("Mohamed", "Dahir", "77667788"),
        ("Amina", "Robleh", "77778899"),
    ]

    vendors = []
    for fname, lname, phone in vendor_list:
        u = User(
            email=f"{fname.lower()}@example.com",
            first_name=fname,
            last_name=lname,
            phone=phone,
            role="vendor",
            is_email_verified=True,
            is_active=True
        )
        u.set_password("password123")
        db.session.add(u)
        vendors.append(u)

    db.session.commit()

    # ===================== CATÉGORIES =====================

    category_data = [
        ("Électronique", "fa-laptop", "electronique"),
        ("Téléphonie", "fa-mobile", "telephonie"),
        ("Mode & Vêtements", "fa-tshirt", "vetements"),
        ("Maison & Cuisine", "fa-home", "maison"),
        ("Supermarché", "fa-shopping-basket", "supermarche"),
        ("Beauté & Santé", "fa-heart", "sante"),
        ("Autos & Motos", "fa-car", "vehicules"),
        ("Services", "fa-briefcase", "services"),
        ("Immobilier", "fa-building", "immobilier"),
        ("Équipement Pro", "fa-tools", "equipement-pro"),
    ]

    categories = []
    for name, icon, slug in category_data:
        c = Category(name=name, icon=icon, slug=slug, is_active=True)
        db.session.add(c)
        categories.append(c)

    db.session.commit()

    # ===================== BOUTIQUES =====================

    cities = ["Djibouti", "Balbala", "Arta", "Tadjourah"]

    shop_names = [
        "TechStore Djibouti",
        "Boutique Al-Safar",
        "Maison Moderne",
        "SuperMarket Balbala",
        "Djibouti Auto Center"
    ]

    shops = []
    for i, vendor in enumerate(vendors[:5]):
        shop = Shop(
            user_id=vendor.id,
            shop_name=shop_names[i],
            description="Boutique officielle certifiée.",
            city=cities[i % len(cities)],
            phone=vendor.phone,
            subscription_status="active",
            approval_status="approved",
            is_active=True
        )
        shop.generate_slug()
        shop.activate_subscription()
        db.session.add(shop)
        shops.append(shop)

    db.session.commit()

    # ===================== PRODUITS =====================

    product_list = [
        # Électronique / Téléphonie
        ("Samsung A54", categories[1].id, 85000),
        ("iPhone 12 Pro", categories[1].id, 160000),
        ("Infinix Hot 30", categories[1].id, 45000),
        ("Ordinateur HP i5", categories[0].id, 120000),
        ("Télévision LG 43\"", categories[0].id, 90000),

        # Maison & Cuisine
        ("Gazinière Rinnai", categories[3].id, 35000),
        ("Table en bois massif", categories[3].id, 40000),
        ("Réfrigérateur Samsung", categories[3].id, 150000),

        # Supermarché
        ("Sacs de Riz 25kg", categories[4].id, 8500),
        ("Huile Sabah 5L", categories[4].id, 3200),

        # Beauté & Santé
        ("Parfum Oud Somalien", categories[5].id, 7000),
        ("Crème Nivea", categories[5].id, 800),

        # Auto & Moto
        ("Batterie Voiture 70Ah", categories[6].id, 35000),
        ("Pneu 15 pouces", categories[6].id, 25000),

        # Immobilier
        ("Maison F3 à louer", categories[8].id, 90000),
        ("Terrain 300m²", categories[8].id, 1500000),

        # Équipement Pro
        ("Générateur 5KVA", categories[9].id, 120000),
        ("Perceuse Électrique", categories[9].id, 18000),
    ]

    for i in range(40):  # 40 produits
        p_data = product_list[i % len(product_list)]
        product = Product(
            user_id=vendors[i % len(vendors)].id,
            shop_id=shops[i % len(shops)].id,
            category_id=p_data[1],
            title=p_data[0],
            description=f"Produit {p_data[0]} en excellent état.",
            product_type="product",
            price=p_data[2],
            stock_quantity=10,
            city=cities[i % len(cities)],
            status="approved",
            is_active=True
        )
        product.generate_slug()
        db.session.add(product)

    db.session.commit()

    # ===================== SERVICES =====================

    services = [
        ("Cours d'informatique à domicile", 5000),
        ("Réparation de téléphones", 3000),
        ("Service nettoyage maison", 4000),
        ("Cours de Maths / Physique", 6000),
        ("Chauffeur privé", 8000),
        ("Photographe événementiel", 20000),
        ("Coiffure Femme", 3500),
        ("Traduction français/arabe", 7000),
    ]

    for i in range(20):  # 20 services
        s_title, s_price = services[i % len(services)]
        post = Post(
            user_id=vendors[i % len(vendors)].id,
            category_id=categories[7].id,
            title=s_title,
            description=f"Service professionnel : {s_title}.",
            post_type="service",
            price=s_price,
            negotiable=True,
            city=cities[i % len(cities)],
            contact_phone=vendors[i % len(vendors)].phone,
            status="approved",
            is_active=True
        )
        post.generate_slug()
        db.session.add(post)

    db.session.commit()

    # Résumé
    print(f" 👤 Utilisateurs : {User.query.count()}")
    print(f" 🏪 Boutiques : {Shop.query.count()}")
    print(f" 🛒 Produits : {Product.query.count()}")
    print(f" 🛠️ Services : {Post.query.count()}")
    print(f" 📂 Catégories : {Category.query.count()}")


if __name__ == "__main__":
    init_database()
