# Dead man's switch watchdog — design record

Status: DECIDED, NOT BUILT. Tests are written before the build.

## Decisions (founder, 2026-11-21)

| Question | Decision |
|---|---|
| Host | Same machine as the gateway. Stated limit: a host failure disables the alarm too. A second-host or external "watchdog alive" check is a later wave. |
| Trip action | Alarm only. A trip raises an alarm, latches, and is recorded. It does not halt signing. |
| Timeout | 60 s default. Floor 10 s, ceiling 3600 s, as in the configure route. |
| Keys | The watchdog has its own ML-DSA-87 key, class DEV until the root key ceremony. Seed in pqc.env, never in source. |
| Reconfiguration secret | HARMOS_DMS_CONFIG_SECRET, generated, env only. |

## Architecture

- Separate process: `harmos-dms-watchdog`. Own systemd unit. No database access. Own state file only.
- The enclave POSTs each signed pulse to a loopback listener of the watchdog. The web server is not in the path.
- Timing uses time.monotonic(). A wall-clock jump cannot create or hide silence.

## Pulse acceptance (all must hold)

1. The ML-DSA-87 signature verifies under the enclave key pinned in the watchdog's own config. The key is never read from the pulse.
2. The digest recomputes from the pulse fields.
3. The sequence number is strictly greater than the last accepted one. Replays and duplicates are refused.

## Trip

- Silence longer than the timeout latches TRIPPED.
- The latch and the last accepted sequence are written to the state file, with fsync, before the alarm is raised. A restart keeps a trip.
- The alarm is recorded as a containment action. The trip record is signed by the watchdog key.

## Re-arm

Only an operator holding containment_override can re-arm, through the existing re-arm route. A pulse never clears a trip. A restart never clears a trip.

## Tests (written first, must fail before the build)

1. Silence longer than the timeout trips the latch.
2. A pulse signed by the wrong key is refused.
3. A replayed or out-of-order pulse is refused.
4. A restart keeps a tripped latch.
5. A pulse cannot clear a trip.
6. Re-arm without containment_override is refused.
7. A wall-clock jump does not change the outcome.

## Open, to resolve before the build

- Source of the enclave pulse-signing key. Pinning it correctly depends on how the sentinel signs pulses today.
- The alarm channel. Alarm only means the alarm must reach someone. Choose the destination.
