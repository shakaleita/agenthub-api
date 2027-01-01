# AgentHub API


![AgentHub API — documented workflow diagram](docs/portfolio-cover.svg)


[العربية](README.ar.md) · English edition

<!-- DS9-discovery -->
**Rule-based automation API in Python and FastAPI — source code and local demo.**

Deterministic rules engine, agent execution history and audit trail; no paid AI service required. Explore the documented setup, workflow and scope before adapting it; local portfolio MVP, not a hosted production service.
<!-- /DS9-discovery -->

<!-- DS9-visitor-intro -->
**Automation you can explain, replay and inspect.**

Configure keyword rules, execute sample input and inspect the recorded decision. No generative model or paid AI API is needed for the rules engine.

[Explore the demo instructions](#local-development) · [Source ZIP](https://github.com/shakaleita/agenthub-api/archive/refs/heads/main.zip) · [DS9 engineering portfolio](https://github.com/shakaleita)

**Start with synthetic data on your own machine.** Read the setup and security limitations below before running or adapting the software. If the project is useful, star the repository and share a reproducible suggestion for improvement.
<!-- /DS9-visitor-intro -->


**Automation / Rules Engine** · Python · FastAPI · SQLite · Portfolio case study

> A deterministic, configurable rules-based agent execution API with audit history, without paid AI services.

### At a glance

| | |
| --- | --- |
| **Core workflow** | Configure rules → execute input → inspect audit log |
| **Highlights** | Deterministic ordered keyword rule evaluation and execution history |
| **Persistence** | Local SQLite database |
| **Maturity** | Functional portfolio MVP — not production hardened |


## Engineering edition: measurable behaviour

- **Live read-only reporting:** `GET /api/insights` derives aggregates from stored business data (not hard-coded numbers).
- **Review path:** [Five-minute walkthrough](docs/DEMO.md) · [API reference](docs/API.md) · [Engineering decisions](docs/ENGINEERING.md).
- **License:** MIT. **Operational maturity:** local educational MVP, not an internet-facing production service.
- **Container:** `docker compose up --build` binds the demo to `127.0.0.1` and stores its SQLite file in a persistent named volume.

## Product capabilities

- Create rule-based agents using keyword → response rules
- Run an agent against input text
- Fallback replies and match reporting
- Persist and inspect execution history

## Architecture

```mermaid
flowchart LR
  UI[Responsive web UI] --> API[Domain-specific routes]
  API --> VAL[Validation & workflows]
  VAL --> DB[Relational database]
```

### Design decisions

- **Domain-specific modelling:** the entities and routes reflect a real automation / rules engine workflow rather than generic records.
- **Portable setup:** the application can be run locally with documented tooling; no paid external API keys are required.
- **Explicit boundaries:** this is a demonstrable MVP. Auth, tenancy, logging, scalability and operational security need additional engineering before production use.

## Local development

```bash
python -m venv .venv
# Activate the environment, then:
pip install -r requirements.txt
uvicorn main:app --reload
```
Open http://localhost:8000 for the demo, or http://localhost:8000/docs for API documentation.

Rules are case-insensitive substring matches, evaluated in their configured order. This is **not** a language model or autonomous AI agent.

## Tests

```bash
python -m pip install -r requirements-dev.txt
python -m unittest discover -s tests -v
```

The GitHub Actions workflow runs integration tests of real API behaviour. These tests cover representative workflows and validations; they do not imply comprehensive security or load testing.

## API and UX

The project provides a browser-based demo and REST API documentation at `/docs`. See the application source for concrete endpoints. No hosted demo is claimed.

## Roadmap

- Rule versioning; scoped API keys.
- Authentication, authorisation, secure secrets management, and deployment configuration.
- Database migrations and backups where not already available, along with comprehensive accessibility and end-to-end testing.

## Security and scope

Local demonstration only; do not deploy publicly with real customer data as-is. The `.env.example` documents configuration; do not commit `.env`, credential files, database files, or third-party API keys. See [SECURITY.md](SECURITY.md).

## Project maintenance

- [CONTRIBUTING.md](CONTRIBUTING.md) — development conventions and review expectations
- [.github/workflows/checks.yml](.github/workflows/checks.yml) — automated checks
- [CHANGELOG.md](CHANGELOG.md) — release notes


## SQLite recovery lab

The repository includes a standalone Python 3 utility for verifying an existing SQLite database and creating a separate verified copy.

```bash
python tools/sqlite_recovery.py verify /path/to/database.sqlite
python tools/sqlite_recovery.py snapshot /path/to/database.sqlite /path/to/new-backup.sqlite
python tools/sqlite_recovery.py self-test
```

Snapshot destinations must support hard links (for example, NTFS or ext4). The tool flushes a verified staging file before publishing the new filename. If publication fails, use a compatible local volume and retry with a fresh name.

**Stop the application and all database writers first.** Use a trusted, local, ordinary SQLite file; the tool refuses WAL, SHM and rollback-journal sidecars. Never delete those files manually to make a check pass. The destination must be a new filename in an existing directory. Keep copies private: they may include credentials, sessions and other data. The utility checks SQLite structure, declared foreign keys and the copied file's SHA-256. It does not establish application-level recoverability, encrypt data or replace a database-specific restore drill. If a copy fails, do not use its partial output. For MySQL or another database engine use its supported backup tools instead. [Recovery CI](.github/workflows/sqlite-recovery.yml).

