"""The ficha: what the AI may say about a decree, each statement tied to the decree's own words."""

from __future__ import annotations

from pydantic import BaseModel, Field


class Cita(BaseModel):
    article_key: str
    fragment: str


class Claim(BaseModel):
    text: str
    citations: list[Cita]


class Scenario(BaseModel):
    condition: str
    consequence: str
    citations: list[Cita]


class Purpose(BaseModel):
    purpose: Claim | None
    character: Claim | None
    scope: Claim | None
    executor: Claim | None
    term: Claim | None
    legal_framework: list[Claim]


class Change(BaseModel):
    target: str
    before: str | None
    after: str | None
    comparable: bool


class Ficha(BaseModel):
    what_it_says: list[Claim]
    purpose_and_mechanisms: Purpose
    affected: list[Claim]
    in_force: Claim | None
    needs_regulation: list[Claim]
    scenarios: list[Scenario]
    limits: list[str]
    changes: list[Change] = Field(default_factory=list)
