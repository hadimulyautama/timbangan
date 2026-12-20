# Retur Masuk curah tertaut — Native compatible with PadiFlow188

Baseline TeraFlow107 `d8f176c28c3f8940e9f1731ec7fcbc443e7c2bfa` and PadiFlow188 `a7f91314362f88f056e1544077e11256b415fc8b`. No PadiFlow release, schema, stock writer, callback or endpoint change. This fixes a Native finalization gate; it is not a migration of linked Return writers to Rust.

## Behavior and authority

An active first-weigh ticket can be linked to an authorized existing PadiFlow Return proposal. When every source line explicitly qualifies as bulk, with zero physical containers, the Native form carries an opaque source proof and permits final weighing without inventing bags. The same proof is checked at preview and again in the writer transaction. Old zero-bag forms without this proof ask the operator to reopen the form. Ordinary positive-container/manual paths retain their behavior.

Only the standard active two-weigh RETUR_MASUK/RETUR_PELANGGAN ticket is eligible: correct customer, no supplier/other batch/transfer binding, unlocked, and no stock receipt yet. Scope, shared actor, membership and TeraFlow product access are checked on the existing company database. PadiFlow source is read from its existing shared-table contract; no financial Admin DTO or borrowed session is used. Operators remain forbidden from that Admin-only detail endpoint.

Source lines must be byproduct_curah, fg_curah, or finished_goods explicitly recorded as format2/bentuk_stok=curah. Source item, owner, SKU and quality identities must match. PK/gabah and nominal intact packaging do not acquire a zero-container exception. Pending claims and historical receipts are included in the original mass ceiling. Invalid, cancelled, unknown-status or changed source is rejected. A zero entered by the operator is not evidence of bulk.

PadiFlow still owns the original shipment, recorded Return quantities and stock receipt. Its20kg Return detail is an input for matching; TeraFlow alone owns the physical15000/14980kg readings and20kg net result. Original50kg remains unchanged. An opened50kg package may return20kg with0or1physical containers, while stock receives0intact bags. This does not authorize0.4nominal bags or alter tare/rounding rules.

## Transactions and replay

The Native zero-container path takes the existing PF188 balance advisory lock184732901, source header lock, and proposal lock BEFORE the ticket lock. It rechecks current source/proof after waiting. This follows the receiver order rather than locking the ticket and then waiting on source. It writes only the normal TeraFlow ticket/audit/process/transport receipt; PadiFlow receives through its existing service after the local commit. No peer HTTP request occurs under these locks.

The existing queue UUID/input fingerprint remains the retry contract. Identical retries return the original response; conflicting input is rejected. A transport timeout after commit does not select another writer. Completed Native replay and exact source107 queue/plain replay are compatible with the new hidden form field. Read-only PadiFlow receipts remain separate from completion of weighing. Manual verification flags are not cleared or bypassed.

## Flag and rollback

TERAFLOW_NATIVE_RETUR_MASUK_CURAH defaults1;0holds new zero-container finalizations at the legacy gate. Health reports X-TeraFlow-Native-Return-Bulk native-ready or legacy. The flag does not disable canonical committed queue receipts or Native completed-ticket replay. It does not clear device drafts or queues.

Rollback retains schema0052/0136, ledger, physical readings, audits, bindings and receipts. Exact source107 replay is tested against committed candidate data. The107 reader already understands PadiFlow bulk/v2 details. New unfinished zero-bag work remains held until a compatible form/writer is restored; do not change its UUID or fabricate packaging. Do not downgrade schema or deploy PadiFlow as part of this TeraFlow release.

## Targeted evidence

Synthetic PostgreSQL gates cover actual candidate finalization before PF188 receives, two companies, pending/remaining20/30of50kg, zero stock bags, four parallel Native requests, parallel PF receipts, stale/missing proof, malformed/unknown source, wrong customer, normal/manual validation, both lock-race directions and a response lost after commit. Browser390/1280 follows Tiket Aktif→preview→Selesai→Detail→one canonical Riwayat row. Exact source107 rollback/read/retry and flag0 are checked without lowering schema. Identical Rust/frontend and prior controls are reused; no full CI or live business writes.

Independent PadiFlow receipt evidence is distinguished from actual TeraFlow finalization tests. Browser simulation does not establish behavior on a physical iPhone or scale. Linked Return stays Native; standard independent React10/10 and Rust20/20 counters do not change.

Fixture reproduction uses scripts/rust_save/run.py with UJI_SAVE_ENTRY=supplier_effective_entry.py and SAVE_PHASE bulk-writer, bulk-validation, bulk-race, bulk-variants or bulk-browser. The exact PF188 source is supplied as tools/padiflow-live (treee296a4e5461930716a5487abc35b828647ddd7a0), and tools/native107 is a source archive of TF107 (tree951c24fb0aa6de406244469cb89f1893eda03148) for the separate rollback interpreter. BULK_V2_ROLLBACK=1 on bulk-variants narrows the delta to the exact107 reader/replay after a v2 receipt. The existing canonical PF/TF migration order and disposable127.0.0.1 PostgreSQL database guard remain mandatory; these drivers must never target production.
