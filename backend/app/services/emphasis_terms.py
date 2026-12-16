"""Emphasis terms (allergen words) — company-wide list + UK defaults."""

from __future__ import annotations

from typing import Any

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.models.emphasis_term import EmphasisTerm
from app.schemas.emphasis_terms import TermIn


def _t(label: str, *forms: str, allergen: bool = True) -> dict[str, Any]:
    return {"label": label, "forms": list(forms), "is_allergen": allergen}


def _pl(*words: str) -> list[str]:
    """word → [word, word+s]."""
    return [f for w in words for f in (w, f"{w}s")]


# UK default list as given by the owner (2026-12-16), plus the obvious
# singular/plural forms, the gluten cereals the law names (spelt, khorasan),
# OATS and CRUSTACEANS (both legally required). "BOLD" is not an allergen:
# product descriptions say "allergens in BOLD" and that word is emphasised too.
UK_DEFAULT_TERMS: list[dict[str, Any]] = [
    _t("WHEAT", "wheat", "spelt", "khorasan"),
    _t("RYE", "rye"),
    _t("BARLEY", "barley"),
    _t("OATS", "oat", "oats"),
    _t("SOYA", "soya", "soy", "soybean", "soybeans"),
    _t("BOLD", "bold", allergen=False),
    _t("CELERY", "celery", "celeriac"),
    _t("EGG", "egg", "eggs"),
    _t("MILK", "milk", "butter", "cream", "cheese", "whey", "yoghurt", "lactose"),
    _t("MUSTARD", "mustard"),
    _t(
        "NUTS",
        "nut",
        "nuts",
        *_pl("almond", "hazelnut", "walnut", "cashew", "pecan", "brazil nut", "pistachio"),
        "macadamia",
        "macadamias",
    ),
    _t("PEANUTS", "peanut", "peanuts"),
    _t("SESAME SEEDS", "sesame", "sesame seeds"),
    _t("LUPIN", "lupin", "lupine"),
    _t(
        "SULPHUR DIOXIDE",
        "sulphur dioxide",
        "sulphite",
        "sulphites",
        "sulfite",
        "sulfites",
    ),
    _t("GLUTEN", "gluten"),
    _t("FISH", "fish"),
    _t("MOLLUSCS", "mollusc", "molluscs"),
    _t("CRUSTACEANS", "crustacean", "crustaceans"),
]


def list_terms(session: Session) -> list[EmphasisTerm]:
    stmt = select(EmphasisTerm).order_by(EmphasisTerm.sort_order, EmphasisTerm.id)
    return list(session.execute(stmt).scalars().all())


def all_forms(session: Session) -> list[str]:
    return [f for term in list_terms(session) for f in term.forms]


def _with_label_form(label: str, forms: list[str]) -> list[str]:
    own = " ".join(label.split()).lower()
    return forms if own in forms else [own, *forms]


def replace_all(session: Session, items: list[TermIn]) -> list[EmphasisTerm]:
    session.execute(delete(EmphasisTerm))
    for order, item in enumerate(items):
        session.add(
            EmphasisTerm(
                label=item.label,
                forms=_with_label_form(item.label, item.forms),
                is_allergen=item.is_allergen,
                sort_order=order,
            )
        )
    session.commit()
    return list_terms(session)


def restore_defaults(session: Session) -> list[EmphasisTerm]:
    return replace_all(session, [TermIn.model_validate(t) for t in UK_DEFAULT_TERMS])


def to_public(term: EmphasisTerm) -> dict[str, Any]:
    return {
        "id": term.id,
        "label": term.label,
        "forms": list(term.forms),
        "is_allergen": term.is_allergen,
    }
