"""Catalog search service."""
from __future__ import annotations

from typing import List, Optional

from sqlalchemy import or_, String
from sqlalchemy.orm import Session

from athena.db.models import Product


class CatalogService:
    def __init__(self, db: Session):
        self.db = db

    def search(self, query: str = "", category: Optional[str] = None, limit: int = 5, min_price: Optional[float] = None, max_price: Optional[float] = None) -> List[dict]:
        q = self.db.query(Product)
        if category:
            q = q.filter(Product.category.ilike(f"%{category}%"))
        if query:
            terms = [t for t in query.lower().split() if len(t) > 1]
            if terms:
                cond = []
                for t in terms:
                    cond.append(Product.name.ilike(f"%{t}%"))
                    cond.append(Product.description.ilike(f"%{t}%"))
                    cond.append(Product.tags.cast(String) if False else Product.category.ilike(f"%{t}%"))
                # combine with OR across all term conditions
                from sqlalchemy import or_ as _or
                ors = []
                for t in terms:
                    ors.append(Product.name.ilike(f"%{t}%"))
                    ors.append(Product.description.ilike(f"%{t}%"))
                    ors.append(Product.category.ilike(f"%{t}%"))
                q = q.filter(_or(*ors))
        if min_price is not None:
            q = q.filter(Product.price >= min_price)
        if max_price is not None:
            q = q.filter(Product.price <= max_price)
        q = q.order_by(Product.rating.desc())
        rows = q.limit(limit).all()
        return [p.to_dict() for p in rows]

    def get(self, sku: str) -> Optional[dict]:
        p = self.db.query(Product).filter(Product.sku == sku).first()
        return p.to_dict() if p else None

    def categories(self) -> List[str]:
        return sorted({p.category for p in self.db.query(Product).all()})

    def recommend(self, tags: List[str], limit: int = 5) -> List[dict]:
        if not tags:
            return self.search("", limit=limit)
        ors = []
        for t in tags:
            ors.append(Product.tags.cast if False else Product.name.ilike(f"%{t}%"))
        # tag-based: fetch all and score
        allp = self.db.query(Product).all()
        scored = []
        for p in allp:
            score = sum(1 for t in tags if t.lower() in [x.lower() for x in (p.tags or [])] or t.lower() in p.name.lower())
            if score > 0:
                scored.append((score, p))
        scored.sort(key=lambda x: (-x[0], -x[1].rating))
        return [p.to_dict() for _, p in scored[:limit]] or [p.to_dict() for p in allp[:limit]]

    def in_stock(self, sku: str, qty: int = 1) -> bool:
        p = self.db.query(Product).filter(Product.sku == sku).first()
        return bool(p and p.stock >= qty)