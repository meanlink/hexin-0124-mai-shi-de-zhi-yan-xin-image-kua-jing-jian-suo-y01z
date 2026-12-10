#!/usr/bin/env python3
"""Load the 北孔/南孔 scenario into the application's SQLite store.

All writes go through the domain handlers (the same validators, foreign keys
and revision triggers used by the CLI/HTTP path), inside one transaction.
The dataset contains exactly the scenario described in the brief:

  * one anonymous reference well with the 200 cm shale layer [1000,1200];
  * 北孔: a 121 cm top-anchored photo segment [1000,1121], residual 2 cm;
  * 南孔: a 121 cm bottom-anchored photo segment [1079,1200], residual 2 cm;
  * 510 further same-lithology outer-hole calibration records whose segments
    all lie outside [1000,1200];
  * one cross-well query J-REF-2M (min overlap 60%, tolerance 2 cm).

The ticket and the late void are performed by run_workflow.sh through the
real CLI dispatch path, so this loader only builds the records.
"""
import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from runtime import storage  # noqa: E402
from domain import bore, core, survey, brief  # noqa: E402
import scenario as S  # noqa: E402


def build(db_path: str, reset: bool) -> dict:
    db = Path(db_path)
    if reset and db.exists():
        for suffix in ("", "-wal", "-shm"):
            victim = Path(str(db) + suffix)
            if victim.exists():
                victim.unlink()

    conn = storage.connect(str(db))
    try:
        # Direct handler calls participate in this single transaction; the
        # domain functions themselves never commit.
        def put(handler, body):
            return handler(conn, body, "admin")

        put(bore.create, {
            "record_id": S.REF_BORE, "site": S.REF_SITE,
            "final_cm": 18000, "collar_cm": 160,
            "datum": "kelly", "condition": "charted",
        })
        put(core.create, {
            "record_id": S.REF_CORE, "bore": S.REF_BORE,
            "top_cm": S.LAYER_TOP_CM, "bottom_cm": S.LAYER_BOTTOM_CM,
            "recovery": 90, "rock": "shale",
        })

        put(bore.create, {
            "record_id": S.NORTH_BORE, "site": S.NORTH_SITE,
            "final_cm": 18000, "collar_cm": 160,
            "datum": "kelly", "condition": "charted",
        })
        put(core.create, {
            "record_id": S.NORTH_CORE, "bore": S.NORTH_BORE,
            "top_cm": S.NORTH_INTERVAL[0], "bottom_cm": S.NORTH_INTERVAL[1],
            "recovery": 90, "rock": "shale",
        })
        put(survey.create, {
            "record_id": S.NORTH_SURVEY, "core": S.NORTH_CORE,
            "offset_cm": 0, "residual": S.RESIDUAL_CM,
            "tile_px": S.TILE_PX, "method": "staff", "status": "analyzed",
        })

        put(bore.create, {
            "record_id": S.SOUTH_BORE, "site": S.SOUTH_SITE,
            "final_cm": 18000, "collar_cm": 160,
            "datum": "kelly", "condition": "charted",
        })
        put(core.create, {
            "record_id": S.SOUTH_CORE, "bore": S.SOUTH_BORE,
            "top_cm": S.SOUTH_INTERVAL[0], "bottom_cm": S.SOUTH_INTERVAL[1],
            "recovery": 90, "rock": "shale",
        })
        put(survey.create, {
            "record_id": S.SOUTH_SURVEY, "core": S.SOUTH_CORE,
            "offset_cm": 0, "residual": S.RESIDUAL_CM,
            "tile_px": S.TILE_PX, "method": "staff", "status": "analyzed",
        })

        for k in range(S.DECOY_COUNT):
            i = k + 1
            top = S.DECOY_TOP_START + k * S.DECOY_STRIDE_CM
            bottom = top + S.DECOY_SPAN_CM
            put(bore.create, {
                "record_id": S.DECOY_BORES[k], "site": f"外孔-{i:04d}",
                "final_cm": 18000, "collar_cm": 160,
                "datum": "kelly", "condition": "charted",
            })
            put(core.create, {
                "record_id": S.DECOY_CORES[k], "bore": S.DECOY_BORES[k],
                "top_cm": top, "bottom_cm": bottom,
                "recovery": 90, "rock": "shale",
            })
            put(survey.create, {
                "record_id": S.DECOY_SURVEYS[k], "core": S.DECOY_CORES[k],
                "offset_cm": 0, "residual": S.RESIDUAL_CM,
                "tile_px": S.TILE_PX, "method": "staff", "status": "analyzed",
            })

        put(brief.create, {
            "record_id": S.QUERY_ID, "origin": S.REF_CORE,
            "start_cm": S.LAYER_TOP_CM, "finish_cm": S.LAYER_BOTTOM_CM,
            "target_rock": "shale",
            "min_overlap": S.MIN_OVERLAP_PCT, "tolerance": S.TOLERANCE_CM,
        })
        conn.commit()

        counts = {
            table: conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
            for table in ("boreholes", "core_slabs", "core_surveys",
                           "cross_bore_briefs", "field_references",
                           "service_events", "service_replies")
        }
        analyzed = conn.execute(
            "SELECT COUNT(*) FROM core_surveys WHERE status='analyzed'"
        ).fetchone()[0]
        return {
            "database": str(db.resolve()),
            "reset": reset,
            "counts": counts,
            "analyzed_surveys": analyzed,
            "expected_surveys": S.TOTAL_VALID_SURVEYS,
            "window_cm": [S.LAYER_TOP_CM, S.LAYER_BOTTOM_CM],
            "north_interval_cm": S.NORTH_INTERVAL,
            "south_interval_cm": S.SOUTH_INTERVAL,
            "decoy_range_cm": [
                S.DECOY_TOP_START,
                S.DECOY_TOP_START + (S.DECOY_COUNT - 1) * S.DECOY_STRIDE_CM
                + S.DECOY_SPAN_CM,
            ],
        }
    finally:
        conn.close()


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db", default=str(S.DEFAULT_DB))
    parser.add_argument("--reset", action="store_true",
                        help="delete the database file before loading")
    args = parser.parse_args(argv)
    print(json.dumps(build(args.db, args.reset), ensure_ascii=False, indent=2,
                     sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
