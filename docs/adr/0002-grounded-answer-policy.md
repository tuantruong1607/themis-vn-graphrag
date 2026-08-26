# ADR 0002: Require retrieved-evidence citations and safe abstention

- Status: Accepted
- Date: 2026-08-25

## Context

Legal questions are high-risk when unsupported answers are presented with unwarranted confidence.

## Decision

Generate only from retrieved evidence, validate every cited evidence ID against the actual retrieval set, and abstain whenever evidence is absent, weak, or invalidly cited. Always display a non-professional-legal-advice disclaimer.

## Consequences

- Some apparently answerable questions will receive a refusal, which is preferable to invented support.
- Citation validity and abstention accuracy become release metrics.
- The product cannot claim comprehensive legal coverage.
