"""Request schemas for the emphasis-terms (allergen word list) API."""

from __future__ import annotations

from pydantic import BaseModel, Field, field_validator

MAX_LABELS = 200
MAX_FORMS = 30
MAX_LEN = 60


class TermIn(BaseModel):
    label: str = Field(max_length=MAX_LEN)
    forms: list[str] = Field(default_factory=list, max_length=MAX_FORMS)
    is_allergen: bool = True

    @field_validator("label")
    @classmethod
    def _label(cls, v: str) -> str:
        v = " ".join(v.split())
        if not v:
            raise ValueError("label must not be empty")
        return v

    @field_validator("forms")
    @classmethod
    def _forms(cls, v: list[str]) -> list[str]:
        out: list[str] = []
        for raw in v:
            form = " ".join(raw.split()).lower()
            if not form:
                raise ValueError("forms must not be empty")
            if len(form) > MAX_LEN:
                raise ValueError(f"form longer than {MAX_LEN} characters")
            if form not in out:
                out.append(form)
        return out


class ReplaceTermsRequest(BaseModel):
    terms: list[TermIn] = Field(min_length=1, max_length=MAX_LABELS)
