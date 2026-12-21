# Dima Lkodem USB CDC protocol - version 1

Status: **portal implementation and host-side simulation** (`educational_box/simulator/box_sim.py`), with a
separate ESP32-WROOM receiver sketch. The complete workflow still requires physical USB testing.
Reference implementation of framing: `teacher_portal/core/protocol.py`.

## Framing (big-endian)

| bytes | field |
|---|---|
| 2 | magic `D1 A1` |
| 1 | message type |
| 2 | sequence number (echoed in the reply) |
| 4 | payload length (max 16384) |
| n | payload |
| 4 | CRC-32 (zlib) over type..payload |

Strictly request/response: the portal sends one frame, the box answers with one frame carrying the same sequence number.
Any frame with bad magic, length or CRC is answered with `ERROR/BAD_FRAME` (or dropped if unparseable); the portal retries or aborts.

## Messages

| type | name | payload | reply |
|---|---|---|---|
| 0x01 | HELLO | JSON `{protocol, client}` | HELLO_OK |
| 0x81 | HELLO_OK | JSON `{protocol, device_id, firmware, active_package:{package_id,package_version}\|null, free_bytes}` | |
| 0x10 | PKG_BEGIN | JSON `{manifest}` (the full manifest.json) | ACK / ERROR |
| 0x11 | FILE_BEGIN | JSON `{path,size,sha256}` | ACK |
| 0x12 | CHUNK | u32 offset + bytes (offset must equal bytes received so far) | ACK |
| 0x13 | FILE_END | JSON `{path}`; box checks size + SHA-256 | ACK / ERROR(HASH_MISMATCH) |
| 0x14 | PKG_COMMIT | empty | ACK / ERROR(INCOMPLETE) |
| 0x15 | PKG_ABORT | empty | ACK |
| 0x20 | RESULTS_PULL | JSON `{offset}` (relative to the first un-exported byte) | RESULTS_DATA |
| 0xA0 | RESULTS_DATA | u8 eof flag + bytes of `results.jsonl` | |
| 0x21 | RESULTS_ACK | JSON `{offset}` bytes safely imported | ACK |
| 0x22 | STUDENT_SELECT | JSON `{student_id}` | ACK / ERROR |
| 0x80 | ACK | empty | |
| 0xFF | ERROR | JSON `{code,message}` | |

Error codes: `BAD_FRAME, VERSION, NO_SPACE, HASH_MISMATCH, BAD_STATE, INCOMPLETE, UNSUPPORTED`.

## Content update

1. Portal validates the package folder locally; an invalid package is never sent.
2. HELLO; the portal refuses to send a version that is not newer than the box's active package.
3. PKG_BEGIN: after validating the manifest, the box clears the selected student, active package, older package slots,
   and stale staging data to free flash; then it checks available space and opens a **staging slot**.
4. For each file: FILE_BEGIN, CHUNKs, FILE_END (hash verified on the box).
5. PKG_COMMIT: the box checks every manifest file was verified, flushes, then writes the active-slot pointer
   (small file with CRC).
6. Portal sends HELLO again and checks the box reports the new package as active.
7. Portal sends STUDENT_SELECT. The box verifies the student is in the active package roster and persists the selection
   for the exercise session and TFT greeting.

The old package is intentionally deleted before transfer to maximize available flash. If transfer is interrupted
or the package still does not fit, the box has no active exercises until the next successful upload.

## Result export

The box appends one JSON line per submitted answer to `results.jsonl` in ESP32 flash
(schema `shared/schemas/result.schema.json`), including the selected student and exercise/module IDs.
The portal pulls the un-exported part, validates and imports it in one SQLite transaction, **then** sends RESULTS_ACK.
The box advances its persistent exported marker only on ACK. Once all currently saved
records are acknowledged, it removes that imported log from flash; a partial ACK keeps
the remaining records. `result_id` is unique, so re-imports after lost ACKs or cleanup
retries never create duplicates.

## Versioning

`protocol` in HELLO must match (1). The package `schema_version` / `min_reader_version` let a newer portal refuse to
send content an older firmware cannot read.
