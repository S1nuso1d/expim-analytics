from contextlib import asynccontextmanager
from datetime import date
from pathlib import Path
from fastapi import FastAPI, Depends, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy.orm import Session
from sqlalchemy import select
from .database import Base, engine, get_db
from .models import Product, Purchase, Sale, Expense, FifoAllocation
from .schemas import PurchaseCreate, SaleCreate
from .services import analytics, rebuild_fifo, rub_to_kopecks
from .seed import seed_database

@asynccontextmanager
async def lifespan(app: FastAPI):
    Base.metadata.create_all(bind=engine)
    from .database import SessionLocal
    db = SessionLocal()
    try:
        seed_database(db)
    finally:
        db.close()
    yield

app = FastAPI(title="EXPIM Analytics API", version="0.1.0", lifespan=lifespan)
STATIC = Path(__file__).parent / "static"
app.mount("/static", StaticFiles(directory=STATIC), name="static")

@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")

@app.get("/api/health")
def health():
    return {"status": "ok"}

@app.get("/api/products")
def get_products(db: Session = Depends(get_db)):
    return [{"id": p.id, "sku": p.sku, "name": p.name} for p in db.scalars(select(Product).order_by(Product.id)).all()]

@app.get("/api/purchases")
def get_purchases(db: Session = Depends(get_db)):
    rows = db.scalars(select(Purchase).order_by(Purchase.purchase_date, Purchase.id)).all()
    return [{"id": x.id, "date": x.purchase_date.isoformat(), "product": x.product.name,
             "quantity": x.quantity, "unit_cost": x.unit_cost_kopecks} for x in rows]

@app.get("/api/analytics")
def get_analytics(date_from: date | None = None, date_to: date | None = None, db: Session = Depends(get_db)):
    if date_from and date_to and date_from > date_to:
        raise HTTPException(400, "Начальная дата позже конечной")
    return analytics(db, date_from, date_to)

@app.post("/api/purchases", status_code=201)
def add_purchase(payload: PurchaseCreate, db: Session = Depends(get_db)):
    product = db.get(Product, payload.product_id)
    if not product:
        raise HTTPException(404, "Товар не найден")
    item = Purchase(product_id=payload.product_id, purchase_date=payload.purchase_date,
                    quantity=payload.quantity, unit_cost_kopecks=rub_to_kopecks(payload.unit_cost_rub),
                    document_number=payload.document_number)
    db.add(item)
    try:
        db.flush()
        rebuild_fifo(db)
        db.commit()
    except ValueError as exc:
        db.rollback()
        raise HTTPException(409, str(exc))
    return {"id": item.id, "status": "created"}

@app.post("/api/sales", status_code=201)
def add_sale(payload: SaleCreate, db: Session = Depends(get_db)):
    product = db.get(Product, payload.product_id)
    if not product:
        raise HTTPException(404, "Товар не найден")
    if payload.external_id:
        duplicate = db.scalar(select(Sale).where(Sale.marketplace == payload.marketplace, Sale.external_id == payload.external_id))
        if duplicate:
            raise HTTPException(409, "Операция с таким внешним ID уже существует")
    item = Sale(product_id=payload.product_id, sale_date=payload.sale_date,
                marketplace=payload.marketplace, quantity=payload.quantity,
                unit_price_kopecks=rub_to_kopecks(payload.unit_price_rub), external_id=payload.external_id)
    db.add(item)
    try:
        db.flush()
        expenses = [
            ("commission", payload.commission_rub),
            ("logistics", payload.logistics_rub),
            ("advertising", payload.advertising_rub),
        ]
        for kind, amount in expenses:
            if amount:
                db.add(Expense(sale_id=item.id, expense_type=kind, amount_kopecks=rub_to_kopecks(amount)))
        rebuild_fifo(db)
        db.commit()
    except ValueError as exc:
        db.rollback()
        raise HTTPException(409, str(exc))
    return {"id": item.id, "status": "created"}

@app.get("/api/sales/{sale_id}/details")
def sale_details(sale_id: int, db: Session = Depends(get_db)):
    sale = db.get(Sale, sale_id)
    if not sale:
        raise HTTPException(404, "Продажа не найдена")
    allocations = db.scalars(select(FifoAllocation).where(FifoAllocation.sale_id == sale_id)).all()
    expenses = db.scalars(select(Expense).where(Expense.sale_id == sale_id)).all()
    return {
        "sale_id": sale.id, "date": sale.sale_date.isoformat(), "product": sale.product.name,
        "marketplace": sale.marketplace, "quantity": sale.quantity,
        "revenue": sale.quantity * sale.unit_price_kopecks,
        "fifo": [{"purchase_id": a.purchase_id, "quantity": a.quantity, "unit_cost": a.unit_cost_kopecks,
                  "total": a.quantity * a.unit_cost_kopecks} for a in allocations],
        "expenses": [{"type": e.expense_type, "amount": e.amount_kopecks} for e in expenses],
    }
