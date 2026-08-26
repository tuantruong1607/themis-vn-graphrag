# ADR 0001: Use Neo4j GraphRAG with a narrow Phase 1 schema

- Status: Accepted
- Date: 2026-08-25

## Context

The project needs a demonstrable Vietnamese legal QA system while keeping extraction quality, cost, and delivery risk manageable.

## Decision

Use Neo4j with the official `neo4j-graphrag` Python package. In Phase 1, model only `Chunk`, `LegalEntity`, `LegalAction`, and `Condition`, with the constrained relationships documented in `graph-schema.md`. Use stable evidence IDs as citations.

## Consequences

- The graph is easier to inspect, index, and evaluate.
- Article and law-document metadata is unavailable until a source-aware corpus is added in Phase 2.
- Unknown relations are omitted, favoring precision over a misleadingly dense graph.
