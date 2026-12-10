#!/usr/bin/env python3
"""Query a 旁证票 by ticket number after a late calibration void.

The live command `print-rock-reference` deliberately re-validates and raises
reference_stale once the cited校尺 is void (docs/persistence.md). The ticket
itself and its revision snapshots are retained, so this ledger reconstructs
what the cataloger can still see by ticket number:

  * the signed-out bore number/site, own datum and depth interval;
  * the coverage ratio as reconciled to 0.5 pp at signing time;
  * the ticket/calibration revisions captured at issuance;
  * the current void state and the live re-validation rejection reason;
  * the other bore's photo still matching the query and remaining usable.

It is read-only and uses the application's own domain functions for the live
re-validation and current window ranking.
"""
import argparse
import json
import sqlite3
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from runtime import storage  # noqa: E402
from runtime.errors import BusinessError  # noqa: E402
from domain import brief as brief_domain  # noqa: E402
from domain import reference as reference_domain  # noqa: E402
import scenario as S  # noqa: E402


def load_snapshot(conn, table, record_id, revision=None):
    if revision is None:
        row = conn.execute(
            f"SELECT snapshot, revision, recorded_at FROM {table}_revisions "
            "WHERE record_id=? ORDER BY revision LIMIT 1", (record_id,)
        ).fetchone()
    else:
        row = conn.execute(
            f"SELECT snapshot, revision, recorded_at FROM {table}_revisions "
            "WHERE record_id=? AND revision=?", (record_id, revision)
        ).fetchone()
    if row is None:
        return None
    return {"revision": row["revision"],
            "recorded_at": row["recorded_at"],
            "snapshot": json.loads(row["snapshot"])}


def build_ledger(db_path: str, ticket_id: str) -> dict:
    conn = storage.connect(db_path)
    try:
        ticket = reference_domain.get(conn, ticket_id)  # raises 404 if absent
        signing_ticket_rev = load_snapshot(
            conn, "field_references", ticket_id, revision=1)
        cited_id = ticket["cited_run"]
        survey = None
        survey_row = conn.execute(
            "SELECT * FROM core_surveys WHERE record_id=?", (cited_id,)
        ).fetchone()
        if survey_row is not None:
            survey = dict(survey_row)
        signing_survey = load_snapshot(
            conn, "core_surveys", cited_id, revision=1)
        latest_survey_rev = load_snapshot(
            conn, "core_surveys", cited_id)

        query = brief_domain.get(conn, ticket["brief"])
        origin_core = conn.execute(
            "SELECT * FROM core_slabs WHERE record_id=?", (query["origin"],)
        ).fetchone()
        origin_bore = conn.execute(
            "SELECT * FROM boreholes WHERE record_id=?",
            (origin_core["bore"],)).fetchone()

        # Signed geometry/coverage reconstructed from the revision-1 survey
        # snapshot (the calibration as it was when the ticket was signed).
        signed = None
        if signing_survey is not None:
            snap = signing_survey["snapshot"]
            core_row = conn.execute(
                "SELECT * FROM core_slabs WHERE record_id=?",
                (snap["core"],)).fetchone()
            width = query["finish_cm"] - query["start_cm"]
            left = core_row["top_cm"] + snap["offset_cm"]
            right = core_row["bottom_cm"] + snap["offset_cm"]
            overlap = min(right, query["finish_cm"]) - max(
                left, query["start_cm"])
            units = S.half_point_units(overlap, width)
            bore_row = conn.execute(
                "SELECT * FROM boreholes WHERE record_id=?",
                (core_row["bore"],)).fetchone()
            signed = {
                "bore": bore_row["record_id"],
                "site": bore_row["site"],
                "datum": bore_row["datum"],
                "bore_revision": bore_row["revision"],
                "core": core_row["record_id"],
                "depth_interval_cm_in_bore_datum": [left, right],
                "photo_length_cm": right - left,
                "offset_cm": snap["offset_cm"],
                "residual_cm": snap["residual"],
                "overlap_cm": overlap,
                "retrieval_reported_percent": S.floor_percent(overlap, width),
                "coverage_half_point_at_signing": S.format_half_point(units),
                "survey_revision_at_signing": signing_survey["revision"],
                "signed_recorded_at": signing_survey["recorded_at"],
                "evidence_feature": (
                    "层顶冲刷面，核实上界划法" if cited_id == S.NORTH_SURVEY
                    else "层底矿化带，识别矿化起始层"
                    if cited_id == S.SOUTH_SURVEY else None),
            }

        # What the live ticket read says now (the app re-validates constraints).
        live_check = {"command": "print-rock-reference", "ok": True}
        try:
            resolved = reference_domain.resolve(conn, {"record_id": ticket_id},
                                               "viewer")
            live_check["result"] = resolved
        except BusinessError as error:
            live_check = {"command": "print-rock-reference", "ok": False,
                          "status": error.status, "code": error.code,
                          "detail": str(error)}

        # Current ranking for the same query: the survivor(s) still usable.
        current_matches = brief_domain.windows(conn, query)
        survivors = []
        for cand in current_matches:
            width = query["finish_cm"] - query["start_cm"]
            overlap = max(0, min(cand["interval"][1], query["finish_cm"])
                          - max(cand["interval"][0], query["start_cm"]))
            units = S.half_point_units(overlap, width)
            core_row = conn.execute(
                "SELECT bore FROM core_slabs WHERE record_id=?",
                (cand["core"],)).fetchone()
            survivors.append({
                "survey": cand["survey"],
                "core": cand["core"],
                "bore": core_row["bore"] if core_row else None,
                "interval_cm": cand["interval"],
                "residual_cm": cand["residual"],
                "retrieval_reported_percent": cand["overlap_percent"],
                "coverage_half_point": S.format_half_point(units),
                "survey_revision": cand["survey_revision"],
                "still_usable": cand["survey"] != cited_id,
            })

        ticket_history = conn.execute(
            "SELECT revision, recorded_at FROM field_references_revisions "
            "WHERE record_id=? ORDER BY revision", (ticket_id,)).fetchall()
        survey_history = conn.execute(
            "SELECT revision, recorded_at FROM core_surveys_revisions "
            "WHERE record_id=? ORDER BY revision", (cited_id,)).fetchall()

        return {
            "ticket_number": ticket_id,
            "ticket_record": dict(ticket),
            "ticket_revision": ticket["revision"],
            "ticket_signing_snapshot": signing_ticket_rev,
            "signed_evidence": signed,
            "cited_survey_current": survey,
            "cited_survey_latest_revision_snapshot": latest_survey_rev,
            "void_record": (
                None if survey is None or survey["status"] != "void"
                else {"status": "void", "current_revision": survey["revision"],
                      "voided_at": (latest_survey_rev or {}).get("recorded_at")}),
            "this_image_can_testify": bool(
                survey is not None and survey["status"] == "analyzed"),
            "live_revalidation": live_check,
            "query": {"record_id": query["record_id"],
                      "window_cm": [query["start_cm"], query["finish_cm"]]},
            "remaining_usable_photos": survivors,
            "other_bore_still_usable": any(
                p["survey"] == S.SOUTH_SURVEY and p["still_usable"]
                for p in survivors) if cited_id == S.NORTH_SURVEY else any(
                p["survey"] == S.NORTH_SURVEY and p["still_usable"]
                for p in survivors),
            "ticket_history_revisions": [dict(r) for r in ticket_history],
            "cited_survey_history_revisions": [dict(r) for r in survey_history],
        }
    finally:
        conn.close()


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db", default=str(S.DEFAULT_DB))
    parser.add_argument("--ticket", default=S.TICKET_ID)
    parser.add_argument("--out", default=None)
    args = parser.parse_args(argv)
    ledger = build_ledger(args.db, args.ticket)
    text = json.dumps(ledger, ensure_ascii=False, indent=2, sort_keys=True)
    if args.out:
        Path(args.out).write_text(text + "\n", encoding="utf-8")
    print(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
