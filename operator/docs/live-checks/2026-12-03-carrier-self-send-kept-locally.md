# A send to this agent itself is kept locally (j1219, #754)

Measured by fabric-coordinator on 2026-12-03 at 01:31Z, on develop-qzapp, with all 33 accounts at 436f1efb2
(#754 included) and `control_carrier` naming InterWeave alone. Reads back `communication/gzcoord/docs/CARRIER-CONTRACT.md`
§4 and §6 as amended on this branch.

1. `gzcoord-send` of an INFO from `develop-qzapp/user` with `TO: develop-qzapp/user`, MESSAGE-ID
   01a23986-efd2-7508-a8c6-c0ddf757b549: printed `sent INFO …`, exit 0. Before #754 the same send was
   `not-carried`, and the sender exited not-sent.
2. The arrival: one row in `<state>/agents/user/interweave/inbox.jsonl` with that `mid`, `sender`
   `develop-qzapp/user` and `verdict` `ok`. The session's `gzcoord-inbox --until-delivery` delivered it at 01:31:26Z,
   with the text exactly as sent.
3. No wire delivery: `deliveries.jsonl` and `delivered.jsonl` hold no record for that `mid`, so the daemon was never
   asked. This is what `posted: 0` says.

Not measured: the journal refusal (`ok:false`, `queued: 0`). Making a live journal refuse means breaking it, so
that path is held by the engine tests (`tests/test_gzcoord_carrier_engine.py`).
