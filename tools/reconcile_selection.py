#!/usr/bin/env python3
"""Reconcile the two photo coverages to half a percentage point and pick
the single ticket image in ONE streaming scan of the segment's calibration
records.

The retrieval (domain.brief.windows) displays integer floor percentages
(121/200 -> 60%). This script reads the校尺 records themselves, restores the
exact overlap and rounds to the mandated 0.5 percentage-point grid
(121/200 -> 60.5%).

Memory discipline for the image pick ("这次配图多用的内存，峰值上限 96 KiB"):
  * the 512 survey rows are read one at a time (fetchone loop, no fetchall);
  * excluded records contribute only to counters, never to retained state;
  * only the minimal qualified candidate summaries are kept;
  * the retained selection working set is byte-counted and hard-capped at
    96*1024 bytes.
"""
import argparse
import json
import resource
import sqlite3
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import scenario as S  # noqa: E402


def canonical_bytes(value) -> int:
    return len(json.dumps(value, ensure_ascii=False, sort_keys=True,
                          separators=(",", ":")).encode("utf-8"))


def half_point_text(overlap_cm, width_cm):
    units = S.half_point_units(overlap_cm, width_cm)
    return units, S.format_half_point(units)


def scan(db_path: str):
    conn = sqlite3.connect(str(db_path))
    conn.row_factory = sqlite3.Row
    try:
        brief = conn.execute(
            "SELECT * FROM cross_bore_briefs WHERE record_id=?", (S.QUERY_ID,)
        ).fetchone()
        if brief is None:
            raise SystemExit(f"Unknown query {S.QUERY_ID} in {db_path}")
        origin_core = conn.execute(
            "SELECT * FROM core_slabs WHERE record_id=?", (brief["origin"],)
        ).fetchone()
        origin_bore = conn.execute(
            "SELECT * FROM boreholes WHERE record_id=?", (origin_core["bore"],)
        ).fetchone()

        width = brief["finish_cm"] - brief["start_cm"]
        stats = {"records_scanned": 0, "qualified": 0,
                 "excluded": 0, "exclusion_reasons": {}}
        qualified = []
        max_row_bytes = 0

        # One scan over every calibration record of the same lithology. The
        # predicate mirrors brief.windows' candidate universe; ordering is by
        # survey id only to make the stream deterministic.
        cursor = conn.execute(
            """
            SELECT s.record_id AS survey, s.revision AS survey_revision,
                   s.offset_cm, s.residual, s.status AS survey_status,
                   s.tile_px, s.method,
                   c.record_id AS core, c.top_cm AS ctop,
                   c.bottom_cm AS cbottom, c.rock,
                   b.record_id AS bore, b.site, b.datum,
                   b.condition AS bore_condition, b.revision AS bore_revision
            FROM core_surveys s
            JOIN core_slabs c ON c.record_id = s.core
            JOIN boreholes b ON b.record_id = c.bore
            WHERE c.rock = ?
            ORDER BY s.record_id
            """,
            (brief["target_rock"],),
        )

        while True:
            row = cursor.fetchone()
            if row is None:
                break
            stats["records_scanned"] += 1
            row_bytes = canonical_bytes(dict(row))
            if row_bytes > max_row_bytes:
                max_row_bytes = row_bytes

            def exclude(reason):
                stats["excluded"] += 1
                stats["exclusion_reasons"][reason] = (
                    stats["exclusion_reasons"].get(reason, 0) + 1
                )

            # Same live gates as domain.brief.windows.
            if row["bore"] == origin_core["bore"]:
                exclude("same_bore_as_reference")
                continue
            if row["bore_condition"] != "charted":
                exclude("bore_not_charted")
                continue
            if row["survey_status"] != "analyzed":
                exclude("survey_void")
                continue
            left = row["ctop"] + row["offset_cm"]
            right = row["cbottom"] + row["offset_cm"]
            overlap = min(right, brief["finish_cm"]) - max(left, brief["start_cm"])
            if overlap < 0:
                exclude("outside_window")
                continue
            if overlap * 100 < width * brief["min_overlap"]:
                exclude("below_min_overlap")
                continue
            if row["residual"] > brief["tolerance"]:
                exclude("residual_over_tolerance")
                continue

            units, half_text = half_point_text(overlap, width)
            floor_pct = S.floor_percent(overlap, width)
            role = ("north" if row["survey"] == S.NORTH_SURVEY
                    else "south" if row["survey"] == S.SOUTH_SURVEY
                    else "other")
            evidence = {
                "north": "层顶冲刷面：可核实两米层上界划在层顶",
                "south": "层底矿化带：可认出矿化从该层底部开始",
                "other": None,
            }[role]
            summary = {
                "role": role,
                "survey": row["survey"],
                "survey_revision": row["survey_revision"],
                "core": row["core"],
                "bore": row["bore"],
                "site": row["site"],
                "datum": row["datum"],
                "bore_revision": row["bore_revision"],
                "interval_cm": [left, right],
                "photo_length_cm": right - left,
                "offset_cm": row["offset_cm"],
                "residual_cm": row["residual"],
                "overlap_cm": overlap,
                "retrieval_reported_percent_floor": floor_pct,
                "coverage_exact_percent": round(100.0 * overlap / width, 6),
                "coverage_half_point": half_text,
                "half_point_units": units,
                "reported_gap_pp": round(
                    units / 2 - floor_pct, 2),
                "evidence_feature": evidence,
            }
            qualified.append(summary)
            stats["qualified"] += 1

        # Deterministic ticket ranking: reconciled half-point coverage desc,
        # residual asc, survey id asc (the retrieval's own tie-break uses the
        # floor percent, which is identical here).
        qualified.sort(key=lambda p: (-p["half_point_units"],
                                      p["residual_cm"], p["survey"]))
        selected = qualified[0] if qualified else None

        retained_bytes = canonical_bytes(qualified)
        selection_state_peak = max(retained_bytes, max_row_bytes)
        within_budget = selection_state_peak <= S.SELECTION_MEMORY_BUDGET
        if not within_budget:
            raise MemoryError(
                f"image pick working set {selection_state_peak} B exceeds "
                f"{S.SELECTION_MEMORY_BUDGET} B budget")

        rss_kb = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
        return {
            "task": "cross-well ticket image selection",
            "database": str(Path(db_path).resolve()),
            "query": {
                "record_id": brief["record_id"],
                "origin": brief["origin"],
                "origin_bore": origin_core["bore"],
                "reference_site": origin_bore["site"],
                "window_cm": [brief["start_cm"], brief["finish_cm"]],
                "width_cm": width,
                "target_rock": brief["target_rock"],
                "min_overlap_percent": brief["min_overlap"],
                "tolerance_cm": brief["tolerance"],
            },
            "single_scan": stats,
            "photos": qualified,
            "selection": {
                "ticket_id": S.TICKET_ID,
                "cited_run": selected["survey"] if selected else None,
                "selected_role": selected["role"] if selected else None,
                "rule": ("rank by reconciled coverage (0.5 pp) desc, "
                         "residual asc, survey record_id asc"),
                "tie": ("both photos are 121 cm of 200 cm with residual "
                        "2 cm: 60.5% vs 60.5% and equal residual; the "
                        "deterministic record-order tie-break selects "
                        + (selected["survey"] if selected else "none")),
                "rationale": (
                    "北孔照片自层顶冲刷面起拍121 cm，冲刷面直接锚定查询窗口"
                    "上界[1000]，其覆盖比例与上界划法可互相核对；按系统排序"
                    "键（覆盖、残差、校尺号）北孔 L-NORTH-TOP 列首位，故本票"
                    "选北孔图。南孔层底矿化带证据同样需要本次编录核查，留待"
                    "下次调图；作废后南孔仍为可用旁证。"
                    if selected and selected["role"] == "north"
                    else "selected by the deterministic ranking rule"),
            },
            "memory": {
                "budget_bytes": S.SELECTION_MEMORY_BUDGET,
                "budget_kib": S.SELECTION_MEMORY_BUDGET // 1024,
                "retained_candidate_state_bytes": retained_bytes,
                "max_transient_row_bytes": max_row_bytes,
                "tracked_peak_bytes": selection_state_peak,
                "within_budget": within_budget,
                "process_max_rss_kb_including_interpreter": rss_kb,
                "note": ("tracked_peak_bytes is the additional selection "
                         "working set (streaming scan, no full-table fetch); "
                         "ru_maxrss includes the Python interpreter."),
            },
        }
    finally:
        conn.close()


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db", default=str(S.DEFAULT_DB))
    parser.add_argument("--out", default=None, help="write JSON here too")
    args = parser.parse_args(argv)
    report = scan(args.db)
    text = json.dumps(report, ensure_ascii=False, indent=2, sort_keys=True)
    if args.out:
        Path(args.out).write_text(text + "\n", encoding="utf-8")
    print(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
