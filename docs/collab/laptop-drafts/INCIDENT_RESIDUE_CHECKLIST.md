# INCIDENT_RESIDUE_CHECKLIST.md — closure gates before launch

Status: OPEN. Specification written on laptop. No verification has been run.
Marks: [L] spec writable now   [S] needs server access   [D] founder decision

## 0. Standing constraint

D131 section 4 places incident residue BEFORE any new backend feature.
This file blocks the backend queue. It does not block frontend work.

No item closes on assertion. Every item closes on a measured artifact.
A rotation is not proven until the OLD credential is proven to FAIL.

## 1. Secret inventory  [S]

Enumerate every credential slot before rotating anything. Do not work from
memory. Read the actual environment and config.

    cd "/data/Omen/AI_Projects/Harmos AI"
    ls -la .env* 2>/dev/null
    grep -oE '^[A-Z_]+=' .env 2>/dev/null | sort -u
    ls -la harmos-backend/.env* 2>/dev/null

Record NAMES ONLY. Never print values. Never paste values into chat, a ticket,
a log, or a commit.

Slots to confirm present or absent:
    [ ] Stripe secret key
    [ ] Stripe webhook signing secret
    [ ] JWT signing secret
    [ ] Database credentials
    [ ] Cloud model provider API keys
    [ ] PQC key material passphrases
    [ ] Healthcheck endpoint credential (T34)
    [ ] Open WebUI admin credential
    [ ] SSH account credential
    [ ] Any third-party integration token

For each: name, where stored, whether exposed, rotation owner, rotation date.

## 2. Rotation gates  [S]

Each credential requires BOTH a positive and a negative test. The negative
test is the one that proves the rotation took effect.

### 2.1 Stripe webhook signing secret
- Rotate in the Stripe dashboard.
- Update the env slot.
- Restart the service.
- POSITIVE: a webhook signed with the NEW secret verifies and is accepted.
- NEGATIVE: a webhook signed with the OLD secret is REJECTED.
- Record both outcomes.

### 2.2 Stripe secret key
- Rotate in the Stripe dashboard.
- Update the env slot. Restart.
- POSITIVE: an authenticated API call succeeds with the new key.
- NEGATIVE: the same call with the old key fails.
- Review Stripe event log for unexpected activity in the exposure window.

### 2.3 JWT signing secret
- Rotate the signing secret.
- Decide and record: are all existing tokens invalidated, or is there a
  grace window? Recommendation: invalidate all, force re-authentication.
- POSITIVE: a freshly issued token verifies.
- NEGATIVE: a token signed with the OLD secret is REJECTED.
- Also record the JWT ALGORITHM in use. This is currently UNVERIFIED.
  HS256 is HMAC-SHA-256 and survives Grover at 2^128 key search.
  ES256 or RS256 fail the post-quantum rung under Shor.
  Measure it; do not assume it.

### 2.4 Database credentials
- Rotate if exposed.
- POSITIVE: application connects with new credentials.
- NEGATIVE: old credentials fail.

### 2.5 Cloud model provider keys
- Rotate any key that was exposed.
- POSITIVE: new key authenticates.
- NEGATIVE: old key fails.
- Review provider usage logs for unexpected spend or calls.

### 2.6 Healthcheck credential (T34)
- Confirm whether the healthcheck UUID is being used as an authenticator.
- If yes, it is a credential and must be rotated and treated as one.
- If no, record that finding explicitly.

### 2.7 Any credential ever pasted into an AI chat  [D]
Treat as EXPOSED regardless of git hygiene. A transcript is a copy.
Rotate every such credential. Do not reproduce the value anywhere while
doing so. This applies to passwords, API keys, and tokens alike.

## 3. DEBUG and configuration hardening  [S]

    grep -rn "DEBUG" harmos-backend/src/harmos/core/ 2>/dev/null | head -20
    grep -rn "DEBUG" .env 2>/dev/null | sed 's/=.*/=<redacted>/'

    [ ] DEBUG is false in the running production configuration
    [ ] Error responses contain no stack traces
    [ ] Error responses contain no internal paths, SQL, or env values
    [ ] ALLOWED_HOSTS / CORS restricted to intended origins
    [ ] OpenAPI / docs endpoints gated if they should not be public
    [ ] Logging level does not emit request bodies or headers containing auth
    [ ] No secret appears in any log file (scan, do not assume)

Log scan, names and counts only:

    grep -rilE "stripe|secret|token|password|bearer" harmos-backend/logs/ 2>/dev/null | head

If a log file matches, inspect it locally. Do not paste matches anywhere.

## 4. Pre-rotation database backups  [D]

Two backups taken before rotation contain the OLD credential material.
They are a live exposure until handled.

Decision required: DELETE, or ENCRYPT with a key held separately.

If ENCRYPT:
    [ ] Encryption key stored separately from the backups
    [ ] Key custody recorded
    [ ] Restore procedure tested
    [ ] Access list recorded

If DELETE:
    [ ] Founder authorizes deletion explicitly
    [ ] Deletion is of the copies, not the only recovery path
    [ ] A post-rotation backup exists and restores successfully first

### 4.1 Propagation check — CRITICAL, previously omitted
Syncthing is running on this server. If the backups sit in a synced folder,
they have propagated to every paired device, including the laptop.

    [ ] Identify which folders Syncthing syncs
    [ ] Determine whether any backup path is inside a synced folder
    [ ] Enumerate every paired device
    [ ] Handle copies on EVERY device, not only the server
    [ ] Check Syncthing versioning / trash for retained older copies

Deleting the server copy alone does not close this item.

## 5. Residual copies  [S] — previously omitted surfaces

Secrets persist in more places than the repo and the env file.

    [ ] Shell history: ~/.bash_history and any other shell history
    [ ] Docker container environment: docker inspect on running containers
    [ ] docker-compose files with inline env values
    [ ] Docker image layers, if a secret was ever baked into a build
    [ ] Process environment of running services
    [ ] Application log files
    [ ] Systemd unit files with Environment= lines
    [ ] Cron jobs with inline credentials
    [ ] Editor swap and backup files
    [ ] Any AI chat transcript containing a credential
    [ ] Syncthing synced copies (section 4.1)

Read-only inspection examples:

    docker ps --format '{{.Names}}'
    systemctl list-units --type=service --state=running | head -20

Handle each finding. Record where it was found and how it was cleared.
Never print the secret value while doing so.

## 6. Git history and recurrence prevention  [S]

Rotation is the real fix. History rewriting is secondary and changes every
downstream commit hash, including the sanitized builder baseline.

    [ ] Determine whether any secret was ever committed
    [ ] If yes: rotation already closes the exposure; decide separately
        whether history rewriting is worth the hash churn
    [ ] .gitignore covers .env, pqc.env, key files, backup files
    [ ] gitleaks pre-commit hook installed and tested
    [ ] CI secret scanning enabled on every push and pull request
    [ ] Push protection enabled on the remote, if the host supports it
    [ ] Scanning cannot be bypassed with --no-verify by policy

Note on tooling: installed gitleaks is 8.16.0-1ubuntu0.24.04.3, confirmed via
dpkg. Its version string is unstamped, so record the PACKAGE version, not the
output of gitleaks version. An older ruleset may miss newer token formats.
Consider upgrading and record the decision either way.

## 7. Exposure window and misuse assessment  [S]

Record honestly, even when the answer is unflattering.

    [ ] Exposure start date, best estimate
    [ ] Detection date
    [ ] Rotation completion date
    [ ] What was reachable during the window
    [ ] Stripe event log reviewed for unexpected activity
    [ ] Authentication logs reviewed for unexpected access
    [ ] Cloud provider usage reviewed for unexpected calls or spend
    [ ] Database access logs reviewed if available

"No evidence of misuse found" is NOT the same as "no misuse occurred."
State which logs existed and which did not. Absence of logging is itself a
finding.

## 8. Closure evidence table

Every row needs an artifact, not a claim.

| Item | Positive test | Negative test | Artifact | Closed |
|---|---|---|---|---|
| Stripe webhook secret | | | | |
| Stripe secret key | | | | |
| JWT signing secret | | | | |
| JWT algorithm recorded | | | | |
| Database credentials | | | | |
| Cloud provider keys | | | | |
| Healthcheck credential | | | | |
| Chat-exposed credentials | | | | |
| DEBUG false | | | | |
| Error responses clean | | | | |
| Logs clean | | | | |
| Backups handled, all devices | | | | |
| Residual copies cleared | | | | |
| Git history decision | | | | |
| CI scanning enabled | | | | |
| Pre-commit hook tested | | | | |
| Exposure window recorded | | | | |

## 9. Ordering — what may proceed

BLOCKED until this file closes:
- Any new backend feature
- Any new backend endpoint
- Launch

MAY proceed in parallel:
- Frontend work, Svelte 5, additive
- Documentation and specification work
- The sanitized builder harness and C21 gate work
- Wire format v2 rulings and test vector specification

## 10. Do NOT

- Do not paste a secret value into chat, a log, a ticket, or a commit.
- Do not print env values while inventorying. Names only.
- Do not git add -A. Other workers have uncommitted edits.
- Do not disable secret scanning to make a build pass.
- Do not delete the only recovery copy before a post-rotation backup restores.
- Do not close an item on assertion. Artifact or it stays open.
- Do not treat a synced-folder deletion on one device as closure.

## 11. Acceptance checklist

    [ ] Secret inventory complete, names only
    [ ] Every exposed credential rotated
    [ ] Every rotation has a passing NEGATIVE test
    [ ] JWT algorithm measured and recorded
    [ ] DEBUG false, error paths clean, logs clean
    [ ] Backups handled on EVERY device including Syncthing peers
    [ ] All residual-copy surfaces checked and cleared
    [ ] Git history decision recorded
    [ ] CI scanning and pre-commit hook proven working
    [ ] Exposure window and misuse assessment recorded honestly
    [ ] Closure evidence table fully populated
    [ ] Founder sign-off

## 12. Ledger entry skeleton

Do not commit until every gate closes.

    DECISION ENTRY D1xx — INCIDENT RESIDUE CLOSED.
    1. All exposed credentials rotated. Negative tests recorded for each.
    2. JWT algorithm measured: <value>. Post-quantum posture: <assessment>.
    3. DEBUG false in production. Error paths and logs verified clean.
    4. Pre-rotation backups <deleted | encrypted> on all devices, including
       Syncthing peers. Key custody recorded if encrypted.
    5. Residual-copy surfaces checked: shell history, container env, image
       layers, systemd units, logs, transcripts, synced copies.
    6. Git history decision: <rewrite | rotate-only>, rationale recorded.
    7. CI secret scanning and pre-commit hook enabled and tested.
       gitleaks package version <dpkg version> recorded.
    8. Exposure window: <start> to <rotation>. Misuse assessment: <finding>,
       with log availability stated.
    9. D131 section 4 ordering constraint satisfied. Backend queue unblocked.
