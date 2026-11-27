# FIXES — apply in order

F1  persona_engine/ed25519.py      pure-stdlib signer (no pip on the VM)
F2  persona_engine/ledger.py       MOLT Camp 1 writer, frozen-contract safe
F3  persona_engine/egress.py       direct/socks5/http + observed-IP measurement
F4  persona_engine/gateway.py      token check against :3100, fail-closed
F5  persona_engine/quota.py        backend governor, switches before exhaustion
F6  persona_engine/limits.py       ceiling: semaphore, queue cap, RSS, collapse
F7  persona_engine/store.py        queue + telemetry + crash recovery + dedupe
F8  persona_engine/fastpath.py     reactive pool, 0.40 target ratio
F9  persona_engine/engine.py       the wiring: due burst -> send
F10 persona_engine/api.py          intent intake, status, health
F11 persona_engine/adapters/webhook.py
F12 tests/                         acceptance 1-19
F13 deploy/*.service              units with MemoryHigh/MemoryMax/CPUQuota
F14 verify.sh                      end-to-end with stub model and stub adapter

Apply F1-F11 before touching anything else. F12 must pass before F13 is installed.
Nothing here binds 0.0.0.0. Nothing here reads a secret value from disk.
