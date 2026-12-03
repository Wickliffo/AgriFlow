<!-- Batch 1 — focused portfolio scope decision -->
# ADR 0001: Focused Portfolio Scope

- **Status:** Accepted
- **Date:** 2026-12-02

## Context

AgriFlow is intended to demonstrate cloud engineering, backend, reliability, and operational skills. A broad production-style roadmap could become difficult to finish and difficult for a reviewer to verify.

## Decision

AgriFlow will be implemented in three levels. Level 1 is a complete local MVP and is the minimum portfolio deliverable. Level 2 adds a selective AWS deployment. Level 3 adds advanced CI/CD, reliability, performance, cost, and presentation evidence only after the core system is complete.

The system will use FastAPI, PostgreSQL, Docker, Terraform, and AWS services. The local queue and simulated payment provider come first. No dedicated frontend, machine learning, Kubernetes, real financial transactions, or unnecessary service separation will be introduced.

## Consequences

The project has a smaller, verifiable core and can remain runnable without AWS resources. Cloud deployment demonstrates infrastructure skills without making the local financial workflow depend on external credentials. Some production features are intentionally deferred and must be documented rather than implied.
