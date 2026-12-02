"""
Semantic Retriever

Hybrid retrieval using:

1. Sentence Transformers
2. FAISS semantic similarity
3. SAP technical keyword matching
4. Business-object matching
5. Transaction matching
6. Hybrid re-ranking
"""

import logging
import re

import numpy as np

from sentence_transformers import SentenceTransformer

from app.core.logger import get_logger
from app.repositories.embedding_repository import EmbeddingRepository
from app.retriever.faiss_index import FaissIndex

logger = get_logger("retriever")


class SemanticRetriever:
    """
    Performs hybrid semantic retrieval for SAP MDG incidents.

    Semantic similarity is combined with exact SAP technical
    term matching to improve retrieval of technically specific
    incidents such as SMQ1, SM59, DRFOUT and RFC issues.
    """

    def __init__(self):

        logger.info("Loading Sentence Transformer model...")

        self.model = SentenceTransformer(
            "all-MiniLM-L6-v2"
        )

        logger.info("Loading knowledge records...")

        self.records = EmbeddingRepository.load_records()

        logger.info(
            "Loaded %d knowledge records.", len(self.records)
        )

        logger.info("Loading FAISS index...")

        self.faiss = FaissIndex()

        self.faiss.load()

        # The FAISS index and the knowledge file must describe the same
        # records; otherwise every lookup silently returns the wrong record
        # or raises IndexError. Fail loudly at startup instead.
        if self.faiss.index.ntotal != len(self.records):
            raise RuntimeError(
                "FAISS index is out of sync with the knowledge base: "
                f"{self.faiss.index.ntotal} vectors vs "
                f"{len(self.records)} records. "
                "Run 'python main.py' to rebuild the index."
            )

        logger.info("FAISS index loaded.")

    # =====================================================
    # TEXT NORMALIZATION
    # =====================================================

    @staticmethod
    def normalize_text(text):
        """
        Normalize text for reliable keyword matching.
        """

        if text is None:
            return ""

        text = str(text).lower()

        text = re.sub(
            r"[^a-z0-9]+",
            " ",
            text
        )

        return text.strip()

    # =====================================================
    # EXTRACT SAP TECHNICAL TERMS
    # =====================================================

    @staticmethod
    def extract_technical_terms(query):
        """
        Extract important SAP technical terms from
        the submitted ticket.
        """

        query_lower = query.lower()

        known_terms = [
            "smq1",
            "smq2",
            "sm59",
            "drfout",
            "drf",
            "rfc",
            "slg1",
            "replication",
            "outbound",
            "inbound",
            "queue",
            "workflow",
            "change request",
            "activation",
            "validation",
            "timeout",
            "connection",
            "configuration",
            "business partner",
            "customer",
            "vendor",
            "material"
        ]

        found_terms = []

        for term in known_terms:

            if term in query_lower:

                found_terms.append(term)

        return found_terms

    # =====================================================
    # RECORD TEXT
    # =====================================================

    @staticmethod
    def build_record_text(record):
        """
        Combine important knowledge-record fields into
        searchable text.
        """

        fields = [

            getattr(
                record,
                "issue",
                ""
            ),

            getattr(
                record,
                "module",
                ""
            ),

            getattr(
                record,
                "business_object",
                ""
            ),

            getattr(
                record,
                "category",
                ""
            ),

            getattr(
                record,
                "business_process",
                ""
            ),

            getattr(
                record,
                "possible_root_causes",
                ""
            ),

            getattr(
                record,
                "diagnostic_steps",
                ""
            ),

            getattr(
                record,
                "recommended_resolution",
                ""
            ),

            getattr(
                record,
                "responsible_department",
                ""
            ),

            getattr(
                record,
                "support_team",
                ""
            ),

            getattr(
                record,
                "resolver_role",
                ""
            ),

            getattr(
                record,
                "sap_transactions",
                ""
            ),

            getattr(
                record,
                "keywords",
                ""
            )

        ]

        text_parts = []

        for field in fields:

            if isinstance(field, list):

                text_parts.extend(
                    str(item)
                    for item in field
                )

            else:

                text_parts.append(
                    str(field)
                )

        return " ".join(
            text_parts
        )

    # =====================================================
    # TECHNICAL MATCH SCORE
    # =====================================================

    def calculate_keyword_score(
        self,
        query,
        record
    ):
        """
        Calculate exact technical-term overlap.

        Stronger weight is given to SAP transaction codes
        and technical terms.
        """

        query_terms = self.extract_technical_terms(
            query
        )

        if not query_terms:
            return 0.0

        record_text = self.normalize_text(
            self.build_record_text(record)
        )

        matched = 0

        for term in query_terms:

            normalized_term = self.normalize_text(
                term
            )

            if normalized_term in record_text:

                matched += 1

        return matched / len(
            query_terms
        )

    # =====================================================
    # BUSINESS OBJECT MATCH
    # =====================================================

    def calculate_business_object_score(
        self,
        query,
        record
    ):
        """
        Check whether the ticket and record refer to
        the same SAP business object.
        """

        query_lower = query.lower()

        business_objects = [
            "business partner",
            "customer",
            "vendor",
            "material",
            "master data"
        ]

        record_object = self.normalize_text(
            getattr(
                record,
                "business_object",
                ""
            )
        )

        if not record_object:
            return 0.0

        for obj in business_objects:

            if (
                obj in query_lower
                and obj in record_object
            ):

                return 1.0

        return 0.0

    # =====================================================
    # CATEGORY / PROCESS MATCH
    # =====================================================

    def calculate_category_score(
        self,
        query,
        record
    ):
        """
        Give additional weight when the ticket contains
        concepts matching the record category/process.
        """

        query_text = self.normalize_text(
            query
        )

        category = self.normalize_text(
            getattr(
                record,
                "category",
                ""
            )
        )

        process = self.normalize_text(
            getattr(
                record,
                "business_process",
                ""
            )
        )

        score = 0.0

        if category:

            category_words = category.split()

            if any(
                word in query_text
                for word in category_words
                if len(word) > 2
            ):

                score += 0.5

        if process:

            process_words = process.split()

            if any(
                word in query_text
                for word in process_words
                if len(word) > 2
            ):

                score += 0.5

        return min(
            score,
            1.0
        )

    # =====================================================
    # DE-DUPLICATION KEY
    # =====================================================

    @staticmethod
    def incident_key(record):
        """
        Identify records that carry the same knowledge.

        The key is the record's CONTENT (issue, root causes, diagnostic
        steps, resolutions), not its title and labels alone. The knowledge
        base holds many records that share a title such as "Customer
        replication failed." but describe different causes and fixes;
        keying on the title collapsed the 55 records to 16 and hid the rest
        from both retrieval and the LLM. Only records whose content is
        identical are now treated as duplicates.
        """

        def norm(value):
            if isinstance(value, (list, tuple)):
                return tuple(
                    str(item).strip().lower() for item in value
                )
            return str(value or "").strip().lower()

        return (
            norm(getattr(record, "issue", "")),
            norm(getattr(record, "possible_root_causes", [])),
            norm(getattr(record, "diagnostic_steps", [])),
            norm(getattr(record, "recommended_resolution", [])),
        )

    # =====================================================
    # HYBRID SEARCH
    # =====================================================

    def search(
        self,
        query: str,
        top_k: int = 5
    ):
        """
        Perform hybrid retrieval.

        FAISS retrieves a wider candidate pool first.
        Candidates are then re-ranked using:

        Semantic similarity
        +
        Technical term matching
        +
        Business-object matching
        +
        Category/process matching
        """

        if not query or not query.strip():

            return []

        # -------------------------------------------------
        # STEP 1
        # Generate normalized query embedding
        # -------------------------------------------------

        query_embedding = self.model.encode(
            [query],
            convert_to_numpy=True,
            normalize_embeddings=True
        )

        query_embedding = np.asarray(
            query_embedding,
            dtype=np.float32
        )

        # -------------------------------------------------
        # STEP 2
        # Retrieve wider FAISS candidate pool
        # -------------------------------------------------

        # The knowledge base contains near-duplicate incidents that collapse
        # during de-duplication below. A pool of top_k*5 could therefore
        # yield fewer than top_k unique records. Search the whole index when
        # it is small enough (55 records here), which costs nothing for a
        # flat FAISS index and guarantees top_k unique results whenever the
        # base contains that many distinct incidents.
        candidate_k = min(
            max(top_k * 10, 40),
            len(self.records)
        )

        similarities, indices = (
            self.faiss.index.search(
                query_embedding,
                candidate_k
            )
        )

        candidates = []

        # -------------------------------------------------
        # STEP 3
        # Build hybrid score
        # -------------------------------------------------

        for similarity, index in zip(
            similarities[0],
            indices[0]
        ):

            if index == -1:
                continue

            record = self.records[index]

            semantic_score = float(
                similarity
            )

            semantic_score = max(
                0.0,
                min(
                    semantic_score,
                    1.0
                )
            )

            keyword_score = (
                self.calculate_keyword_score(
                    query,
                    record
                )
            )

            business_object_score = (
                self.calculate_business_object_score(
                    query,
                    record
                )
            )

            category_score = (
                self.calculate_category_score(
                    query,
                    record
                )
            )

            # -------------------------------------------------
            # HYBRID WEIGHTING
            # -------------------------------------------------

            hybrid_score = (

                0.60 * semantic_score

                + 0.25 * keyword_score

                + 0.10 * business_object_score

                + 0.05 * category_score

            )

            hybrid_score = max(
                0.0,
                min(
                    hybrid_score,
                    1.0
                )
            )

            candidates.append({

                "similarity": round(
                    hybrid_score,
                    4
                ),

                "semantic_similarity": round(
                    semantic_score,
                    4
                ),

                "keyword_score": round(
                    keyword_score,
                    4
                ),

                "business_object_score": round(
                    business_object_score,
                    4
                ),

                "category_score": round(
                    category_score,
                    4
                ),

                "record": record

            })

        # -------------------------------------------------
        # STEP 4
        # Sort by hybrid score
        # -------------------------------------------------

        candidates.sort(
            key=lambda item: item["similarity"],
            reverse=True
        )

        # -------------------------------------------------
        # STEP 5
        # Return Top-K
        # -------------------------------------------------
        # STEP 5
        # Remove duplicate incidents
        #
        # De-duplication runs over the FULL candidate pool before the
        # top_k cut, so collapsing near-duplicates can no longer reduce
        # the number of records returned.
        # -------------------------------------------------

        unique_candidates = []

        seen_incidents = set()

        for candidate in candidates:

            incident_key = self.incident_key(candidate["record"])

            if incident_key in seen_incidents:
                continue

            seen_incidents.add(
                incident_key
            )

            unique_candidates.append(
                candidate
            )

            if len(unique_candidates) >= top_k:
                break


        # -------------------------------------------------
        # STEP 6
        # Return Top-K UNIQUE incidents
        # -------------------------------------------------

        results = unique_candidates

        # -------------------------------------------------
        # DEBUG INFORMATION
        #
        # DEBUG level only: printing this on every request pollutes the
        # server log during evaluation runs and writes ticket text to
        # stdout. Enable with MDG_LOG_LEVEL=DEBUG.
        # -------------------------------------------------

        if logger.isEnabledFor(logging.DEBUG):

            logger.debug(
                "hybrid retrieval | terms=%s | query=%r",
                self.extract_technical_terms(query),
                query[:120],
            )

            for rank, result in enumerate(results, start=1):

                logger.debug(
                    "  #%d hybrid=%.4f semantic=%.4f keyword=%.4f "
                    "object=%.4f category=%.4f | %s",
                    rank,
                    result["similarity"],
                    result["semantic_similarity"],
                    result["keyword_score"],
                    result["business_object_score"],
                    result["category_score"],
                    getattr(result["record"], "issue", "")[:70],
                )

        return results