from datetime import date
from sqlalchemy import select
from .models import Product, Purchase, Sale, Expense, MarketplaceProduct
from .services import rub_to_kopecks, rebuild_fifo

def seed_database(db):
    if db.scalars(select(Product)).first():
        return
    a = Product(sku="SKU-A", name="Товар А")
    b = Product(sku="SKU-B", name="Товар Б")
    db.add_all([a, b]); db.flush()
    db.add_all([
        MarketplaceProduct(product_id=a.id, marketplace="Ozon", external_sku="OZ-A"),
        MarketplaceProduct(product_id=a.id, marketplace="WB", external_sku="WB-A"),
        MarketplaceProduct(product_id=b.id, marketplace="Ozon", external_sku="OZ-B"),
    ])
    db.add_all([
        Purchase(product_id=a.id, purchase_date=date(2026,12,1), quantity=1, unit_cost_kopecks=80000, document_number="IN-001"),
        Purchase(product_id=a.id, purchase_date=date(2026,12,3), quantity=3, unit_cost_kopecks=100000, document_number="IN-002"),
        Purchase(product_id=b.id, purchase_date=date(2026,12,4), quantity=5, unit_cost_kopecks=60000, document_number="IN-003"),
    ])
    db.flush()
    s1 = Sale(product_id=a.id, sale_date=date(2026,12,5), marketplace="Ozon", quantity=2, unit_price_kopecks=150000, external_id="DEMO-OZ-001")
    s2 = Sale(product_id=a.id, sale_date=date(2026,12,6), marketplace="WB", quantity=1, unit_price_kopecks=150000, external_id="DEMO-WB-001")
    s3 = Sale(product_id=b.id, sale_date=date(2026,12,7), marketplace="Ozon", quantity=2, unit_price_kopecks=120000, external_id="DEMO-OZ-002")
    db.add_all([s1,s2,s3]); db.flush()
    db.add_all([
        Expense(sale_id=s1.id, expense_type="commission", amount_kopecks=30000),
        Expense(sale_id=s1.id, expense_type="logistics", amount_kopecks=10000),
        Expense(sale_id=s1.id, expense_type="advertising", amount_kopecks=15000),
        Expense(sale_id=s2.id, expense_type="commission", amount_kopecks=15000),
        Expense(sale_id=s2.id, expense_type="logistics", amount_kopecks=5000),
        Expense(sale_id=s2.id, expense_type="advertising", amount_kopecks=10000),
        Expense(sale_id=s3.id, expense_type="commission", amount_kopecks=24000),
        Expense(sale_id=s3.id, expense_type="logistics", amount_kopecks=12000),
        Expense(sale_id=s3.id, expense_type="advertising", amount_kopecks=8000),
    ])
    rebuild_fifo(db)
    db.commit()
