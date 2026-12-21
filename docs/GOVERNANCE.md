# Governed decisions: reference implementation

AgentHub can now record proposed tool decisions without executing tools or calling AI providers. This is a local reference implementation for developers who want to learn and prototype fail-closed agent control.

## Run locally

Install the existing development requirements, then configure environment variables in your shell (PowerShell uses $env:NAME). Use synthetic data only.

```bash
export AGENTHUB_POLICY='{"lookup":"allow","publish":"review","delete":"deny"}'
export API_TOKEN='replace-with-a-random-local-token'
export AGENTHUB_REVIEW_TOKEN='replace-with-a-different-random-local-token'
uvicorn main:app --host 127.0.0.1 --port 8000
```

1. POST /api/governance/proposals with X-API-Token and JSON {"request_id":"demo-1","tool":"publish","arguments":{"document_id":"example"}}.
2. Observe status review_required. Copy receipt_hash.
3. POST /api/governance/proposals/demo-1/review with both X-API-Token and X-Review-Token and JSON {"verdict":"approved","proposal_hash":"<receipt_hash>"}.
4. GET /api/governance/proposals/demo-1 to inspect both events.
5. GET /api/governance/verify?expected_head=<latest_receipt_hash> to verify the current exact head. Save a trusted head outside the database if you need independent comparison.

Use a fresh request_id for a new decision. Identical retries return the latest original receipt even after policy changes. A reused ID with changed input is rejected. Review requires the original proposal hash and can only resolve pending proposals. Unknown tools are denied.

## Design

```mermaid
flowchart LR
 A[Proposed action] --> P[Explicit policy]
 P --> D[Denied]
 P --> M[Permitted decision]
 P --> R[Operator review]
 R --> O[Approved or rejected decision]
 D --> L[SQLite receipt chain]
 M --> L
 O --> L
 R --> L
 L --> V[Independent head comparison]
```

The engine commits receipts and decisions atomically, uses an ordered SHA-256 chain and stores canonical argument hashes rather than raw arguments. It records a policy fingerprint; keep the corresponding policy externally if historical reconstruction is needed. This does not provide confidentiality for low-entropy inputs; never pass secrets. Local Python clients can import Ledger from agenthub_governance without an HTTP service.

## Limits and threat model

These are advisory decision receipts, **not** authorization tokens, executable capabilities or an autonomous agent. No tool is run, no action is sent externally, and no guarantee is made about the safety of a proposed action. Decisions do not expire or reflect later policy changes; a real enforcement gateway must re-evaluate current policy and bind the exact action before execution. Shared credentials are not individual identity or separation of duties. Use only a trusted local environment. Hash chains are not signatures: a database administrator can rewrite or truncate an unanchored chain. An expected head verifies the current exact snapshot, not an arbitrary earlier checkpoint. Multi-tenancy, retention, request-size limits at the transport, key rotation, authenticated per-user roles, independent anchoring and external execution are outside this increment. See SECURITY.md.

## Test

```bash
python -m unittest discover -s tests -p 'test_governance.py' -v
```
