"""Canonical parameters for the 北孔/南孔 two-metre shale ticket scenario.

Every number here is taken from the cataloging brief and is shared by the
loader, the streaming reconciliation, the ticket ledger and the state
verifier so the whole workflow stays on one set of coordinates.
"""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_DB = ROOT / "data" / "service.sqlite3"
OUT_DIR = ROOT / "out"

# The reference well's two-metre shale layer, registered in cm.
REF_BORE = "BH-REF-ANON"
REF_SITE = "匿名参考井"
REF_CORE = "C-REF-SHALE-200"
LAYER_TOP_CM = 1000
LAYER_BOTTOM_CM = 1200  # exactly 200 cm = 2 m
LAYER_WIDTH_CM = LAYER_BOTTOM_CM - LAYER_TOP_CM

QUERY_ID = "J-REF-2M"
MIN_OVERLAP_PCT = 60          # retrieval threshold that still admits 60.5%
TOLERANCE_CM = 2              # both re-measurement residuals are 2 cm

# The two photographed wells.
NORTH_BORE = "BH-NORTH"
NORTH_SITE = "北孔·岭北"
NORTH_CORE = "C-NORTH-TOP121"
NORTH_SURVEY = "L-NORTH-TOP"
NORTH_PHOTO_CM = 121           # shot from the layer top downward
NORTH_INTERVAL = [LAYER_TOP_CM, LAYER_TOP_CM + NORTH_PHOTO_CM]  # [1000,1121]

SOUTH_BORE = "BH-SOUTH"
SOUTH_SITE = "南孔·岭南"
SOUTH_CORE = "C-SOUTH-BOT121"
SOUTH_SURVEY = "L-SOUTH-BOT"
SOUTH_PHOTO_CM = 121           # shot from the layer bottom upward
SOUTH_INTERVAL = [LAYER_BOTTOM_CM - SOUTH_PHOTO_CM, LAYER_BOTTOM_CM]  # [1079,1200]

RESIDUAL_CM = 2
TILE_PX = 1600
REVIEWER = "编录员"
TICKET_ID = "E-REF-2M-01"
ISSUE_KEY = "RK-E-REF-2M-01-ISSUE"
MAX_RESIDUAL = 2               # strictest gate matching the measured residual

# 510 same-lithology outer-hole calibration records, all outside the 2 m layer.
DECOY_COUNT = 510
DECOY_BORES = [f"BH-OUT-{i:04d}" for i in range(1, DECOY_COUNT + 1)]
DECOY_CORES = [f"C-OUT-{i:04d}" for i in range(1, DECOY_COUNT + 1)]
DECOY_SURVEYS = [f"L-OUT-{i:04d}" for i in range(1, DECOY_COUNT + 1)]
# Packed below the layer: k-th segment is [2000+30k, 2020+30k]; the last ends
# at 17290 cm, inside the 18000 cm drilling log, and every one is >1200 cm.
DECOY_TOP_START = 2000
DECOY_STRIDE_CM = 30
DECOY_SPAN_CM = 20

TOTAL_VALID_SURVEYS = 2 + DECOY_COUNT  # 512 at query time
SELECTION_MEMORY_BUDGET = 96 * 1024    # peak extra working memory for the pick


def half_point_units(overlap_cm, width_cm=LAYER_WIDTH_CM):
    """Coverage in half-percentage-point units, rounded to the nearest 0.5 pp.

    One unit is 0.5 percentage point, so exact units = 200*overlap/width.
    Uses integer half-up rounding (no floating point).
    """
    return (2 * 200 * overlap_cm + width_cm) // (2 * width_cm)


def format_half_point(units):
    return f"{units // 2}.{'5' if units % 2 else '0'}%"


def floor_percent(overlap_cm, width_cm=LAYER_WIDTH_CM):
    """The retrieval's integer display: 100*overlap//width (truncation)."""
    return 100 * overlap_cm // width_cm
