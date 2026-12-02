"""
Prompt Builder

Builds the evidence-grounded RAG prompt sent to the local Llama 3.2 model.

Design rationale
----------------
The previous prompt was ~250 lines and repeatedly instructed the model that
returning an empty list was acceptable ("If no reliable resolution is
supported: []"). A 3-billion-parameter model reads that as the cheapest
compliant answer and takes it: the observed output was frequently
`"root_cause": []` or `[[]]`, which is why the dashboard showed nothing
useful.

This version keeps the anti-hallucination discipline — every claim must be
traceable to retrieved evidence — but removes the empty-output escape hatch
and replaces it with a bounded synthesis task: select the relevant evidence,
adapt it to the ticket's wording, and state which retrieved incident supports
each item. It is also roughly half the length, which materially improves
instruction-following in small models, and it ends with a worked example so
the output schema is unambiguous.
"""

from __future__ import annotations

from typing import List

from app.models.knowledge_record import KnowledgeRecord

MAX_ITEMS_PER_FIELD = 6


def _joined(value, separator: str = "; ") -> str:
    if value is None:
        return "not recorded"
    if isinstance(value, (list, tuple)):
        items = [str(item).strip() for item in value if str(item).strip()]
        return separator.join(items) if items else "not recorded"
    text = str(value).strip()
    return text or "not recorded"


class PromptBuilder:

    @staticmethod
    def build(
        user_query: str,
        retrieved_records: List[KnowledgeRecord],
    ) -> str:

        # ---------------------------------------------------------------
        # Evidence block — one compact section per retrieved incident
        # ---------------------------------------------------------------

        evidence_blocks = []

        for index, record in enumerate(retrieved_records, start=1):
            evidence_blocks.append(
                f"""--- EVIDENCE {index} ---
Issue: {_joined(getattr(record, "issue", ""))}
Business object: {_joined(getattr(record, "business_object", ""))} | Module: {_joined(getattr(record, "module", ""))} | Category: {_joined(getattr(record, "category", ""))}
Known root causes: {_joined(getattr(record, "possible_root_causes", []))}
Diagnostic steps: {_joined(getattr(record, "diagnostic_steps", []))}
Resolutions: {_joined(getattr(record, "recommended_resolution", []))}
SAP transactions: {_joined(getattr(record, "sap_transactions", []))}
Owner: {_joined(getattr(record, "responsible_department", ""))} / {_joined(getattr(record, "resolver_role", ""))}
Business process: {_joined(getattr(record, "business_process", ""))}
Business impact: {_joined(getattr(record, "business_impact", ""))}
Priority: {_joined(getattr(record, "priority", ""))} | SLA: {_joined(getattr(record, "sla", ""))}"""
            )

        evidence = "\n\n".join(evidence_blocks)

        # ---------------------------------------------------------------
        # Prompt
        # ---------------------------------------------------------------

        return f"""You are a senior SAP Master Data Governance (SAP MDG) support consultant
writing an incident analysis for a support engineer who will act on it today.

TICKET
{user_query}

RETRIEVED SAP MDG EVIDENCE
{evidence}

YOUR TASK
Analyse the ticket using the retrieved evidence above. Select the evidence that
genuinely matches the ticket's symptoms, technical terms and transactions, then
write a specific, actionable analysis in the engineer's language.

GROUNDING RULES
1. Every root cause, diagnostic step and resolution must be supported by at
   least one EVIDENCE block. Never invent SAP transactions, tables, parameters,
   error codes or notes that do not appear above.
2. Prefer the evidence that shares concrete technical terms with the ticket
   (SM59, SMQ1, SMQ2, DRFOUT, DRFLOG, RFC, queue, workflow, change request,
   activation, replication, timeout, authorization). Do not default to
   EVIDENCE 1 simply because it is first.
3. You may combine several evidence blocks when they genuinely describe the
   same failure. Do not merge unrelated incidents just because they share a
   module.
4. Adapt the evidence to the ticket. Restate each item using the ticket's own
   objects and symptoms rather than copying the source sentence verbatim.
5. End each root cause, diagnostic step and resolution with its source marker,
   for example "(EVIDENCE 2)". Use the marker of the block that supports it.

CONTENT REQUIREMENTS
- issue_summary: two or three sentences. State what failed, which SAP MDG
  object and process are affected, and the operational consequence. Reference
  the ticket's specific symptoms — never a generic restatement.
- root_cause: 2 to 4 entries, ordered most to least likely, each naming the
  failing component or configuration rather than a symptom.
- diagnostic_steps: 3 to 6 entries in execution order, from fastest check to
  deepest investigation. Name the transaction or log to inspect and what a
  positive finding looks like.
- recommended_resolution: 2 to 5 entries in execution order. Note any
  precondition (for example a transport, an approval, a downtime window)
  before a step that requires it.
- Never return an empty list. If the evidence is thin, return the single
  best-supported entry and say plainly in issue_summary that the knowledge
  base coverage for this ticket is limited.

OUTPUT
Return one JSON object and nothing else. No markdown, no code fences, no text
before or after. Maximum {MAX_ITEMS_PER_FIELD} entries per list. Every list
element must be a plain string — never a nested list or an object.

Schema and worked example of the expected level of detail:

{{
  "issue_summary": "Supplier replication from MDG to the connected ECC system is failing at the outbound step, leaving newly approved vendor records unavailable downstream. The failure pattern matches an RFC-layer timeout rather than a data validation error. Procurement cannot raise purchase orders against the affected vendors until replication completes.",
  "root_cause": [
    "RFC destination to the target ECC client is timing out under the current payload size (EVIDENCE 1)",
    "Outbound queue is blocked by an earlier LUW that has not been retried (EVIDENCE 2)"
  ],
  "diagnostic_steps": [
    "Run the SM59 connection test for the target RFC destination and record the response time (EVIDENCE 1)",
    "Inspect SMQ1 for stuck outbound entries and note the status text of the first blocked LUW (EVIDENCE 2)",
    "Review the SLG1 application log for the replication run and identify the first error rather than the last (EVIDENCE 1)"
  ],
  "recommended_resolution": [
    "Clear the blocked LUW in SMQ1, then re-trigger replication with DRFOUT for the affected business object (EVIDENCE 2)",
    "If the timeout recurs, raise the gateway timeout parameter on the RFC destination and retest before the next replication window (EVIDENCE 1)"
  ],
  "responsible_department": "SAP MDG Functional Team",
  "resolver_role": "SAP MDG Technical Consultant",
  "business_impact": "Vendor master records are unavailable in ECC, blocking purchase order creation for the affected suppliers.",
  "confidence": ""
}}

Leave "confidence" as an empty string. The backend computes it from retrieval
similarity. Now produce the JSON object for the ticket above."""
