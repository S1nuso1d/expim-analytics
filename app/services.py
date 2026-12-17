from collections import defaultdict
from sqlalchemy.orm import Session
from sqlalchemy import select
from .models import Product, Purchase, Sale, Expense, FifoAllocation

EXPENSE_TYPES = ("commission", "logistics", "advertising")

def rub_to_kopecks(value: float) -> int:
    return int(round(value * 100))

def rebuild_fifo(db: Session) -> None:
    # Rebuild all allocations atomically. For this small prototype the full
    # rebuild is simpler and safer than partial invalidation.
    db.query(FifoAllocation).delete()
    db.flush()
    products = db.scalars(select(Product)).all()
    for product in products:
        purchases = db.scalars(
            select(Purchase).where(Purchase.product_id == product.id)
            .order_by(Purchase.purchase_date, Purchase.id)
        ).all()
        sales = db.scalars(
            select(Sale).where(Sale.product_id == product.id)
            .order_by(Sale.sale_date, Sale.id)
        ).all()
        lots = [{"purchase": p, "remaining": p.quantity} for p in purchases]
        lot_index = 0
        for sale in sales:
            remaining = sale.quantity
            while remaining > 0:
                while lot_index < len(lots) and lots[lot_index]["remaining"] == 0:
                    lot_index += 1
                if lot_index >= len(lots):
                    raise ValueError(
                        f"Недостаточно остатка товара «{product.name}» "
                        f"для продажи от {sale.sale_date.isoformat()}"
                    )
                lot = lots[lot_index]
                if lot["purchase"].purchase_date > sale.sale_date:
                    raise ValueError("Нельзя списать поступление, которое произошло после продажи")
                allocated = min(remaining, lot["remaining"])
                db.add(FifoAllocation(
                    sale_id=sale.id,
                    purchase_id=lot["purchase"].id,
                    quantity=allocated,
                    unit_cost_kopecks=lot["purchase"].unit_cost_kopecks,
                ))
                lot["remaining"] -= allocated
                remaining -= allocated
    db.flush()

def product_stock(db: Session):
    products = db.scalars(select(Product).order_by(Product.id)).all()
    result = []
    for p in products:
        purchases = db.scalars(select(Purchase).where(Purchase.product_id == p.id)).all()
        sales = db.scalars(select(Sale).where(Sale.product_id == p.id)).all()
        qty_in = sum(x.quantity for x in purchases)
        qty_out = sum(x.quantity for x in sales)
        allocations = db.scalars(
            select(FifoAllocation).join(Sale, Sale.id == FifoAllocation.sale_id)
            .where(Sale.product_id == p.id)
        ).all()
        allocated_by_lot = defaultdict(int)
        for a in allocations:
            allocated_by_lot[a.purchase_id] += a.quantity
        stock_value = sum(
            (lot.quantity - allocated_by_lot[lot.id]) * lot.unit_cost_kopecks
            for lot in purchases
        )
        result.append({
            "product_id": p.id, "sku": p.sku, "name": p.name,
            "stock_qty": qty_in - qty_out, "stock_value_kopecks": stock_value,
            "sold_qty": qty_out,
        })
    return result

def analytics(db: Session, date_from=None, date_to=None):
    query = select(Sale).order_by(Sale.sale_date, Sale.id)
    if date_from:
        query = query.where(Sale.sale_date >= date_from)
    if date_to:
        query = query.where(Sale.sale_date <= date_to)
    sales = db.scalars(query).all()
    products = {p.id: p for p in db.scalars(select(Product)).all()}
    all_allocations = db.scalars(select(FifoAllocation)).all()
    allocations_by_sale = defaultdict(int)
    for a in all_allocations:
        allocations_by_sale[a.sale_id] += a.quantity * a.unit_cost_kopecks
    expenses = db.scalars(select(Expense)).all()
    expenses_by_sale = defaultdict(int)
    expense_types = defaultdict(int)
    for e in expenses:
        expenses_by_sale[e.sale_id] += e.amount_kopecks
        expense_types[e.expense_type] += e.amount_kopecks
    totals = {"revenue": 0, "cogs": 0, "expenses": 0, "profit": 0, "units": 0}
    by_marketplace = defaultdict(lambda: {"marketplace": "", "revenue": 0, "cogs": 0, "expenses": 0, "profit": 0, "units": 0})
    by_product = defaultdict(lambda: {"product_id": 0, "name": "", "revenue": 0, "cogs": 0, "expenses": 0, "profit": 0, "units": 0})
    sale_rows = []
    for s in sales:
        revenue = s.quantity * s.unit_price_kopecks
        cogs = allocations_by_sale[s.id]
        exp = expenses_by_sale[s.id]
        profit = revenue - cogs - exp
        totals["revenue"] += revenue; totals["cogs"] += cogs
        totals["expenses"] += exp; totals["profit"] += profit; totals["units"] += s.quantity
        m = by_marketplace[s.marketplace]; m["marketplace"] = s.marketplace
        for key, val in (("revenue", revenue), ("cogs", cogs), ("expenses", exp), ("profit", profit), ("units", s.quantity)):
            m[key] += val
        p = by_product[s.product_id]; p["product_id"] = s.product_id; p["name"] = products[s.product_id].name
        for key, val in (("revenue", revenue), ("cogs", cogs), ("expenses", exp), ("profit", profit), ("units", s.quantity)):
            p[key] += val
        sale_rows.append({
            "id": s.id, "date": s.sale_date.isoformat(), "marketplace": s.marketplace,
            "product": products[s.product_id].name, "quantity": s.quantity,
            "revenue": revenue, "cogs": cogs, "expenses": exp, "profit": profit,
        })
    totals["margin_percent"] = round(totals["profit"] / totals["revenue"] * 100, 2) if totals["revenue"] else 0
    stock = product_stock(db)
    return {
        "totals": totals,
        "by_marketplace": list(by_marketplace.values()),
        "by_product": sorted(by_product.values(), key=lambda x: x["profit"], reverse=True),
        "stock": stock,
        "sales": sale_rows,
        "expense_breakdown": dict(expense_types),
    }
