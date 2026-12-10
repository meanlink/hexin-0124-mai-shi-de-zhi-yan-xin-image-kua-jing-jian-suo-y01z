"""照片比例校尺."""
import json

from runtime.errors import BusinessError


def get(conn, record_id):
    if type(record_id) is not str or not record_id:
        raise BusinessError("Missing record ID", 400, code="input")
    row = conn.execute(
        "SELECT * FROM core_surveys WHERE record_id=?",
        (record_id,),
    ).fetchone()
    if row is None:
        raise BusinessError("Unknown 照片比例校尺", 404, code="not_found")
    return dict(row)


def list_records(conn, body, role):
    limit = body.get("limit", 25)
    after = body.get("after", "")
    if type(limit) is not int or not 1 <= limit <= 100:
        raise BusinessError("limit must be an integer between 1 and 100", 400, code="input")
    if type(after) is not str or len(after) > 64:
        raise BusinessError("after must be a record ID", 400, code="input")
    criterion = body.get('core')
    if 'core' in body:
        if type(criterion) is not str:
            raise BusinessError("core has an invalid value for its filter", 400, code="input")
        rows = conn.execute('SELECT * FROM core_surveys WHERE "core"=? AND record_id>? ORDER BY record_id LIMIT ?', (criterion, after, limit + 1)).fetchall()
    else:
        rows = conn.execute(
            "SELECT * FROM core_surveys WHERE record_id>? ORDER BY record_id LIMIT ?",
            (after, limit + 1),
        ).fetchall()
    return {"items": [dict(row) for row in rows[:limit]],
            "next": rows[limit - 1]["record_id"] if len(rows) > limit else None}


def history(conn, body, role):
    current = get(conn, body.get("record_id"))
    since, limit = body.get("after_revision", 0), body.get("limit", 25)
    if type(since) is not int or not 0 <= since <= current["revision"]:
        raise BusinessError("Revision cursor is out of range", 400, code="input")
    if type(limit) is not int or not 1 <= limit <= 100:
        raise BusinessError("History limit must be in 1–100", 400, code="input")
    rows = conn.execute(
        "SELECT revision,snapshot,recorded_at FROM core_surveys_revisions "
        "WHERE record_id=? AND revision>? ORDER BY revision LIMIT ?",
        (current["record_id"], since, limit + 1),
    ).fetchall()
    return {
        "record_id": current["record_id"], "revision": current["revision"],
        "history": [{"revision": row["revision"], "recorded_at": row["recorded_at"],
                      "snapshot": json.loads(row["snapshot"])} for row in rows[:limit]],
        "next_revision": rows[limit - 1]["revision"] if len(rows) > limit else None,
    }


def create(conn, body, role):
    record_id = body.get("record_id")
    if type(record_id) is not str or not 1 <= len(record_id.strip()) <= 64:
        raise BusinessError("record_id must identify the source record", 400, code="input")
    record_id = record_id.strip()
    core = body.get('core')
    if type(core) is not str or not conn.execute(
        "SELECT 1 FROM core_slabs WHERE record_id=?", (core,),
    ).fetchone():
        raise BusinessError("Unknown core", 422, code="reference")
    offset_cm = body.get('offset_cm')
    if type(offset_cm) is not int or not -200 <= offset_cm <= 200:
        raise BusinessError("offset_cm must be an integer in -200–200", 400, code="input")
    residual = body.get('residual')
    if type(residual) is not int or not 0 <= residual <= 50:
        raise BusinessError("residual must be an integer in 0–50", 400, code="input")
    tile_px = body.get('tile_px')
    if type(tile_px) is not int or not 100 <= tile_px <= 100000:
        raise BusinessError("tile_px must be an integer in 100–100000", 400, code="input")
    method = body.get('method')
    if method not in ('staff', 'lead'):
        raise BusinessError("method is outside its supported vocabulary", 400, code="input")
    status = body.get('status')
    if status not in ('analyzed', 'void'):
        raise BusinessError("status is outside its supported vocabulary", 400, code="input")
    values = dict(core=core, offset_cm=offset_cm, residual=residual, tile_px=tile_px, method=method, status=status)
    previous = conn.execute("SELECT * FROM core_surveys WHERE record_id=?", (record_id,)).fetchone()
    if previous:
        if any(previous[key] != value for key, value in values.items()):
            raise BusinessError("Record ID already identifies different data", code="duplicate")
        return dict(previous)
    validate(conn, values)
    conn.execute(
        'INSERT INTO core_surveys ("record_id", "core", "offset_cm", "residual", "tile_px", "method", "status") VALUES (?, ?, ?, ?, ?, ?, ?)',
        (record_id, core, offset_cm, residual, tile_px, method, status),
    )
    return get(conn, record_id)


from domain import core

def validate(conn,value):
    block = core.get(conn,value['core'])
    if value['status']!='analyzed' or value['residual']>20:
        raise BusinessError('Re-scan before registering this scale',422,code='quality')
    if block['top_cm']+value['offset_cm']<0:
        raise BusinessError('Scale crosses original zero depth',422,code='offset')
    if value['tile_px']<(block['bottom_cm']-block['top_cm']):
        raise BusinessError('Tile needs at least one pixel per cm',422,code='resolution')

def pixel_window(conn,body,role):
    tile = get(conn,body.get('record_id'))
    block = core.get(conn,tile['core'])
    core.coverage(conn,{'record_id':tile['core']},role)
    if tile['status']!='analyzed':
        raise BusinessError('Calibration was voided after a rescan',code='tile')
    depth=body.get('depth')
    left=block['top_cm']+tile['offset_cm']
    span=block['bottom_cm']-block['top_cm']
    if type(depth) is not int or not left<=depth<left+span:
        raise BusinessError('Pick a depth inside the calibrated range',422,code='depth')
    center=(depth-left)*tile['tile_px']//span
    radius=(tile['residual']*tile['tile_px']+span-1)//span
    return {'pixel_interval':[max(0,center-radius),min(tile['tile_px']-1,center+radius)],
            'span_cm':[left,left+span],'survey_revision':tile['revision']}


def change(conn, body, role):
    current = get(conn, body.get('record_id'))
    revision = body.get('expected')
    if type(revision) is not int or revision != current['revision']:
        raise BusinessError('Source revision does not match', code='stale')
    if current['status'] == 'void':
        return current
    if current['status'] != 'analyzed':
        raise BusinessError('This state does not allow the transition', code='state')
    conn.execute('UPDATE core_surveys SET status=?,revision=revision+1 WHERE record_id=?',
                 ('void', current['record_id']))
    return get(conn, current['record_id'])
