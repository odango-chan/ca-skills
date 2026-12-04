# CANDIDATE Host Context Interface Package — not an official publication

`connectionagent.io/interface-package/2` **CANDIDATE / TEST_FIXTURE_ONLY** for the
Host Context dependency identity `urn:connectionagent:ca:host-context` referenced by
CA-SL 1.6.0 Skill Contracts (the identity is the one named by the CA-SL 1.6.0 author
language example, not a released Publisher package).

The Host Context Publisher package for CA-SL 1.6.0 is **not released**. This fixture
only provides the Schema-only Host Context views that the re-authored PDU Session
lifecycle Skills bind in `assurance/contract.yaml` → `contexts`, so that local
Compiler `/2` Check/Build evidence can be produced for issue #104.

- It exports **only** `schema` exports (zero Capability, zero Callable) and grants no
  authority.
- It must never be treated as an official Host Context publication, a release asset or
  a production dependency.
- It is not copied into a Skill package and does not override any published Owner /
  Provider Schema.
