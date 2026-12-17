# -*- coding: utf-8 -*-
"""Enterprise Quantitative Data Governance & Agent Trajectory Ontology (Pydantic v2).

Enforces Palantir-style strict Entity Classes, Domain -> Predicate -> Range triple signatures,
functional cardinality (`exclusive_slot`), bitemporal validity windows, and Row-Level IP Clearance
(`PUBLIC_GOVERNANCE` vs `INTERNAL_ALPHA_P0`).
"""
from __future__ import annotations

from typing import Any, Literal
from pydantic import BaseModel, Field, model_validator

EntityClass = Literal[
    "MarketField",
    "TemporalTier",
    "AlphaFactor",
    "FactorProject",
    "DataRepository",
    "AgentSession",
    "HazardTrap",
]

EdgePredicate = Literal[
    "BELONGS_TO_TIER",
    "EXPOSES_HAZARD",
    "DEPENDS_ON_FIELD",
    "REQUIRES_TIER",
    "MINED_BY_PROJECT",
    "HARVESTED_INTO",
    "GOVERNED_BY_HUB",
    "SPAWNED_SUBAGENT",
    "TOUCHED_REPOSITORY",
    "INVESTIGATED_ASSET",
]

ClearanceLevel = Literal["PUBLIC_GOVERNANCE", "INTERNAL_ALPHA_P0"]

# Strict Domain -> Predicate -> Range Ontology Whitelist + (is_exclusive_1to1_slot)
ALLOWED_TRIPLE_SIGNATURES: dict[tuple[str, str, str], bool] = {
    ("MarketField", "BELONGS_TO_TIER", "TemporalTier"): True,
    ("MarketField", "EXPOSES_HAZARD", "HazardTrap"): False,
    ("TemporalTier", "EXPOSES_HAZARD", "HazardTrap"): False,
    ("AlphaFactor", "DEPENDS_ON_FIELD", "MarketField"): False,
    ("AlphaFactor", "REQUIRES_TIER", "TemporalTier"): True,
    ("AlphaFactor", "MINED_BY_PROJECT", "FactorProject"): True,
    ("AlphaFactor", "EXPOSES_HAZARD", "HazardTrap"): False,
    ("FactorProject", "HARVESTED_INTO", "DataRepository"): False,
    ("DataRepository", "HARVESTED_INTO", "DataRepository"): False,
    ("MarketField", "GOVERNED_BY_HUB", "DataRepository"): True,
    ("AgentSession", "SPAWNED_SUBAGENT", "AgentSession"): False,
    ("AgentSession", "TOUCHED_REPOSITORY", "DataRepository"): False,
    ("AgentSession", "INVESTIGATED_ASSET", "FactorProject"): False,
    ("AgentSession", "INVESTIGATED_ASSET", "TemporalTier"): False,
    ("AgentSession", "INVESTIGATED_ASSET", "HazardTrap"): False,
}


class OntologyEntity(BaseModel):
    entity_id: str = Field(..., min_length=1)
    name: str = Field(..., min_length=1)
    entity_class: EntityClass
    clearance: ClearanceLevel = "PUBLIC_GOVERNANCE"
    summary: str = ""
    attrs: dict[str, Any] = Field(default_factory=dict)


class OntologyTriple(BaseModel):
    src_id: str = Field(..., min_length=1)
    src_class: EntityClass
    predicate: EdgePredicate
    dst_id: str = Field(..., min_length=1)
    dst_class: EntityClass
    fact_text: str = Field(..., min_length=1)
    valid_at: str = "2016-01-04T00:00:00Z"
    invalid_at: str | None = None
    clearance: ClearanceLevel = "PUBLIC_GOVERNANCE"
    exclusive_slot: bool = False

    @model_validator(mode="after")
    def validate_domain_range_signature(self) -> "OntologyTriple":
        sig = (self.src_class, self.predicate, self.dst_class)
        if sig not in ALLOWED_TRIPLE_SIGNATURES:
            raise ValueError(
                f"OntologySchemaViolation: Triple signature ({self.src_class}) -[{self.predicate}]-> ({self.dst_class}) "
                f"is forbidden by the Enterprise Ontology Registry!"
            )
        self.exclusive_slot = ALLOWED_TRIPLE_SIGNATURES[sig]
        return self
