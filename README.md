# FreedomRelay budget ledger (proof of concept)

A tiny, transactional byte-budget ledger for a relay. Before any traffic is sent,
a flow must reserve bytes against a fixed budget; afterwards it settles the bytes it
actually used (never more than reserved) or cancels. The ledger never lets
`used + reserved` exceed the limit.

Status: **proof of concept**. It does not move traffic or change routing; it only
demonstrates the accounting that a transport layer would call before and after a transfer.

## How it works

- State lives in a single SQLite file (WAL mode); every command runs inside a
  `BEGIN IMMEDIATE` transaction, so concurrent callers cannot overbook.
- `reserve` fails with `BUDGET_DENIED` when the request exceeds what is left.
- `settle` fails with `ACTUAL_EXCEEDS_RESERVED` if a flow reports more than it reserved;
  the transport is expected to stop at its reservation.
- `cancel` releases a reservation without charging it.
- Table-level `CHECK` constraints enforce the invariants even if the code is bypassed.

## Run

Requires Python 3.8+ (standard library only).

```sh
# optional: choose where the ledger lives (default: state.sqlite3 next to budget.py)
export FREEDOMRELAY_DB=/tmp/freedomrelay-demo.sqlite3

python3 budget.py init --limit 1000000000     # 1 GB budget
python3 budget.py reserve flow-1 50000000      # reserve 50 MB before sending
python3 budget.py settle  flow-1 42000000      # report what was actually sent
python3 budget.py reserve flow-2 10000000      # reserve for a transfer that never happens
python3 budget.py cancel  flow-2               # release the unused reservation
python3 budget.py status
```

Each command prints the current totals as JSON; denials go to stderr with exit code 2.
`--db PATH` overrides the env var per call.

## Test

```sh
python3 test_budget.py
```
