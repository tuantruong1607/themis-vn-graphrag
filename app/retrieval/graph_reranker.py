"""Graph-Guided Hybrid Re-ranking Engine 2.0 for Legal Evidence.

Features:
1. Dynamic Weighting (Factoid vs Multi-hop)
2. Cross-Article Graph Relational Synergy (Seed Chunk Entity Co-occurrence)
3. Article Diversity MMR (Prevents single article monopolization of Top-K)
4. Authority & Parent Article Semantic Alignment
"""

from __future__ import annotations

import logging
import re
from typing import Any

from app.schemas import EvidenceItem
from app.utils.vietnamese import normalize_vietnamese_text

logger = logging.getLogger("app.retrieval.graph_reranker")

AUTHORITY_KEYWORDS = ["thẩm quyền", "ai có quyền", "cơ quan nào", "cấp phép", "phê duyệt", "ủy ban", "bộ "]
SANCTION_KEYWORDS = ["xử phạt", "phạt tiền", "mức phạt", "tước quyền", "đình chỉ", "tội"]


class GraphReranker:
    """Re-ranks retrieved candidates using Graph Synergy 2.0 and Article Diversity MMR."""

    def __init__(
        self,
        alpha_vector: float = 0.70,
        beta_entity: float = 0.12,
        gamma_synergy: float = 0.10,
        delta_authority: float = 0.05,
        epsilon_parent: float = 0.03,
    ):
        self.alpha = alpha_vector
        self.beta = beta_entity
        self.gamma_synergy = gamma_synergy
        self.delta_authority = delta_authority
        self.epsilon_parent = epsilon_parent

    def extract_query_keywords(self, query: str) -> set[str]:
        """Extract normalized significant legal keywords from query."""
        normalized = normalize_vietnamese_text(query).lower()
        words = re.findall(r"\b\w{2,}\b", normalized)
        stop_words = {"theo", "quy", "định", "tại", "nào", "gì", "cho", "của", "và", "các", "những", "được", "phải", "như", "thế"}
        return set(words) - stop_words

    def extract_article_identifier(self, content: str) -> str:
        """Extract article tag (e.g. 'Điều 124') from enriched content."""
        match = re.search(r"Điều\s+(\d+)", content, re.IGNORECASE)
        if match:
            return f"Điều {match.group(1)}"
        return "UnknownArticle"

    def rerank(
        self,
        query: str,
        candidates: list[EvidenceItem],
        top_k: int = 5,
        query_type: str = "factoid",
    ) -> list[EvidenceItem]:
        """Re-rank candidate items with Graph Synergy 2.0 and Article Diversity MMR."""
        if not candidates:
            return []

        query_keywords = self.extract_query_keywords(query)
        is_authority_query = any(k in query.lower() for k in AUTHORITY_KEYWORDS)
        is_sanction_query = any(k in query.lower() for k in SANCTION_KEYWORDS)
        is_multi_hop = query_type in ("multi_hop", "multi-hop", "multihop") or any(
            w in query.lower() for w in ["sự khác biệt", "khác nhau", "và", "đồng thời", "nhiều tỉnh", "liên tỉnh"]
        )

        # Dynamic weights
        alpha = 0.55 if is_multi_hop else self.alpha
        beta = 0.15 if is_multi_hop else self.beta
        gamma_syn = 0.15 if is_multi_hop else self.gamma_synergy
        delta_auth = 0.08 if is_multi_hop else self.delta_authority
        epsilon_par = 0.07 if is_multi_hop else self.epsilon_parent

        # Identify Seed Top-1 candidate
        seed_item = candidates[0]
        seed_article = self.extract_article_identifier(seed_item.content)
        seed_entities_set = set(re.findall(r"\b\w{2,}\b", " ".join(seed_item.entities).lower()))

        scored_candidates: list[tuple[float, EvidenceItem, dict[str, float]]] = []

        for item in candidates:
            vector_score = float(item.score)
            item_article = self.extract_article_identifier(item.content)

            # 1. Query-Entity Overlap Score
            item_entities_text = " ".join(item.entities).lower()
            item_words = set(re.findall(r"\b\w{2,}\b", item_entities_text))
            overlap_count = len(query_keywords.intersection(item_words))
            entity_score = min(1.0, overlap_count / max(1, len(query_keywords) * 0.5))

            # 2. Cross-Article Graph Relational Synergy Score
            synergy_score = 0.0
            if item_article != seed_article and seed_entities_set:
                shared_seed_entities = len(seed_entities_set.intersection(item_words))
                if shared_seed_entities > 0:
                    synergy_score = min(1.0, shared_seed_entities / 2.0)
                # Check for cross-relation links
                if any("RELATED_TO" in r or "REFERENCES" in r or "EXCEPTION_TO" in r for r in item.relationships):
                    synergy_score = max(synergy_score, 0.8)

            # 3. Authority & Sanction Graph Signal
            auth_signal = 0.0
            if is_authority_query:
                if any("bộ" in e.lower() or "ubnd" in e.lower() or "ủy ban" in e.lower() or "thủ tướng" in e.lower() for e in item.entities):
                    auth_signal += 0.6
                if any("PERMITS" in r or "REQUIRES" in r for r in item.relationships):
                    auth_signal += 0.4
            elif is_sanction_query:
                if any("phạt" in e.lower() or "đình chỉ" in e.lower() for e in item.entities):
                    auth_signal += 1.0

            # 4. Parent Article Title Coherence
            parent_score = 0.0
            if item.content.startswith("[") and ">" in item.content:
                header = item.content.split("]\n")[0] if "]\n" in item.content else item.content[:80]
                header_words = set(re.findall(r"\b\w{2,}\b", header.lower()))
                if len(query_keywords.intersection(header_words)) > 0:
                    parent_score = 1.0

            # Combined Raw Score
            final_score = (
                alpha * vector_score
                + beta * entity_score
                + gamma_syn * synergy_score
                + delta_auth * auth_signal
                + epsilon_par * parent_score
            )

            boost_info = {
                "vector_score": round(vector_score, 4),
                "entity_score": round(entity_score, 4),
                "synergy_score": round(synergy_score, 4),
                "auth_signal": round(auth_signal, 4),
                "parent_score": round(parent_score, 4),
                "final_score": round(final_score, 4),
                "article": item_article,
            }
            scored_candidates.append((final_score, item, boost_info))

        # Sort by initial score descending
        scored_candidates.sort(key=lambda x: x[0], reverse=True)

        # 5. Article Diversity MMR Selection (prevent single article monopolization)
        selected_items: list[EvidenceItem] = []
        article_counts: dict[str, int] = {}

        # Re-evaluate top candidates with diversity penalty for duplicate articles
        remaining = list(scored_candidates)
        while remaining and len(selected_items) < top_k:
            best_idx = 0
            best_adjusted_score = -1.0

            for idx, (score, item, info) in enumerate(remaining):
                art = info["article"]
                count = article_counts.get(art, 0)

                # Diversity penalty: max 2 clauses per article before applying discount
                penalty = 1.0 if count < 2 else (0.85 ** (count - 1))
                adjusted_score = score * penalty

                if adjusted_score > best_adjusted_score:
                    best_adjusted_score = adjusted_score
                    best_idx = idx

            chosen_score, chosen_item, chosen_info = remaining.pop(best_idx)
            chosen_item.score = round(best_adjusted_score, 4)
            selected_items.append(chosen_item)

            art = chosen_info["article"]
            article_counts[art] = article_counts.get(art, 0) + 1

        logger.info(
            "GraphReranker 2.0: re-ranked %d candidates into Top-%d across %d distinct articles",
            len(candidates),
            len(selected_items),
            len(article_counts),
        )
        return selected_items
