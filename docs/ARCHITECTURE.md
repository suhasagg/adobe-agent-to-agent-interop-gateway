# Architecture Deep Dive

## Trust boundary
External agents are not implicitly trusted because they are from a known vendor. Identity, tenant, target capability, delegation scope, policy, risk, rate and audit are checked for every delegation.

## Protocol adapters
The reference adapter is intentionally transport-generic. Production deployments should implement explicit adapters for the protocol/version used by each target agent and negotiate capabilities rather than pretending every vendor has an identical wire contract.

## State
SQL is authoritative for agent registry, skills, delegations, tasks and audit. Redis contains reconstructible rate-limit state.

## Production execution
Move long-running and mutating delegations behind a durable queue. Persist intent before dispatch, use an outbox, and model ambiguous external effects as UNKNOWN followed by reconciliation.

## Security
Replace the local shared secret with OIDC/workload identity/mTLS. Bind tenant identity at the trusted ingress. Apply least privilege and short-lived delegated credentials.
