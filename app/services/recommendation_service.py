"""
Recommendation Service

Handles:

1. Semantic Retrieval
2. SAP MDG Relevance Validation
3. Prompt Generation
4. LLM Recommendation
5. Fallback Logic
6. Confidence Calculation
7. Similar Incident Preparation
"""

import json
import time

from app.retriever.retriever import SemanticRetriever
from app.llm.prompt_builder import PromptBuilder
from app.core.logger import get_logger
from app.llm.ollama_client import OllamaClient
from app.services.response_normalizer import (
    clean_list,
    clean_text,
    normalize_recommendation,
    validate_citations,
)


logger = get_logger("service")


class RecommendationService:

    def __init__(self):

        # -------------------------------------------------
        # Initialize Retriever
        # -------------------------------------------------

        self.retriever = SemanticRetriever()

        # -------------------------------------------------
        # Initialize Local LLM
        # -------------------------------------------------

        self.llm = OllamaClient()

        # -------------------------------------------------
        # Minimum SAP MDG Relevance Threshold
        #
        # 0.40 = 40% similarity
        #
        # Tickets below this threshold will NOT
        # be sent to the LLM.
        # -------------------------------------------------

        # -------------------------------------------------
        # Minimum SAP MDG Relevance Threshold
        #
        # Applied to the SEMANTIC similarity, not the hybrid score.
        #
        # The hybrid score is 0.60*semantic + 0.25*keyword +
        # 0.10*business_object + 0.05*category. Its non-semantic terms sum
        # to exactly 0.40, so gating the hybrid score at 0.40 admitted
        # tickets with zero semantic similarity whenever ordinary English
        # words in the keyword list ("customer", "timeout", "connection")
        # happened to appear. Conversely a perfect semantic match with no
        # keyword hit peaks at 0.60, making the upper confidence bands
        # unreachable.
        #
        # The hybrid score remains the RANKING signal; relevance and
        # confidence are judged on semantic similarity alone.
        # -------------------------------------------------

        self.MIN_RELEVANCE_THRESHOLD = 0.40


    @staticmethod
    def best_semantic_similarity(results) -> float:
        """Highest semantic (cosine) similarity among the retrieved results.

        Falls back to the hybrid score for a result that carries no separate
        semantic value.
        """
        return max(
            float(item.get("semantic_similarity", item["similarity"]))
            for item in results
        )


    def analyze_ticket(self, ticket: str):

        start_time = time.time()

        # =====================================================
        # STEP 1 : Retrieve Similar SAP MDG Incidents
        # =====================================================

        results = self.retriever.search(
            ticket,
            top_k=3
        )

        # =====================================================
        # NO RETRIEVAL RESULTS
        # =====================================================

        if not results:

            response_time = round(
                time.time() - start_time,
                3
            )

            return {

                "version": "1.0.0",

                "generated_at": time.strftime(
                    "%Y-%m-%d %H:%M:%S"
                ),

                "ticket": ticket,

                "response_time": response_time,

                # `records` is not defined yet on this path
                "retrieved_records": 0,

                "status": "rejected",

                "rejection_reason": (
                    "No relevant SAP MDG knowledge "
                    "was found for the submitted ticket."
                ),

                "recommendation": {

                    "issue_summary": (
                        "No sufficiently relevant "
                        "SAP MDG incident was found."
                    ),

                    "root_cause": [],

                    "diagnostic_steps": [],

                    "recommended_resolution": [],

                    "responsible_department": "",

                    "resolver_role": "",

                    "business_impact": "",

                    "confidence": 0,

                    "confidence_level": "Rejected",

                    "reasoning": (
                        "The knowledge base did not "
                        "contain a sufficiently relevant "
                        "SAP MDG incident."
                    ),

                    "retrieval_method": (
                        "Semantic Search "
                        "(Sentence Transformers + FAISS)"
                    ),

                    "llm": "Llama 3.2",

                    "embedding_model": (
                        "all-MiniLM-L6-v2"
                    ),

                    "retrieved_records": 0
                },

                "similar_incidents": []
            }


        # =====================================================
        # STEP 2 : Extract Retrieved Records
        # =====================================================

        records = [

            item["record"]

            for item in results

        ]


        # =====================================================
        # STEP 3 : SAP MDG RELEVANCE CHECK
        # =====================================================

        # Results are ordered by the HYBRID score, so results[0] is not
        # necessarily the closest semantic match. Judge relevance on the best
        # semantic similarity among the retrieved records; otherwise a
        # keyword-boosted record with low semantic similarity at rank 1 could
        # get the ticket rejected although a strong semantic match was
        # retrieved at rank 2.
        top_similarity = self.best_semantic_similarity(results)

        # -----------------------------------------------------
        # Reject unrelated / low-relevance tickets
        # -----------------------------------------------------

        if top_similarity < self.MIN_RELEVANCE_THRESHOLD:

            response_time = round(
                time.time() - start_time,
                3
            )

            similarity_percentage = round(
                top_similarity * 100,
                2
            )

            return {

                "version": "1.0.0",

                "generated_at": time.strftime(
                    "%Y-%m-%d %H:%M:%S"
                ),

                "ticket": ticket,

                "response_time": response_time,

                "retrieved_records": len(records),

                "status": "rejected",

                "rejection_reason": (
                    "The submitted ticket does not "
                    "appear to be related to SAP MDG "
                    "based on the available knowledge base."
                ),

                "rejection_message": (
                    "Please submit an SAP MDG-related "
                    "support ticket and try again."
                ),

                "similarity_score": similarity_percentage,

                "recommendation": {

                    "issue_summary": (
                        "The submitted ticket could not "
                        "be matched sufficiently to SAP MDG "
                        "knowledge."
                    ),

                    "root_cause": [],

                    "diagnostic_steps": [],

                    "recommended_resolution": [],

                    "responsible_department": "",

                    "resolver_role": "",

                    "business_impact": "",

                    "confidence": similarity_percentage,

                    "confidence_level": "Rejected",

                    "reasoning": (

                        "The highest retrieved similarity "
                        f"was {similarity_percentage:.2f}%, "
                        "which is below the minimum SAP MDG "
                        "relevance threshold of "
                        f"{self.MIN_RELEVANCE_THRESHOLD * 100:.0f}%. "
                        "The LLM was not invoked."
                    ),

                    "retrieval_method": (
                        "Semantic Search "
                        "(Sentence Transformers + FAISS)"
                    ),

                    "llm": "Llama 3.2",

                    "embedding_model": (
                        "all-MiniLM-L6-v2"
                    ),

                    "retrieved_records": 0
                },

                "similar_incidents": []
            }


        # =====================================================
        # STEP 4 : Build RAG Prompt
        # =====================================================

        prompt = PromptBuilder.build(
            ticket,
            records
        )


        # =====================================================
        # STEP 5 : Generate AI Recommendation
        # =====================================================

        answer = self.llm.generate(
            prompt
        )


        # =====================================================
        # STEP 6 : Parse LLM JSON Response
        # =====================================================

        try:

            recommendation = json.loads(
                answer
            )

        except (json.JSONDecodeError, TypeError):

            recommendation = {}

        # The model sometimes returns a list or a bare string, both of
        # which parse successfully but have no .get(); fall back to the
        # retrieved records in that case.
        if not isinstance(recommendation, dict):

            recommendation = {}


        # Normalise BEFORE the fallback below.
        #
        # Small models routinely return structurally valid but semantically
        # empty values: [[]], [""], "[]", ["N/A"], [{"cause": "..."}].
        # Normalising first means such a field reduces to [] and correctly
        # triggers the knowledge-base fallback, instead of being rendered
        # literally as "[]" in the dashboard.
        recommendation = normalize_recommendation(recommendation)


        # =====================================================
        # STEP 7 : Fallback Using the Retrieved Knowledge
        # =====================================================
        #
        # Any field that survived normalisation as empty is filled from the
        # retrieved records. List fields draw on ALL retrieved records rather
        # than only the closest one, so a thin LLM answer still yields a
        # substantive, evidence-backed recommendation.

        best_record = records[0]

        def _merge(attribute: str, limit: int) -> list:
            """Collect one field across every retrieved record, de-duplicated,
            ordered by retrieval rank, and tagged with its source.

            Each entry is stamped with the (EVIDENCE n) marker of the record it
            came from. The LLM only marks some of its own statements, which
            left the dashboard showing a source chip on one finding and nothing
            on the next. Fallback content is drawn straight from a known
            record, so its provenance is not a guess — every item can carry a
            verifiable marker.
            """
            merged: list = []
            seen: set[str] = set()

            for rank, record in enumerate(records, start=1):
                for item in clean_list(getattr(record, attribute, [])):
                    key = item.lower().rstrip(".")
                    if key in seen:
                        continue
                    seen.add(key)
                    merged.append(f"{item} (EVIDENCE {rank})")
                    if len(merged) >= limit:
                        return merged

            return merged

        # -- issue summary -------------------------------------------------
        if not recommendation.get("issue_summary"):

            recommendation["issue_summary"] = (
                f"{clean_text(best_record.issue, 'Unclassified SAP MDG incident')} "
                f"The submitted ticket matches "
                f"{clean_text(best_record.business_object, 'an SAP MDG object')} "
                f"handling in module "
                f"{clean_text(best_record.module, 'SAP MDG')} "
                f"({clean_text(best_record.category, 'general')})."
            ).strip()

            recommendation["summary_source"] = "knowledge_base"

        else:
            recommendation["summary_source"] = "llm"

        # -- list fields ---------------------------------------------------
        list_sources = {
            "root_cause": ("possible_root_causes", 5),
            "diagnostic_steps": ("diagnostic_steps", 6),
            "recommended_resolution": ("recommended_resolution", 6),
        }

        grounding: dict = {}

        for field, (attribute, limit) in list_sources.items():

            if recommendation.get(field):
                # cap the LLM path at the same limit as the fallback, so
                # output length does not depend on provenance
                recommendation[field] = clean_list(
                    recommendation[field],
                    max_items=limit,
                )
                grounding[field] = "llm"
                continue

            # _merge already includes records[0], so an empty result here
            # means no retrieved record carries this field at all.
            recommendation[field] = _merge(attribute, limit)
            grounding[field] = "knowledge_base"

        recommendation["grounding"] = grounding

        # -- validate evidence citations -----------------------------------
        #
        # The prompt asks the model to mark each statement with the retrieved
        # incident that supports it, e.g. "(EVIDENCE 2)". Nothing stops it
        # citing EVIDENCE 7 when only three records were retrieved. An
        # unverifiable citation undermines the traceability guarantee, so
        # out-of-range markers are stripped and counted.

        invalid_citations = 0

        for field in list_sources:
            validated, invalid = validate_citations(
                recommendation.get(field, []),
                len(records),
            )
            recommendation[field] = validated
            invalid_citations += invalid

        # the summary can carry a marker too
        summary_validated, summary_invalid = validate_citations(
            [recommendation.get("issue_summary", "")],
            len(records),
        )
        recommendation["issue_summary"] = (
            summary_validated[0] if summary_validated else ""
        )
        invalid_citations += summary_invalid

        recommendation["invalid_citations"] = invalid_citations

        if invalid_citations:
            logger.warning(
                "Stripped %d citation(s) referring to records outside "
                "the %d retrieved.",
                invalid_citations,
                len(records),
            )

        # -- scalar fields -------------------------------------------------
        scalar_sources = {
            "responsible_department": "responsible_department",
            "resolver_role": "resolver_role",
            "support_team": "support_team",
            "business_impact": "business_impact",
        }

        for field, attribute in scalar_sources.items():

            if not recommendation.get(field):

                recommendation[field] = clean_text(
                    getattr(best_record, attribute, "")
                )

        # -- operational context straight from the knowledge base ----------
        recommendation.setdefault(
            "business_process",
            clean_text(getattr(best_record, "business_process", "")),
        )

        recommendation.setdefault(
            "affected_system",
            clean_text(getattr(best_record, "affected_system", "")),
        )

        recommendation.setdefault(
            "priority",
            clean_text(getattr(best_record, "priority", "")),
        )

        recommendation.setdefault(
            "sla",
            clean_text(getattr(best_record, "sla", "")),
        )

        recommendation.setdefault(
            "escalation_level",
            clean_text(getattr(best_record, "escalation_level", "")),
        )

        recommendation.setdefault(
            "estimated_resolution_time",
            clean_text(getattr(best_record, "estimated_resolution_time", "")),
        )

        # -- SAP transactions referenced by the retrieved evidence ---------
        transactions: list = []
        for record in records:
            transactions.extend(clean_list(getattr(record, "sap_transactions", [])))

        recommendation["sap_transactions"] = clean_list(transactions, max_items=12)

        # =====================================================
        # STEP 8 : Final Field Normalisation
        # =====================================================

        recommendation = normalize_recommendation(recommendation)

        # =====================================================
        # STEP 9 : Confidence Calculation
        # =====================================================

        # same value the relevance gate used
        similarity = top_similarity

        # int(x + 0.5) rather than round(): Python's round() is
        # banker's rounding, so 40.5 -> 40 and 41.5 -> 42, which makes
        # ties at the 40/60/75/90 band boundaries fall inconsistently.
        confidence = int(similarity * 100 + 0.5)

        confidence = max(
            0,
            min(
                confidence,
                100
            )
        )

        recommendation[
            "confidence"
        ] = confidence


        # -------------------------------------------------
        # Confidence Level
        # -------------------------------------------------

        if confidence >= 90:

            recommendation[
                "confidence_level"
            ] = "Excellent"

        elif confidence >= 75:

            recommendation[
                "confidence_level"
            ] = "High"

        elif confidence >= 60:

            recommendation[
                "confidence_level"
            ] = "Moderate"

        elif confidence >= 40:

            recommendation[
                "confidence_level"
            ] = "Fair"

        else:

            recommendation[
                "confidence_level"
            ] = "Low"


        # =====================================================
        # STEP 10 : Prepare Similar Incidents
        # =====================================================

        similar_incidents = []


        for item in results:

            record = item["record"]

            similarity = float(
                item.get(
                    "semantic_similarity",
                    item["similarity"]
                )
            )

            # Keep similarity between 0 and 1
            similarity = max(
                0.0,
                min(
                    similarity,
                    1.0
                )
            )

            similar_incidents.append({

                "issue": record.issue,

                "business_object": (
                    record.business_object
                ),

                "module": record.module,

                "category": record.category,

                "department": (
                    record.responsible_department
                ),

                "resolver_role": (
                    record.resolver_role
                ),

                # hybrid_score drives ranking; semantic_similarity is the
                # pure cosine value that relevance and confidence are judged
                # on. Both are exposed so the evaluation can report either.
                "similarity": round(
                    similarity * 100,
                    2
                ),

                "hybrid_score": round(
                    float(item["similarity"]) * 100,
                    2
                ),

                "semantic_similarity": round(
                    float(
                        item.get(
                            "semantic_similarity",
                            item["similarity"]
                        )
                    ) * 100,
                    2
                )

            })


        # =====================================================
        # STEP 11 : Reasoning
        # =====================================================

        reasoning = f"""
The submitted SAP support ticket was converted into
semantic embeddings using the Sentence Transformer model.

FAISS searched the vector database and retrieved
{len(records)} similar SAP MDG incidents.

The retrieved incidents were supplied to the Llama 3.2
language model using Retrieval-Augmented Generation (RAG).

The recommendation was generated only from the retrieved
SAP knowledge records.

Retrieved incidents were ranked by a hybrid score combining
semantic similarity (weight 0.60) with SAP keyword, business
object and category matching (0.25, 0.10, 0.05).

The confidence score and the relevance threshold are derived
from the semantic similarity alone, not from the hybrid score,
so that keyword matches cannot compensate for a semantically
unrelated ticket.

The minimum SAP MDG relevance threshold was
{self.MIN_RELEVANCE_THRESHOLD * 100:.0f}% semantic similarity.
"""


        recommendation[
            "reasoning"
        ] = reasoning


        # =====================================================
        # STEP 12 : System Metadata
        # =====================================================

        recommendation[
            "retrieval_method"
        ] = (
            "Semantic Search "
            "(Sentence Transformers + FAISS)"
        )


        recommendation[
            "llm"
        ] = "Llama 3.2"


        recommendation[
            "embedding_model"
        ] = "all-MiniLM-L6-v2"


        recommendation[
            "retrieved_records"
        ] = len(records)


        # =====================================================
        # STEP 13 : Final Response Time
        # =====================================================

        response_time = round(
            time.time() - start_time,
            3
        )


        # =====================================================
        # STEP 14 : Final Response
        # =====================================================

        return {

            "version": "1.0.0",

            "generated_at": time.strftime(
                "%Y-%m-%d %H:%M:%S"
            ),

            "ticket": ticket,

            "response_time": response_time,

            "retrieved_records": len(records),

            "status": "success",

            "recommendation": recommendation,

            "similar_incidents": similar_incidents

        }