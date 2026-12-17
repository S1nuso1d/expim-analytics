from datetime import date
import pytest
from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool
from app.database import Base
from app.models import Product, Purchase, Sale, Expense, FifoAllocation
from app.services import rebuild_fifo, analytics

@pytest.fixture
def db():
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(engine)
    Session = sessionmaker(bind=engine)
    session = Session()
    yield session
    session.close()

def setup_product(db):
    p = Product(sku="A", name="Товар А")
    db.add(p); db.flush()
    return p

def test_fifo_allocates_oldest_lot_first(db):
    p = setup_product(db)
    db.add_all([
        Purchase(product_id=p.id, purchase_date=date(2026,12,1), quantity=1, unit_cost_kopecks=80000),
        Purchase(product_id=p.id, purchase_date=date(2026,12,3), quantity=3, unit_cost_kopecks=100000),
    ])
    db.flush()
    s = Sale(product_id=p.id, sale_date=date(2026,12,5), marketplace="Ozon", quantity=3, unit_price_kopecks=150000)
    db.add(s); db.flush()
    rebuild_fifo(db)
    allocations = db.scalars(select(FifoAllocation).where(FifoAllocation.sale_id == s.id).order_by(FifoAllocation.id)).all()
    assert [(a.quantity, a.unit_cost_kopecks) for a in allocations] == [(1,80000),(2,100000)]
    assert sum(a.quantity*a.unit_cost_kopecks for a in allocations) == 280000

def test_rejects_sale_without_stock(db):
    p = setup_product(db)
    db.add(Purchase(product_id=p.id, purchase_date=date(2026,12,1), quantity=1, unit_cost_kopecks=80000))
    db.flush()
    db.add(Sale(product_id=p.id, sale_date=date(2026,12,2), marketplace="WB", quantity=2, unit_price_kopecks=100000))
    db.flush()
    with pytest.raises(ValueError):
        rebuild_fifo(db)

def test_financial_totals_match_task_data(db):
    a = setup_product(db)
    b = Product(sku="B", name="Товар Б")
    db.add(b); db.flush()
    db.add_all([
        Purchase(product_id=a.id, purchase_date=date(2026,12,1), quantity=1, unit_cost_kopecks=80000),
        Purchase(product_id=a.id, purchase_date=date(2026,12,3), quantity=3, unit_cost_kopecks=100000),
        Purchase(product_id=b.id, purchase_date=date(2026,12,4), quantity=5, unit_cost_kopecks=60000),
    ])
    db.flush()
    sales = [
        Sale(product_id=a.id, sale_date=date(2026,12,5), marketplace="Ozon", quantity=2, unit_price_kopecks=150000),
        Sale(product_id=a.id, sale_date=date(2026,12,6), marketplace="WB", quantity=1, unit_price_kopecks=150000),
        Sale(product_id=b.id, sale_date=date(2026,12,7), marketplace="Ozon", quantity=2, unit_price_kopecks=120000),
    ]
    db.add_all(sales); db.flush()
    amounts = [(sales[0],30000),(sales[0],10000),(sales[0],15000),
               (sales[1],15000),(sales[1],5000),(sales[1],10000),
               (sales[2],24000),(sales[2],12000),(sales[2],8000)]
    db.add_all([Expense(sale_id=s.id, expense_type="test", amount_kopecks=v) for s,v in amounts])
    rebuild_fifo(db)
    result = analytics(db)
    assert result["totals"]["revenue"] == 690000
    assert result["totals"]["cogs"] == 400000
    assert result["totals"]["expenses"] == 129000
    assert result["totals"]["profit"] == 161000
