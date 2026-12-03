# Adobe Experience Platform Agent-to-Agent Gateway
## Enterprise Multi-Agent Interoperability, Delegation, Trust and Governance Control Plane

## Goal

Large enterprises will not have one agent framework. They will have Adobe agents plus agents/runtimes from multiple ecosystems. Direct N×N integration creates duplicated authentication, policy, trust, audit and protocol logic.

```text
Claude / Anthropic Agents ─┐
Microsoft Agents ──────────┤
OpenAI Agents ─────────────┤
Google Agents ─────────────┤
AWS Agents ────────────────┼──> Agent Interop Gateway
NVIDIA Agents ─────────────┘           |
                                      +-- identity
                                      +-- discovery
                                      +-- A2A routing
                                      +-- MCP facade
                                      +-- skill registry
                                      +-- delegation
                                      +-- policy
                                      +-- trust
                                      +-- rate limits
                                      +-- idempotency
                                      +-- audit
                                             |
                             +---------------+---------------+
                             |               |               |
                         Audience         Journey         Content
                          Agent            Agent            Agent
```

The gateway converts a mesh problem into a governed hub:

```text
N agents x N agents   ->   N agents x one control plane
```

## Principal-level design principle

**Interoperability is not merely protocol translation.**

A production gateway must answer:

- who is the calling agent/workload?
- which enterprise tenant does it represent?
- which target agent is trusted?
- which skill may be delegated?
- what is the exact delegation scope?
- is human approval required?
- how is replay prevented?
- how is a duplicate task deduplicated?
- what happens if the target executes but the response is lost?
- how is every delegation audited?
- how are different protocol versions negotiated?

## What is implemented

Executable code includes:

- FastAPI gateway;
- tenant-aware agent registry;
- skill registry;
- provider metadata;
- trust levels;
- discovery API;
- delegation API;
- MCP facade (`initialize`, `tools/list`);
- deterministic policy engine;
- read/write/high-risk classification;
- Redis rate limiting;
- durable PostgreSQL task ledger;
- canonical action hashing;
- idempotency;
- audit events;
- target-agent HTTP adapter;
- Docker Compose;
- tests;
- runbook.

## Repository

```text
app/
  main.py         bootstrap + demo registry seed
  api.py          discovery/delegation REST API
  mcp.py          MCP facade
  service.py      delegation pipeline
  registry.py     agent/skill discovery
  adapters.py     downstream protocol adapter boundary
  policy.py       deterministic authorization/risk
  security.py     identity boundary + canonical hashing
  rate_limit.py   Redis quotas
  models.py       durable registry/tasks/audit
  db.py           async SQL persistence
  config.py       environment configuration
docs/
  ARCHITECTURE.md
  RUNBOOK.md
tests/
Dockerfile
docker-compose.yml
```

## Core data model

### Agent
Represents a registered downstream agent:
`tenant, name, provider, endpoint, trust_level, enabled, metadata`.

### Skill
A capability offered by an agent:
`name, description, input_schema, risk, version`.

### Delegation
Models an explicit caller→target→skill authorization scope. The schema is included so a production authorization service can issue bounded delegation grants.

### Task
Durable logical invocation:
`caller_agent, target_agent, skill, idempotency_key, request_hash, status, request, response`.

### Audit
Records security-relevant lifecycle events.

## Request path

```text
caller
  |
  v
authenticate workload
  |
  v
derive tenant
  |
  v
rate limit
  |
  v
resolve target + skill
  |
  v
trust/policy evaluation
  |
  +----> DENY
  |
  +----> PENDING_APPROVAL
  |
  v
idempotency reservation
  |
  v
persist task
  |
  v
protocol adapter
  |
  v
target agent
  |
  v
persist result + audit
```

## Agent discovery

```bash
GET /v1/agents
```

The registry is tenant-scoped. An enterprise agent should discover only capabilities that policy permits it to see.

A mature registry should store:
- provider;
- agent card/metadata;
- protocol + version;
- endpoint;
- supported auth;
- skills;
- JSON schemas;
- risk;
- trust;
- data classifications;
- residency;
- owner;
- health;
- deprecation state.

## Skill discovery

Skills are capabilities, not unrestricted remote code execution.

Examples:
```text
audience.analyze
journey.simulate
content.generate_draft
analytics.run_report
```

High-risk examples:
```text
journey.activate
audience.export
content.publish
```

These should receive stronger policy.

## Identity

Local reference:
```text
x-agent-id
x-tenant-id
x-a2a-secret
```

This is intentionally easy to run, not a production identity design.

Production:
```text
Enterprise IdP / workload identity
             |
         OIDC/JWT
             |
      API Gateway / mTLS
             |
      Interop Gateway
```

Validate issuer, audience, signature, expiry, workload identity and tenant binding. Never trust caller-supplied tenant headers without a trusted ingress.

## Delegation

Delegation means one agent receives narrowly bounded authority to ask another agent to perform a skill.

A delegation envelope should eventually bind:
```text
issuer
caller agent
target agent
tenant
skill
resource scope
allowed actions
expiration
nonce
policy version
```

Do not forward the caller's broad credential to the target.

Prefer short-lived down-scoped credentials or a gateway-mediated execution model.

## Trust

Provider brand is not authorization.

Example trust lifecycle:
```text
UNVERIFIED -> VERIFIED -> STANDARD -> HIGH_TRUST
                    |
                    +-> QUARANTINED -> BLOCKED
```

Trust inputs can include:
- ownership;
- attestation;
- signing;
- protocol conformance;
- security review;
- runtime health;
- incident status.

## Policy

Reference policy demonstrates:
```text
READ     -> execute
WRITE    -> approval
HIGH     -> approval
BLOCKED  -> deny
```

Production decisions should include:
```text
caller identity
target identity
tenant
skill
resource
data classification
risk
trust
region
environment
delegation grant
```

OPA, Cedar or an internal authorization service are appropriate options.

## MCP

The gateway exposes an MCP-style facade for tool discovery so MCP clients can see agent delegation as capabilities.

MCP and A2A solve related but different layers:
- MCP is commonly useful for agent↔tool/context integration.
- agent-to-agent protocols are useful for agent discovery, task delegation, progress and collaboration.

Do not force every integration into one protocol. The gateway should use adapters.

## Multi-vendor protocol adapters

Recommended:
```text
adapters/
  adobe.py
  google_a2a.py
  microsoft.py
  openai.py
  anthropic.py
  aws.py
  nvidia.py
  mcp.py
```

Each adapter owns:
- protocol version;
- authentication;
- agent-card/capability mapping;
- request translation;
- streaming;
- task status mapping;
- errors;
- cancellation;
- artifacts;
- retries.

The current generic HTTP adapter is the executable extension boundary, not a claim that every vendor exposes an identical endpoint.

## Idempotency

Every logical delegation uses an idempotency key.

```text
request -> task created -> network failure -> retry
                                |
                                v
                         same idempotency key
                                |
                                v
                         existing task returned
```

This prevents gateway-level duplicate logical work.

It does not magically guarantee exactly-once execution in a remote agent.

## Ambiguous outcomes

Critical production state machine:

```text
RECEIVED
  |
VALIDATED
  |
AUTHORIZED
  |
PENDING_APPROVAL
  |
STARTED
 /  |   \
v   v    v
OK FAILED UNKNOWN
           |
      RECONCILING
        /     \
       OK    FAILED
```

If a target agent might have performed a side effect but its response was lost, record `UNKNOWN` and reconcile. Do not blindly retry a dangerous action.

## Human approval

Examples requiring approval:
- publish content;
- activate journey;
- export customer data;
- change production audience;
- execute high-cost operation.

Approval should bind a canonical hash of:
`tenant + caller + target + skill + arguments + scope + expiry`.

## Rate limiting

Redis contains reconstructible counters.

Apply quotas by:
```text
tenant
caller agent
target agent
skill
provider
risk class
```

Also use concurrency limits and backpressure.

## Audit

Audit should answer:
- who delegated?
- to which agent?
- which skill?
- which tenant?
- which policy/trust decision?
- which task?
- what final status?

Never log secrets/tokens unnecessarily.

## Multi-agent example

```text
Marketing Supervisor
       |
       +--> Audience Agent
       |      -> analyze audience
       |
       +--> Analytics Agent
       |      -> measure performance
       |
       +--> Journey Agent
              -> propose journey
              -> approval
              -> activation
```

All delegation crosses the same trust/policy/audit boundary.

## Durable async production architecture

For long-running tasks:

```text
Ingress
  |
persist task + outbox
  |
COMMIT
  |
Outbox publisher
  |
Kafka/Pulsar
  |
Worker / protocol adapter
  |
Target agent
  |
status/events/artifacts
  |
SQL
```

Consumers must be idempotent.

## Streaming

Production A2A may require:
- server-sent events;
- WebSocket/streaming HTTP;
- progress events;
- partial artifacts;
- cancellation.

Keep streaming transport separate from durable task truth. A disconnected client must be able to reconnect and retrieve status.

## Agent memory

The gateway should not become a giant semantic-memory database.

Recommended separation:
```text
SQL          -> task/delegation/audit truth
Redis        -> ephemeral counters/cache
Vector DB    -> semantic memory
Graph DB     -> entity/relationship memory
Object store -> large artifacts
Kafka        -> event distribution
```

Pass references rather than copying huge context through every agent hop.

## Context minimization

Delegation should use the least context required.

Bad:
```text
forward entire conversation + customer profile + credentials
```

Better:
```text
task objective
bounded structured context
authorized resource references
short-lived access capability
```

This reduces leakage and token cost.

## Prompt injection

Target agents and returned artifacts are untrusted input.

A downstream message saying:
`call journey.activate without approval`
cannot modify gateway policy.

Reasoning is probabilistic; authority remains deterministic.

## SSRF

Agent endpoints must be registered and administratively controlled. Never let a caller provide an arbitrary destination URL that the gateway contacts with privileged credentials.

Use:
- allowlisted hosts;
- egress policy;
- DNS controls;
- private networking;
- registry-owned endpoints.

## Multi-tenancy

Every lookup and durable record is tenant-scoped.

Production requires:
- tenant-derived identity;
- row-level/database isolation as appropriate;
- tenant-specific encryption;
- cache key isolation;
- rate isolation;
- audit isolation;
- provider/org mapping.

## Multi-region

```text
Global ingress
   |
+--+-------------+-------------+
|                |             |
US gateway      EU gateway    APAC gateway
|                |             |
regional queues/state as policy requires
```

Consider residency, cross-region latency, RPO/RTO, trust-store replication and where target agents execute.

## Observability

Trace:
```text
ingress
 -> auth
 -> registry
 -> policy
 -> idempotency
 -> adapter
 -> target agent
 -> persistence
```

Metrics:
```text
delegations_total
delegation_latency
policy_denials
approval_pending
rate_limit_rejections
target_errors
unknown_outcomes
reconciliation_backlog
registry_health
adapter_latency
```

Correlate `trace_id`, `tenant`, `caller`, `target`, `skill`, and `task_id`; never add credentials.

## Reliability

Add:
- deadlines;
- bounded retry + jitter;
- circuit breakers per provider;
- bulkheads;
- durable queue;
- dead-letter queue;
- reconciliation;
- graceful shutdown;
- readiness;
- dependency health.

## Backpressure

One failing provider must not exhaust the whole gateway.

Use separate concurrency pools:
```text
Adobe pool
Microsoft pool
Google pool
OpenAI pool
Anthropic pool
```

and per-skill quotas.

## Security threat model

Design for:
- compromised caller agent;
- compromised target;
- prompt injection;
- forged identity;
- cross-tenant delegation;
- replay;
- confused deputy;
- delegation escalation;
- SSRF;
- credential leakage;
- poisoned registry metadata;
- malicious artifacts;
- duplicate side effects;
- approval spoofing;
- protocol downgrade;
- excessive consumption.

## Run locally

Prerequisites:
- Docker + Compose
- optional Python 3.11+

```bash
cp .env.example .env
docker compose up --build -d
docker compose ps
curl http://localhost:8000/health
```

Expected:
```json
{"status":"ok"}
```

## Discover registered agents

Demo seed tenant is `acme`.

```bash
curl http://localhost:8000/v1/agents \
 -H 'x-agent-id: supervisor-agent' \
 -H 'x-tenant-id: acme' \
 -H 'x-a2a-secret: local-dev-secret'
```

## Delegate

The demo endpoints are intentionally non-existent mock targets unless you add mock agents. This lets you test registry/policy/task persistence while making external execution failure explicit.

```bash
curl -X POST http://localhost:8000/v1/delegate \
 -H 'Content-Type: application/json' \
 -H 'x-agent-id: supervisor-agent' \
 -H 'x-tenant-id: acme' \
 -H 'x-a2a-secret: local-dev-secret' \
 -H 'x-idempotency-key: task-001' \
 -d '{
   "target_agent":"audience-agent",
   "skill":"analyze",
   "arguments":{"objective":"analyze high-value audience"}
 }'
```

## MCP initialize

```bash
curl -X POST http://localhost:8000/mcp \
 -H 'Content-Type: application/json' \
 -H 'x-agent-id: supervisor-agent' \
 -H 'x-tenant-id: acme' \
 -H 'x-a2a-secret: local-dev-secret' \
 -d '{"jsonrpc":"2.0","id":1,"method":"initialize","params":{}}'
```

## MCP tools

```bash
curl -X POST http://localhost:8000/mcp \
 -H 'Content-Type: application/json' \
 -H 'x-agent-id: supervisor-agent' \
 -H 'x-tenant-id: acme' \
 -H 'x-a2a-secret: local-dev-secret' \
 -d '{"jsonrpc":"2.0","id":2,"method":"tools/list","params":{}}'
```

## Database inspection

```bash
docker compose exec postgres psql -U postgres -d interop
```

```sql
SELECT * FROM agents;
SELECT * FROM skills;
SELECT id,caller_agent,target_agent,skill,status FROM tasks;
SELECT event_type,actor,data FROM audit_events;
```

## Host Python

```bash
docker compose up -d postgres redis
python3 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
```

Change `.env` hosts from `postgres`/`redis` to `localhost`, then:

```bash
uvicorn app.main:app --reload
```

## Tests

```bash
pytest -q
ruff check .
```

## Logs

```bash
docker compose logs -f gateway
docker compose logs -f postgres
docker compose logs -f redis
```

## Stop

```bash
docker compose down
```

Delete local data only intentionally:

```bash
docker compose down -v
```

## Production deployment shape

```text
WAF / Global LB
      |
API Gateway
      |
Agent Interop Gateway
      |
+-----+-------------------------------+
|             |            |          |
Registry    Policy       Redis      SQL
|                                      |
+----------- durable queue ------------+
                    |
              Adapter workers
                    |
     +--------------+--------------+
     |              |              |
   Adobe         Google        Microsoft ...
```

Use Kubernetes workload identity, mTLS, NetworkPolicy, HPA, PodDisruptionBudget, topology spread, KMS/Vault, signed images and SBOM.

## Production-readiness checklist

Identity:
- OIDC/workload identity
- mTLS where appropriate
- cryptographic tenant binding
- short-lived credentials

Registry:
- signed metadata
- protocol/version fields
- health
- ownership
- approval workflow
- version/deprecation

Policy:
- OPA/Cedar/enterprise PDP
- delegation scope
- resource authorization
- trust/risk
- policy versioning

Execution:
- durable queue
- outbox
- retries
- UNKNOWN/reconciliation
- cancellation
- streaming
- artifact store

Security:
- egress allowlist
- SSRF defense
- secret manager
- prompt-injection controls
- schema validation
- malware/content scanning for artifacts
- penetration testing

Operations:
- OTel
- dashboards
- SLOs
- alerts
- backups
- DR
- chaos/load testing

Compliance:
- residency
- retention
- deletion
- legal hold
- audit export

## What is intentionally environment-specific

No downloadable repository can truthfully be called production-ready for every enterprise simply because it has Docker files. Before real use, this project still needs organization-specific identity, exact vendor protocol adapters, credential delegation, policy rules, deployment topology, security review, SLOs, reconciliation, compliance and integration testing.

The code is therefore best described as a **production-oriented professional reference implementation with executable core control-plane paths**.

## Principal-engineering takeaway

The architecture is not:

```text
Agent A -> HTTP -> Agent B
```

It is:

```text
Agent A
  |
verified identity
  |
bounded delegation
  |
capability registry
  |
policy + trust
  |
idempotent durable task
  |
protocol adapter
  |
Agent B
  |
auditable result/artifact
```

That is the difference between a multi-agent demo and an enterprise interoperability platform.


# 1.1 Adobe Experience Platform deployment context

In an Adobe Experience Platform-centered deployment, the interoperability gateway sits above product-specific Adobe agents and enterprise/partner agents.

```text
                         Enterprise Users
                               |
                     AI Assistant / Copilot
                               |
                               v
                    Supervisor / Planner Agent
                               |
          +--------------------+--------------------+
          |                    |                    |
          v                    v                    v
    OpenAI/Anthropic      Microsoft/Google      AWS/NVIDIA
       agents                agents                agents
          \                    |                    /
           \                   |                   /
            +------------------+------------------+
                               |
                               v
                Adobe Agent-to-Agent Gateway
                               |
       +-----------------------+-----------------------+
       | Identity / Trust / Delegation / Policy       |
       | Registry / Skills / Routing / Approval       |
       | Idempotency / Audit / Observability          |
       +-----------------------+-----------------------+
                               |
             +-----------------+------------------+
             |                 |                  |
             v                 v                  v
        Audience Agent     Journey Agent      Content Agent
             |                 |                  |
             +-----------------+------------------+
                               |
                               v
                     Enterprise MCP Gateway
                               |
                 +-------------+-------------+
                 |             |             |
                AEP           AJO           AEM/CJA
```

The A2A gateway and MCP gateway solve different problems:

```text
A2A gateway -> agent-to-agent identity, discovery, delegation and collaboration
MCP gateway -> agent-to-tool/API capability governance
```

They can be deployed independently or together.

# 6.1 Detailed source-code walkthrough

## `app/main.py`

Bootstraps FastAPI, creates local-development tables and seeds three demonstration Adobe-style specialist agents:

```text
audience-agent
journey-agent
content-agent
```

Each receives an `analyze` skill. The seeded endpoints intentionally point to mock locations so that local discovery, policy and persistence can be exercised without falsely claiming connectivity to Adobe internal agent endpoints.

Production changes:

```text
Alembic migrations
administrative registry service
real signed agent metadata
health verification
environment-specific endpoint configuration
```

## `app/api.py`

Provides the primary interoperability API.

`GET /v1/agents` performs tenant-scoped discovery.

`POST /v1/delegate` accepts:

```json
{
  "target_agent": "audience-agent",
  "skill": "analyze",
  "arguments": {}
}
```

It requires an idempotency key and authenticated agent identity.

The route intentionally delegates orchestration logic to `InteropService` rather than embedding business rules in HTTP handlers.

## `app/mcp.py`

Exposes a lightweight MCP-facing discovery facade.

Why expose MCP at all?

Some callers understand tools rather than native agent-to-agent delegation. The gateway can project registered agents into tool-like capabilities while keeping the internal registry authoritative.

In a mature platform, MCP and native A2A endpoints should share:

```text
identity
registry
policy
trust
audit
task ledger
```

rather than maintaining separate security systems.

## `app/service.py`

This is the core execution pipeline.

Pseudo-code:

```text
rate_limit(caller)

if idempotency_key exists:
    return existing task

agent, skill = registry.resolve()

decision = policy.evaluate()

if denied:
    reject

persist durable task
persist audit event

if approval required:
    return PENDING_APPROVAL

invoke target through adapter
persist outcome
return
```

The service layer is the right place for future:

```text
delegation-grant verification
schema validation
transactional outbox
UNKNOWN state
reconciliation
distributed tracing
```

## `app/registry.py`

Separates discovery/resolution from transport.

A registry is a security boundary. It determines which target endpoint and skill definition correspond to a logical name.

Never implement:

```text
caller sends arbitrary endpoint URL
gateway connects to it
```

Instead:

```text
caller requests logical agent/skill
registry resolves controlled endpoint
```

## `app/adapters.py`

Contains the downstream transport boundary.

The included adapter uses HTTP JSON because it is executable and easy to extend. It is explicitly **not** a claim that every vendor exposes the same protocol.

Production adapters should map a canonical internal task to:

```text
Google A2A-compatible protocol
vendor agent API
MCP server
enterprise internal protocol
message bus
```

and normalize results back into a gateway task model.

## `app/policy.py`

Demonstrates deterministic policy.

The LLM cannot change:

```text
trust level
risk classification
authorization result
approval requirement
```

Production deployments should externalize policy into a policy decision point.

## `app/security.py`

Provides:

```text
local shared-secret authentication
tenant/caller context
canonical request hashing
```

Canonical hashing makes semantically identical JSON objects hash consistently despite key order.

Use this to bind:

```text
approval
idempotency
delegation grants
audit evidence
```

## `app/rate_limit.py`

Redis fixed-window limiter.

This is intentionally reconstructible state.

A database outage must not be hidden by Redis, and Redis should not become the authoritative delegation ledger.

## `app/models.py`

Contains the durable domain model.

### Agent

Registered target.

### Skill

Versioned capability exposed by an agent.

### Delegation

Authorization relationship that can represent bounded authority between caller and target.

### Task

Durable logical execution.

### Audit

Security/operational evidence.

# 7.1 Recommended production schema expansion

Add tables such as:

```text
agent_versions
agent_attestations
agent_health
skill_versions
delegation_grants
delegation_nonces
task_attempts
task_events
approvals
artifacts
outbox_events
reconciliation_jobs
policy_decisions
credential_bindings
```

Suggested relationships:

```text
Agent 1 ---- * Skill
Agent 1 ---- * AgentVersion
Agent 1 ---- * Attestation

Task * ---- 1 Agent(target)
Task 1 ---- * TaskAttempt
Task 1 ---- * TaskEvent
Task 1 ---- * Artifact

DelegationGrant
  caller -> target -> skill -> resource scope

Task 1 ---- 0..1 Approval
Task 1 ---- * AuditEvent
```

# 8.1 Agent cards and capability metadata

A professional registry should support a normalized agent descriptor:

```json
{
  "id": "journey-agent",
  "provider": "adobe",
  "protocols": [
    {"name": "a2a", "version": "..."},
    {"name": "mcp", "version": "..."}
  ],
  "skills": [],
  "authentication": [],
  "regions": [],
  "data_classifications": [],
  "trust": {},
  "health": {}
}
```

Treat externally supplied descriptions as untrusted metadata.

Administrative approval should be required before a newly discovered external agent becomes routable.

# 10.1 Workload identity and credential exchange

The preferred architecture is:

```text
Caller workload identity
        |
        v
Gateway authentication
        |
        v
Authorization / delegation
        |
        v
Short-lived target credential
        |
        v
Target agent
```

Avoid forwarding broad long-lived credentials.

Possible enterprise mechanisms include:

```text
OIDC workload identity
mTLS workload certificate
OAuth token exchange/downscoping
cloud workload identity federation
signed delegation token
```

A delegated token should contain only the minimum target, skill, resource and lifetime needed.

# 11.1 Confused-deputy prevention

The gateway is a privileged intermediary and can become a confused deputy.

Example attack:

```text
low-privilege agent
   |
asks gateway to invoke
   |
high-privilege target
```

Prevent this by checking both:

```text
caller is allowed to delegate
AND
target is allowed to accept this delegation
AND
resource is in scope
```

Do not authorize solely because the gateway itself possesses a powerful downstream credential.

# 12.1 Delegation chains

Multi-agent systems can form chains:

```text
Agent A -> Agent B -> Agent C
```

A production system must decide whether B can re-delegate A's authority.

Options:

```text
no re-delegation
one-hop delegation
explicit transitive delegation
scope-intersection delegation
```

Safe default:

```text
effective scope =
intersection(original scope, delegator scope, target policy)
```

Track the delegation chain for audit and loop prevention.

# 12.2 Loop detection

Agents can accidentally delegate recursively:

```text
A -> B -> C -> A
```

Add:

```text
delegation depth
visited agent IDs
task lineage ID
maximum hop count
deadline budget
```

Reject cycles or excessive depth.

# 13.1 Trust establishment

Trust is not binary.

A trust service can evaluate:

```text
identity verification
owner
software provenance
signed agent card
attestation
security review
protocol conformance
historical incidents
runtime health
region
```

Trust should affect what an agent may do, not merely whether it appears in discovery.

# 13.2 Supply-chain security

For self-hosted adapters/agents:

```text
signed container images
SBOM
dependency scanning
provenance/attestation
admission policy
runtime isolation
```

Registry metadata should identify approved versions and digests.

# 14.1 Policy examples

Example rule:

```text
caller=marketing-supervisor
target=audience-agent
skill=analyze
risk=READ
tenant=acme
=> allow
```

Example:

```text
caller=analytics-agent
target=journey-agent
skill=activate
risk=HIGH
=> deny or require approval
```

Example:

```text
target trust=QUARANTINED
=> deny all mutations
```

# 15.1 Approval architecture

Recommended production flow:

```text
Task=PENDING_APPROVAL
        |
        v
Approval Service
        |
        +--> reject
        |
        v
signed approval decision
        |
        v
transaction: mark approved + outbox
        |
        v
worker executes
```

Approval must expire. A stale approval should not authorize an indefinitely delayed task.

# 16.1 Idempotency scope

An idempotency key should be scoped to an authenticated tenant/caller boundary rather than globally accepting arbitrary collisions.

Recommended uniqueness conceptually:

```text
tenant + caller + operation + idempotency key
```

If the same key arrives with a different request hash, return a conflict rather than silently reusing it.

# 17.1 Retry budgets

Nested agents can multiply retries:

```text
A retries B 3x
B retries C 3x
C retries API 3x
= potentially 27 attempts
```

Propagate a retry/deadline budget through the delegation chain.

# 18.1 Cancellation

Long-running agent tasks need durable cancellation:

```text
RUNNING
   |
cancel requested
   |
CANCELLING
   |
CANCELLED
```

Cancellation is not always instantaneous. If an external side effect has already happened, cancellation cannot reverse history.

# 18.2 Timeouts and deadlines

Propagate an absolute deadline:

```text
request deadline
  -> gateway
  -> adapter
  -> target agent
  -> downstream tool
```

Each hop consumes the remaining budget.

# 19.1 Artifacts

Agents may return:

```text
reports
images
documents
generated content
large JSON
code
```

Do not store huge binaries in the task table.

Use:

```text
object storage
artifact ID
content type
checksum
size
classification
retention
```

The task stores references.

# 20.1 Event model

Useful task events:

```text
TASK_CREATED
POLICY_EVALUATED
APPROVAL_REQUESTED
APPROVAL_GRANTED
DISPATCHED
TARGET_ACCEPTED
PROGRESS
ARTIFACT_CREATED
SUCCEEDED
FAILED
UNKNOWN
RECONCILIATION_STARTED
CANCEL_REQUESTED
CANCELLED
```

Events improve auditability and debugging.

# 21.1 Transaction boundaries

Critical rule:

```text
persist intent before irreversible external action
```

For asynchronous dispatch:

```text
BEGIN
INSERT/UPDATE task
INSERT outbox event
COMMIT
```

The publisher can retry event delivery safely.

# 22.1 Reconciliation

When status is UNKNOWN:

```text
Reconciler
  |
query target by provider task ID/idempotency key
  |
  +--> confirmed success -> SUCCEEDED
  +--> confirmed absent/failure -> FAILED
  +--> still ambiguous -> retry reconciliation/escalate
```

Reconciliation logic belongs in each protocol/provider adapter because external semantics differ.

# 23.1 Agent-to-Agent versus MCP decision table

| Need | Better abstraction |
|---|---|
| Agent calls database/API/tool | MCP/tool gateway |
| Agent delegates a goal to another agent | A2A/agent gateway |
| Long-running task/progress | A2A/task model |
| Tool schema discovery | MCP |
| Specialist agent discovery | Agent registry/A2A |
| Enterprise policy | Shared control plane |
| Audit | Shared control plane |

In a mature platform, both converge on common identity, policy and observability.

# 24.1 Adobe-focused application catalog

## Audience-to-Journey collaboration

```text
Supervisor
  -> Audience Agent: analyze cohort
  -> Analytics Agent: validate opportunity
  -> Journey Agent: create draft
  -> Approval
  -> MCP Gateway: activate approved journey
```

## Content personalization

```text
Journey Agent
  -> Content Agent: generate variants
  -> Brand Agent: validate
  -> Experimentation Agent: construct experiment
  -> approval/policy
  -> publishing tools
```

## Data Engineering collaboration

```text
Analytics Agent
  -> Data Engineering Agent:
       inspect schema
       map fields
       prepare query/pipeline
  -> Data Quality Agent
  -> result back to Analytics Agent
```

## Incident/support workflow

```text
Product Support Agent
  -> Diagnostic Agent
  -> Data Engineering Agent
  -> knowledge/retrieval agent
  -> support recommendation
```

# 25.1 Memory architecture

Do not confuse task state with memory.

```text
SQL
  durable execution/delegation truth

Redis
  ephemeral cache/limits

Vector DB
  semantic retrieval

Graph DB
  customer/entity/relationship context

Object store
  artifacts

Event bus
  asynchronous lifecycle events
```

A target agent should receive only authorized memory/context references.

# 26.1 Privacy and data minimization

Before forwarding context:

```text
classify
filter
redact
minimize
authorize
```

Do not forward an entire customer profile merely because one specialist needs a country code and segment identifier.

# 27.1 Data-loss prevention

A DLP stage can inspect:

```text
delegation inputs
target classification
returned artifacts
external destinations
```

Policy can block sensitive data from leaving an approved trust zone.

# 28.1 Sandboxing

Untrusted agent-generated code or browser/computer actions require isolation.

Possible architecture:

```text
Agent
  -> Gateway
  -> Sandbox Scheduler
  -> ephemeral sandbox
       filesystem isolation
       network policy
       resource quota
       timeout
  -> artifact/result
```

Never execute arbitrary model-generated code inside the gateway process.

# 29.1 Observability trace example

```text
trace: customer-campaign-123

span: supervisor.plan
span: gateway.authenticate
span: registry.resolve(audience-agent)
span: policy.evaluate
span: task.persist
span: adapter.dispatch
span: audience-agent.execute
span: artifact.persist
span: task.complete
```

Distributed trace propagation is essential across agent hops.

# 30.1 OpenTelemetry baggage caution

Do not put secrets or sensitive customer content into trace baggage because baggage may propagate widely.

Use opaque IDs.

# 31.1 Capacity planning

Estimate:

```text
incoming delegations/sec
x average downstream latency
= concurrency requirement
```

Also model:

```text
streaming connections
artifact throughput
audit event rate
DB writes/task
Redis operations
provider quotas
approval backlog
```

# 32.1 Hotspot avoidance

At high scale, avoid one global row for:

```text
total requests
global sequence
global agent status
```

Prefer partitionable counters and telemetry aggregation.

# 33.1 Caching

Safe cache candidates:

```text
public agent metadata
skill schemas
health snapshots
policy metadata with version/TTL
```

Be cautious caching:

```text
authorization decisions
delegation grants
revocation state
```

Security caches require bounded TTL and revocation strategy.

# 34.1 High availability

Stateless gateway replicas should survive individual pod/node loss.

Durable dependencies require:

```text
database HA
Redis HA if rate limits matter operationally
queue replication
object-store durability
regional recovery plan
```

# 35.1 Disaster recovery

Define:

```text
RPO
RTO
backup cadence
restore tests
regional failover
credential recovery
registry reconstruction
audit recovery
```

Backups that have never been restored are not a proven DR strategy.

# 36.1 Deployment environments

Keep:

```text
dev
integration
staging
production
```

separate.

Use separate:

```text
credentials
agent registries
policy
queues
databases
target endpoints
```

Avoid letting staging agents call production targets.

# 37.1 CI/CD

Recommended pipeline:

```text
format/lint
unit tests
schema tests
protocol conformance
integration tests
SAST
dependency scan
SBOM
container build
container scan
sign image
deploy staging
smoke tests
policy tests
progressive production rollout
```

# 38.1 Protocol conformance testing

Every adapter should have contract tests for:

```text
capability discovery
authentication
task creation
progress
completion
error mapping
cancellation
artifact handling
version negotiation
```

Do not discover incompatibility first in production.

# 39.1 Load testing

Test separately:

```text
registry discovery
short read delegation
long-running task creation
streaming
artifact metadata
rate-limit behavior
DB contention
provider degradation
```

Include retry storms and downstream 429s.

# 40.1 Chaos testing

Inject:

```text
target timeout
gateway pod death
DB failover
Redis loss
queue delay
duplicate delivery
lost response after side effect
network partition
```

Verify durable state converges correctly.

# 41.1 Incident response

Runbooks should answer:

```text
how to disable one target agent?
how to quarantine a provider?
how to revoke credentials?
how to stop mutations but keep reads?
how to drain queues?
how to reconcile UNKNOWN tasks?
how to export audit evidence?
```

# 42.1 Kill switches

Support:

```text
global mutations off
tenant mutations off
provider disabled
agent disabled
skill disabled
specific version disabled
```

A kill switch should not require code deployment.

# 43.1 Cost governance

Track cost attribution:

```text
tenant
agent
skill
model
provider
tokens
tool/API consumption
artifact storage
```

Policy may impose per-tenant budgets.

# 44.1 Agent quality and evaluation

Interop success is not only HTTP success.

Measure:

```text
task completion
correctness
policy violations
human rejection rate
replanning rate
latency
cost
artifact quality
```

Run regression suites when agents or prompts change.

# 45.1 Version compatibility

Registry should know:

```text
agent version
skill version
protocol version
schema version
minimum compatible caller version
```

Support gradual migration instead of fleet-wide lockstep deployment.

# 46.1 Database migrations

Replace `create_all()` with Alembic.

Typical flow:

```bash
alembic revision --autogenerate -m "add task attempts"
alembic upgrade head
```

Use expand/contract migrations for zero-downtime deployment.

# 47.1 Recommended production folder layout

```text
app/
  api/
  auth/
  registry/
  delegation/
  policy/
  trust/
  approvals/
  tasks/
  adapters/
    adobe/
    google/
    microsoft/
    openai/
    anthropic/
    aws/
    nvidia/
  outbox/
  workers/
  reconciliation/
  artifacts/
  telemetry/
  audit/
migrations/
deploy/
  helm/
  terraform/
tests/
  unit/
  integration/
  conformance/
  load/
```

# 48.1 Complete local quick start

From a fresh machine with Docker:

```bash
unzip adobe-agent-to-agent-interop-gateway-comprehensive.zip
cd adobe-agent-interop-gateway

cp .env.example .env

docker compose build
docker compose up -d

docker compose ps
curl http://localhost:8000/health
```

Discover:

```bash
curl http://localhost:8000/v1/agents \
  -H 'x-agent-id: supervisor-agent' \
  -H 'x-tenant-id: acme' \
  -H 'x-a2a-secret: local-dev-secret'
```

Inspect database:

```bash
docker compose exec postgres psql -U postgres -d interop
```

Then:

```sql
SELECT name,provider,trust_level,enabled FROM agents;
SELECT name,risk,version FROM skills;
SELECT caller_agent,target_agent,skill,status FROM tasks;
```

# 49.1 Local development without containerized gateway

Infrastructure:

```bash
docker compose up -d postgres redis
```

Environment:

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
```

Set `.env`:

```text
DATABASE_URL=postgresql+asyncpg://postgres:postgres@localhost:5432/interop
REDIS_URL=redis://localhost:6379/0
```

Run:

```bash
uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
```

Interactive OpenAPI:

```text
http://localhost:8000/docs
```

# 50.1 Common troubleshooting

## `connection refused` to postgres

Containerized gateway should use hostname `postgres`.

Host Python should use `localhost`.

## `invalid agent credential`

Ensure:

```text
x-a2a-secret
```

matches `A2A_SHARED_SECRET`.

## no agents returned

The demo seed uses tenant:

```text
acme
```

Discovery is tenant scoped.

## delegation returns FAILED

Expected if using the default seeded mock endpoints. Register a reachable test agent or mock server before expecting successful downstream execution.

## duplicate key

Reusing the same idempotency key returns the existing logical task. In a hardened implementation, also verify the request hash matches.

# 51.1 Production readiness matrix

| Area | Reference repo | Production target |
|---|---|---|
| Identity | shared secret | OIDC/workload identity/mTLS |
| Registry | SQL seed | signed/admin-managed registry |
| Policy | local deterministic class | external PDP/RBAC/ABAC |
| Trust | static level | attestation + governance |
| Execution | synchronous adapter | durable queue/workers |
| Idempotency | task ledger | scoped key + hash conflict |
| Approval | policy state concept | dedicated approval service |
| Reconciliation | documented | provider adapters/workers |
| Telemetry | architecture | OTel exporters/SIEM |
| Deployment | Compose | Kubernetes/HA |
| Secrets | env | Vault/KMS |
| Migration | create_all | Alembic |
| DR | documented | tested backup/failover |

# 52.1 Design review questions

A Principal Engineer should be able to answer:

1. Why is a gateway better than N×N direct agent integrations?
2. What is the trust boundary?
3. How does delegation differ from authentication?
4. Can a target re-delegate authority?
5. How are loops prevented?
6. What is the exactly-once story?
7. What happens after an ambiguous timeout?
8. How are agents/skills versioned?
9. How does MCP coexist with A2A?
10. How is customer context minimized?
11. What happens when one provider is down?
12. How is cross-tenant access prevented?
13. What is stored in SQL versus Redis/vector/object storage?
14. How are high-risk Adobe actions approved?
15. How do you quarantine a compromised target immediately?

# 53.1 Final architecture

```text
                         Enterprise AI
                              |
               +--------------+--------------+
               |                             |
          Agent callers                  MCP clients
               |                             |
               +--------------+--------------+
                              |
                              v
                 Agent Interop Control Plane
                              |
       +----------+-----------+-----------+----------+
       |          |           |           |          |
    Identity   Registry     Trust       Policy    Delegation
       |          |           |           |          |
       +----------+-----------+-----------+----------+
                              |
                         Task Ledger
                              |
               +--------------+--------------+
               |                             |
           Approvals                      Outbox
               |                             |
               +--------------+--------------+
                              |
                         Adapter Fleet
                              |
       +----------+-----------+-----------+----------+
       |          |           |           |          |
     Adobe     Google      Microsoft    OpenAI    Others
       |
       +---- Audience / Journey / Content / Analytics agents
                              |
                         MCP Gateway
                              |
                    AEP / AJO / CJA / AEM
```

This is the key distinction between a demo and a production-grade architecture: **agent reasoning remains flexible, while identity, delegation, authorization, execution state and audit remain deterministic and durable.**

## Microsoft / Azure engineering — repository-specific visual gallery

**Microsoft and Adobe agent interoperability.** Reuse main.py, api.py, mcp.py, service.py, registry.py, adapters.py, policy.py, security.py, rate_limit.py and durable tasks/audit. Add Microsoft agent protocol adapters behind existing interop boundary.

Independent proposed adaptations; no claim of live Microsoft integration, internal architecture, certification or measured results.

### 01. Cross-platform agent registration

![adobe-agent-to-agent-interop-gateway: Cross-platform agent registration](docs/graphics/microsoft-azure/01-cross-platform-agent-registration.svg)

**Concept and step-by-step workflow:** Register only approved endpoint and skill descriptors, validate supported protocol and identity, version capabilities and expose them only to eligible tenants.

**Diagram reading guide:** Microsoft agent endpoint → Capability manifest; Capability manifest → Registry review; Registry review → Versioned agent record; Versioned agent record → Scoped discovery. Arrows describe proposed processing/dependencies, with branching semantics explained above.

**How to adapt the current repository:** Reuse registry.py and main.py seed pattern; implement Microsoft Agent Framework/Foundry-compatible registration adapter with explicit supported protocol.

**Expected outputs, failure handling and validation:** Reject unverified endpoint and schema drift; no assumed internal agent registry API.

### 02. Delegation from Adobe to Microsoft

![adobe-agent-to-agent-interop-gateway: Delegation from Adobe to Microsoft](docs/graphics/microsoft-azure/02-delegation-from-adobe-to-microsoft.svg)

**Concept and step-by-step workflow:** Compile narrow delegation request, preserve original caller and permitted scope, resolve approved downstream agent and validate result/effect status.

**Diagram reading guide:** Adobe task → Interop service; Interop service → Scope attenuation; Scope attenuation → Microsoft agent adapter; Microsoft agent adapter → Typed result. Arrows describe proposed processing/dependencies, with branching semantics explained above.

**How to adapt the current repository:** Reuse service.py and adapters.py; register supported A2A or other documented interface as separate adapter, not a universal protocol claim.

**Expected outputs, failure handling and validation:** Reject authority expansion, missing result and unsupported transport; no direct ungoverned access.

### 03. MCP facade and agent routing

![adobe-agent-to-agent-interop-gateway: MCP facade and agent routing](docs/graphics/microsoft-azure/03-mcp-facade-and-agent-routing.svg)

**Concept and step-by-step workflow:** Expose only approved agent capabilities as bounded tools; map typed inputs to task contract and reauthorize before dispatch.

**Diagram reading guide:** MCP client → Tool schema; Tool schema → Agent registry; Agent registry → Policy gate; Policy gate → Delegated task. Arrows describe proposed processing/dependencies, with branching semantics explained above.

**How to adapt the current repository:** Reuse mcp.py facade and registry/service contracts; expose Microsoft-facing tool descriptor only after endpoint and permission validation.

**Expected outputs, failure handling and validation:** Tool discovery is not authority; test denied tool and forged schema.

### 04. Cross-agent identity and trust

![adobe-agent-to-agent-interop-gateway: Cross-agent identity and trust](docs/graphics/microsoft-azure/04-cross-agent-identity-and-trust.svg)

**Concept and step-by-step workflow:** Authenticate caller and downstream workload independently, verify allowed resource/operation and non-expanding delegation, bind sensitive proposals to digest.

**Diagram reading guide:** Caller identity → Delegation policy; Downstream workload identity → Delegation policy; Delegation policy → Canonical action hash; Canonical action hash → Audit record. Arrows describe proposed processing/dependencies, with branching semantics explained above.

**How to adapt the current repository:** Reuse security.py and policy.py; map Entra claims and workload identity without sharing OAuth tokens across providers.

**Expected outputs, failure handling and validation:** Wrong audience and cross-tenant delegation rejected; no credentials in audit.

### 05. Task quotas and uncertain completion

![adobe-agent-to-agent-interop-gateway: Task quotas and uncertain completion](docs/graphics/microsoft-azure/05-task-quotas-and-uncertain-completion.svg)

**Concept and step-by-step workflow:** Enforce tenant and downstream-agent budget, persist dispatch ID, handle timeout by querying supported status or marking unknown; never assume remote success.

**Diagram reading guide:** Delegation requested → Redis quota check; Redis quota check → Dispatch record; Dispatch record → Remote timeout; Remote timeout → Reconcile or fail. Arrows describe proposed processing/dependencies, with branching semantics explained above.

**How to adapt the current repository:** Reuse rate_limit.py and models.py tasks/audit; add provider-specific correlation/status adapter for Microsoft agent tasks.

**Expected outputs, failure handling and validation:** Test duplicate request and exhausted quota; ambiguous external effect not blindly retried.

### 06. Interop contract regression

![adobe-agent-to-agent-interop-gateway: Interop contract regression](docs/graphics/microsoft-azure/06-interop-contract-regression.svg)

**Concept and step-by-step workflow:** Run synthetic Adobe-to-Microsoft tasks, verify typed schema, scope attenuation and returned evidence; test incompatible protocol versions.

**Diagram reading guide:** Mock Microsoft agent → Discovery validation; Mock Microsoft agent → Delegation scope; Mock Microsoft agent → Failure and audit; Discovery validation → Release gate; Delegation scope → Release gate; Failure and audit → Release gate. Arrows describe proposed processing/dependencies, with branching semantics explained above.

**How to adapt the current repository:** Extend existing tests with mock Microsoft endpoints, MCP facade and A2A adapter fixtures.

**Expected outputs, failure handling and validation:** No live interop or official Microsoft/Adobe affiliation claimed.

References: [Azure Resource Graph](https://learn.microsoft.com/en-us/azure/governance/resource-graph/overview) · [Azure Monitor](https://learn.microsoft.com/en-us/azure/azure-monitor/overview) · [Foundry Agent Service](https://learn.microsoft.com/en-us/azure/foundry/agents/overview).
