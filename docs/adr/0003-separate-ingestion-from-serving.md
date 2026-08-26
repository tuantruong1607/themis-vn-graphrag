# ADR 0003: Separate ingestion from online serving

- Status: Accepted
- Date: 2026-08-25

## Context

Graph extraction can be slow, costly, and mutating. Public serving must stay responsive and must not modify the graph in response to user input.

## Decision

Run ingestion and index creation as administrative commands/jobs with write-scoped credentials. Run the public Chainlit service with read-only query credentials and no automatic ingestion on startup.

## Consequences

- Deployments are quicker and safer.
- Operations must explicitly schedule ingestion and verify its manifests.
- A separate write credential and operational runbook are required.
