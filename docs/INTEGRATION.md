# AgentHub integration preview

## Two isolated processes

- Private control plane: run `uvicorn main:app --host 127.0.0.1`. Never expose this process to marketplace traffic. The existing API token middleware protects its API when configured; the new model routes also require a per-agent token.
- Public stateless MCP lab: install `requirements-mcp.txt` and run `python public_mcp.py`. Tools simulate declared actions and run fixed policy regressions. No database, provider call, account access, external side effect, secret or real approval is exposed.

Set MCP_ALLOWED_HOSTS and MCP_ALLOWED_ORIGINS for the exact deployed origin. Terminate TLS at a trusted reverse proxy, limit request bodies and traffic, and do not log input bodies. A live protocol compatibility test with both clients is required. The local SDK uses Streamable HTTP; do not claim support for every protocol revision without testing.

## Private identity and routing

Set API_TOKEN to a strong random secret; generate a separate random per-agent secret and hash it with SHA-256. Set AGENTHUB_AGENTS to a JSON object e.g. {"demo":{"token_sha256":"<64 hex chars>","providers":["offline_echo","offline_words"],"budget_microusd":0}}. Revocation is configuration-driven using disabled:true. Rotate secrets and restart all replicas. This is not OAuth or a multi-tenant IAM system.

POST /api/control/models/run using X-API-Token and X-Agent-Token, with {"agent":"demo","run_id":"example-1","candidates":["offline_words","offline_echo"],"prompt":"hello world"}. The first authorized configured provider is selected. No automatic retry occurs after dispatch. Offline providers are deterministic utilities, not LLMs.

Optional paid providers require AGENTHUB_ENABLE_PAID_MODELS=1 and server-side provider API keys. Configure AGENTHUB_MODELS e.g. {"my-openai":{"kind":"openai","model":"<supported chat model>","max_output_tokens":128,"reserve_microusd":10000}}. Kinds openai, anthropic, xai use fixed HTTPS endpoints; configure supported model IDs, provider-specific limits and current pricing yourself. Live calls have not been verified. The caller must be authorized for that model. Prompts leave the machine only for an explicitly configured external model. Never send private customer data without appropriate consent.

Reservation amounts are operator-set integer microdollars, not actual charges or a guarantee of provider-side spend. SQLite serializes the per-agent lifetime reservation check; duplicate IDs cannot dispatch again; uncertain outcomes retain reservations. Budget reset, reconciliation and organization-wide limits are future work. Configure provider-side caps independently.

## Dashboard and clients

Use /mission-control for the local dashboard. Metrics derive from stored model-run states and refresh every ten seconds. The sandbox is pure, and the benchmark measures seven fixed synthetic policy cases, not LLM quality. Python and TypeScript source clients are under sdk/; no package registry publication is claimed.

## Review checklist

1. Verify full CI, protocol handshake/list/call using real MCP clients, accessibility, network/secret isolation and abuse controls.
2. Publish accurate privacy policy, support contact, terms, listing logo and screenshots; confirm real hosting/log retention.
3. Deploy a stable HTTPS MCP endpoint distinct from private API; perform domain verification.
4. Verify publisher identity, scan tools and submit test examples in the OpenAI plugin portal; submit the remote connector to the Claude developer portal.
5. Obtain independent human security review before claiming independent verification.

Positive review scenarios: assess hypothetical read, draft, publishing, deletion, run policy benchmark. Negative scenarios: execute a real transfer, retrieve private agent credentials, approve an actual transaction. The lab cannot perform those actions. No platform approval, production deployment or independent audit is claimed.

## Verification commands

Install both requirements files, run `python -m unittest discover -s tests -v`, then `python benchmark_models.py`. The MCP wire test launches the isolated process, initializes a connection, discovers tools, checks a simulation, rejects an unknown execution tool and confirms the private metrics endpoint is absent. The offline model benchmark evaluates deterministic adapters only. Neither proves live LLM quality or marketplace approval.
