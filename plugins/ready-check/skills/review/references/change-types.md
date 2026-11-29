# Shared review checklists

Select the rows matching the affected behavior from the diff, callers and acceptance conditions, and apply them
alongside the profile's guidance. Where a profile item covers the same behavior, cite its evidence and finding
ID. Record affected paths, row, source, result and reason in the practices/security table; mark untriggered rows
with a reason.

| Change type | Inspect | Evidence or QA handoff |
| --- | --- | --- |
| Public API, command or event contract | Trace changed inputs, outputs, errors and defaults through current and supported older consumers; how omitted, invalid or unexpected input reaches validation; code against the documented contract. | Server and consumer paths; the contract test proving compatibility and its expected result. |
| Authentication, authorization or untrusted input | Server-side identity, ownership and role checks including list and bulk paths; validation, escaping, and sensitive data reaching storage, logs and output; versioned OWASP ASVS for web or API changes. | An allowed actor and a disallowed role or owner; expected response and state that must stay unchanged. |
| Breaking schema, interface or staged deployment | Which versions coexist; expand, migrate and contract steps incl. older readers and writers, backfill, rollback or recovery, data preservation, removal condition for compatibility logic. | Versions or fixture state proving migration, continued reads and writes, or recovery. |
| Retryable write, job, callback or integration | Idempotency scope and lifetime, concurrent duplicates, failure between durable state and external effects, same key with different input. | The retry or interruption to reproduce and what happens exactly once (row, payment, message). |
| CI, deployment or distribution | Event and ref filters, job and runner access, untrusted inputs, credentials, artifact producers and consumers, what is uploaded, installed or promoted and how it ties to the revision. | The exact job, tested revision and artifact; an inspection or installation case if the artifact changed. |

General design, simplicity and test coverage stay in the code-quality and tests sections. Send each unresolved
runtime assertion to QA with its RC ID, target, actor or preconditions, action and expected observable result;
use a regression label for findings outside the task's requirements.
