"""
Knowledge Record

Typed representation of one SAP MDG knowledge-base entry as stored in
data/knowledge/sap_mdg_knowledge.json.

Every field carries a default so that a knowledge file with additional or
missing attributes still loads: `from_dict()` drops unknown keys instead of
raising TypeError, which keeps the retrieval layer working while the
knowledge base evolves.
"""

from __future__ import annotations

from dataclasses import dataclass, field, fields
from typing import Any, Dict, List


@dataclass
class KnowledgeRecord:
    """A single SAP MDG incident resolution record."""

    # ---- identity ---------------------------------------------------------
    id: int = 0

    # ---- classification ---------------------------------------------------
    module: str = ""
    business_object: str = ""
    category: str = ""
    priority: str = ""
    complexity: str = ""

    # ---- incident content -------------------------------------------------
    issue: str = ""
    possible_root_causes: List[str] = field(default_factory=list)
    diagnostic_steps: List[str] = field(default_factory=list)
    recommended_resolution: List[str] = field(default_factory=list)
    sap_transactions: List[str] = field(default_factory=list)

    # ---- ownership --------------------------------------------------------
    responsible_department: str = ""
    support_team: str = ""
    resolver_role: str = ""
    escalation_level: str = ""

    # ---- business context -------------------------------------------------
    business_process: str = ""
    affected_system: str = ""
    business_impact: str = ""
    change_required: bool = False

    # ---- service levels ---------------------------------------------------
    sla: str = ""
    estimated_resolution_time: str = ""

    # ---- retrieval aids ---------------------------------------------------
    keywords: List[str] = field(default_factory=list)
    references: List[str] = field(default_factory=list)

    # ----------------------------------------------------------------------
    # Construction
    # ----------------------------------------------------------------------

    @classmethod
    def field_names(cls) -> set[str]:
        return {f.name for f in fields(cls)}

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "KnowledgeRecord":
        """Build a record from a JSON object, ignoring unknown keys."""
        known = cls.field_names()
        return cls(**{k: v for k, v in data.items() if k in known})

    # ----------------------------------------------------------------------
    # Embedding text
    # ----------------------------------------------------------------------

    def to_embedding_text(self) -> str:
        """Flatten the record into the text that gets embedded."""
        parts: List[str] = []
        for value in (
            self.issue,
            self.module,
            self.business_object,
            self.category,
            self.possible_root_causes,
            self.diagnostic_steps,
            self.recommended_resolution,
            self.responsible_department,
            self.support_team,
            self.resolver_role,
            self.business_process,
            self.business_impact,
            self.sap_transactions,
            self.keywords,
        ):
            if isinstance(value, list):
                parts.extend(str(item) for item in value)
            elif value:
                parts.append(str(value))
        return " ".join(parts)

    def __str__(self) -> str:  # pragma: no cover - debugging helper
        return f"KnowledgeRecord(id={self.id}, issue={self.issue!r})"
