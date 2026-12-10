#!/usr/bin/env python3
"""Assert the completed ticket scenario against the brief.

This is the machine-checkable acceptance list for the workflow. It reads the
persistent application database (the same store the CLI used) and verifies:

  * 513 bores / 513 core segments / exactly 512 same-lithology校尺 records;
  * the two featured photos are 121 cm, residual 2, cover 60.5% (half point),
    with the retrieval's floor display at 60%;
  * the other 510 calibration segments lie wholly outside the 2 m window;
  * one ticket exists for E-REF-2M-01 citing the chosen North image, with a
    single signing revision and unchanged citation after retries;
  * the late void moved L-NORTH-TOP to status=void at revision 2 while the
    South photo stays analyzed and still ranks for the query;
  * the idempotency reply for the issue key preserves the signed outcome.
"""
import argparse
import json
import sqlite3
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import scenario as S  # noqa: E402


class Checks:
    def __init__(self):
        self.failures = []
        self.passes = 0

    def expect(self, condition, label, detail=None):
        if condition:
            self.passes += 1
            print(f"PASS  {label}")
        else:
            self.failures.append((label, detail))
            print(f"FAIL  {label}  {detail if detail is not None else ''}")

    def section(self, title):
        print(f"\n== {title} ==")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db", default=str(S.DEFAULT_DB))
    args = parser.parse_args(argv)
    db = Path(args.db)
    chk = Checks()
    chk.expect(db.exists(), f"database exists at {db}")
    if not db.exists():
        print(json.dumps({"ok": False, "failures": ["missing database"]},
                         ensure_ascii=False))
        return 1

    conn = sqlite3.connect(str(db))
    conn.row_factory = sqlite3.Row
    try:
        def one(sql, params=()):
            return conn.execute(sql, params).fetchone()

        def scalar(sql, params=()):
            row = one(sql, params)
            return row[0] if row else None

        chk.section("scale and population")
        chk.expect(scalar("SELECT COUNT(*) FROM boreholes") == 513,
                   "513 bore records (reference + north + south + 510 outer)",
                   scalar("SELECT COUNT(*) FROM boreholes"))
        chk.expect(scalar("SELECT COUNT(*) FROM core_slabs") == 513,
                   "513 core photo segments",
                   scalar("SELECT COUNT(*) FROM core_slabs"))
        chk.expect(scalar("SELECT COUNT(*) FROM core_surveys") == 512,
                   "512 calibration records total",
                   scalar("SELECT COUNT(*) FROM core_surveys"))
        chk.expect(
            scalar("SELECT COUNT(*) FROM core_surveys s JOIN core_slabs c "
                   "ON c.record_id=s.core WHERE c.rock='shale'") == 512,
            "all 512 calibrations are same lithology (shale)")

        chk.section("two featured photos and half-point coverage")
        for survey_id, interval, role in (
                (S.NORTH_SURVEY, S.NORTH_INTERVAL, "北孔"),
                (S.SOUTH_SURVEY, S.SOUTH_INTERVAL, "南孔")):
            sv = one("SELECT * FROM core_surveys WHERE record_id=?",
                     (survey_id,))
            core = one("SELECT * FROM core_slabs WHERE record_id=?",
                       (sv["core"],)) if sv else None
            chk.expect(sv is not None, f"{role} survey {survey_id} exists")
            if sv and core:
                left = core["top_cm"] + sv["offset_cm"]
                right = core["bottom_cm"] + sv["offset_cm"]
                overlap = min(right, S.LAYER_BOTTOM_CM) - max(
                    left, S.LAYER_TOP_CM)
                units = S.half_point_units(overlap)
                chk.expect((left, right) == tuple(interval),
                           f"{role} calibrated interval {interval}",
                           [left, right])
                chk.expect(right - left == 121,
                           f"{role} photo length is 121 cm", right - left)
                chk.expect(sv["residual"] == 2,
                           f"{role} re-measurement residual is 2 cm",
                           sv["residual"])
                chk.expect(S.floor_percent(overlap) == 60,
                           f"{role} retrieval floor report is 60%")
                chk.expect(S.format_half_point(units) == "60.5%",
                           f"{role} reconciled coverage is 60.5% to half pp",
                           S.format_half_point(units))
                chk.expect(units / 2 - 60 == 0.5,
                           f"{role} reported value is exactly 0.5 pp low")

        chk.section("510 decoys outside the two metres")
        outside = 0
        for k in range(S.DECOY_COUNT):
            sid = S.DECOY_SURVEYS[k]
            sv = one("SELECT s.*, c.top_cm AS ct, c.bottom_cm AS cb, "
                     "s.offset_cm AS off FROM core_surveys s "
                     "JOIN core_slabs c ON c.record_id=s.core "
                     "WHERE s.record_id=?", (sid,))
            if sv is None:
                continue
            left = sv["ct"] + sv["off"]
            right = sv["cb"] + sv["off"]
            if right <= S.LAYER_TOP_CM or left >= S.LAYER_BOTTOM_CM:
                outside += 1
        chk.expect(outside == 510,
                   "all 510 remaining calibrations lie outside [1000,1200]",
                   outside)

        chk.section("query and ticket")
        q = one("SELECT * FROM cross_bore_briefs WHERE record_id=?",
                (S.QUERY_ID,))
        chk.expect(q is not None and q["start_cm"] == 1000
                   and q["finish_cm"] == 1200 and q["min_overlap"] == 60
                   and q["tolerance"] == 2,
                   "query J-REF-2M is the 200 cm shale window with gates 60/2",
                   dict(q) if q else None)
        t = one("SELECT * FROM field_references WHERE record_id=?",
                (S.TICKET_ID,))
        chk.expect(t is not None, f"ticket {S.TICKET_ID} exists")
        if t:
            chk.expect(t["cited_run"] == S.NORTH_SURVEY,
                       "ticket cites the selected North image",
                       t["cited_run"])
            chk.expect(t["brief"] == S.QUERY_ID and t["max_residual"] == 2
                       and t["reviewer"] == S.REVIEWER,
                       "ticket keeps brief/reviewer/max_residual signed")
            chk.expect(t["revision"] == 1,
                       "ticket revision stays 1 after retries",
                       t["revision"])
            rev_count = scalar(
                "SELECT COUNT(*) FROM field_references_revisions "
                "WHERE record_id=?", (S.TICKET_ID,))
            chk.expect(rev_count == 1, "ticket has exactly one signing revision",
                       rev_count)

        chk.section("late void and surviving bore")
        north = one("SELECT * FROM core_surveys WHERE record_id=?",
                    (S.NORTH_SURVEY,))
        chk.expect(north is not None and north["status"] == "void"
                   and north["revision"] == 2,
                   "ticketed North calibration is void at revision 2",
                   dict(north) if north else None)
        nrev = scalar("SELECT COUNT(*) FROM core_surveys_revisions "
                       "WHERE record_id=?", (S.NORTH_SURVEY,))
        chk.expect(nrev == 2, "North survey has insert + void revisions", nrev)
        south = one("SELECT * FROM core_surveys WHERE record_id=?",
                    (S.SOUTH_SURVEY,))
        chk.expect(south is not None and south["status"] == "analyzed"
                   and south["revision"] == 1,
                   "South calibration remains analyzed at revision 1",
                   dict(south) if south else None)
        # Direct overlap/gate check for the two featured photos after void.
        surviving_featured = []
        for sid, interval in ((S.NORTH_SURVEY, S.NORTH_INTERVAL),
                              (S.SOUTH_SURVEY, S.SOUTH_INTERVAL)):
            sv = one("SELECT * FROM core_surveys WHERE record_id=?", (sid,))
            if sv and sv["status"] == "analyzed":
                core = one("SELECT * FROM core_slabs WHERE record_id=?",
                           (sv["core"],))
                left = core["top_cm"] + sv["offset_cm"]
                right = core["bottom_cm"] + sv["offset_cm"]
                ov = min(right, 1200) - max(left, 1000)
                if ov * 100 >= 200 * 60 and sv["residual"] <= 2:
                    surviving_featured.append(sid)
        chk.expect(surviving_featured == [S.SOUTH_SURVEY],
                   "after the void only the South photo still passes the "
                   "query gates and is usable", surviving_featured)

        chk.section("idempotent issuance reply")
        reply = one("SELECT request_digest, result FROM service_replies "
                    "WHERE operation='file-rock-reference' AND role='operator' "
                    "AND request_key=?", (S.ISSUE_KEY,))
        chk.expect(reply is not None,
                   f"idempotency reply stored for key {S.ISSUE_KEY}")
        if reply:
            cached = json.loads(reply["result"])
            chk.expect(cached.get("record_id") == S.TICKET_ID
                       and cached.get("cited_run") == S.NORTH_SURVEY
                       and cached.get("revision") == 1,
                       "cached retry returns the original signed ticket, "
                       "no replacement image", cached)
        ticket_rows = scalar(
            "SELECT COUNT(*) FROM field_references WHERE record_id=?",
            (S.TICKET_ID,))
        chk.expect(ticket_rows == 1, "exactly one ticket row (no duplicate)",
                   ticket_rows)

        chk.section("database integrity")
        integrity = scalar("PRAGMA integrity_check")
        chk.expect(integrity == "ok", "SQLite integrity_check ok", integrity)
    finally:
        conn.close()

    print(f"\n{chk.passes} checks passed, {len(chk.failures)} failed")
    if chk.failures:
        print(json.dumps({"ok": False,
                          "failures": [{"label": l, "detail": d}
                                       for l, d in chk.failures]},
                         ensure_ascii=False, indent=2))
        return 1
    print(json.dumps({"ok": True, "checks": chk.passes}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
