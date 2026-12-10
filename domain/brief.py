"""跨井旁证条件."""
import json

from runtime.errors import BusinessError


def get(conn, record_id):
    if type(record_id) is not str or not record_id:
        raise BusinessError("Missing record ID", 400, code="input")
    row = conn.execute(
        "SELECT * FROM cross_bore_briefs WHERE record_id=?",
        (record_id,),
    ).fetchone()
    if row is None:
        raise BusinessError("Unknown 跨井旁证条件", 404, code="not_found")
    return dict(row)


def list_records(conn, body, role):
    limit = body.get("limit", 25)
    after = body.get("after", "")
    if type(limit) is not int or not 1 <= limit <= 100:
        raise BusinessError("limit must be an integer between 1 and 100", 400, code="input")
    if type(after) is not str or len(after) > 64:
        raise BusinessError("after must be a record ID", 400, code="input")
    criterion = body.get('origin')
    if 'origin' in body:
        if type(criterion) is not str:
            raise BusinessError("origin has an invalid value for its filter", 400, code="input")
        rows = conn.execute('SELECT * FROM cross_bore_briefs WHERE "origin"=? AND record_id>? ORDER BY record_id LIMIT ?', (criterion, after, limit + 1)).fetchall()
    else:
        rows = conn.execute(
            "SELECT * FROM cross_bore_briefs WHERE record_id>? ORDER BY record_id LIMIT ?",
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
        "SELECT revision,snapshot,recorded_at FROM cross_bore_briefs_revisions "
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
    origin = body.get('origin')
    if type(origin) is not str or not conn.execute(
        "SELECT 1 FROM core_slabs WHERE record_id=?", (origin,),
    ).fetchone():
        raise BusinessError("Unknown origin", 422, code="reference")
    start_cm = body.get('start_cm')
    if type(start_cm) is not int or not 0 <= start_cm <= 1000000:
        raise BusinessError("start_cm must be an integer in 0–1000000", 400, code="input")
    finish_cm = body.get('finish_cm')
    if type(finish_cm) is not int or not 1 <= finish_cm <= 1000000:
        raise BusinessError("finish_cm must be an integer in 1–1000000", 400, code="input")
    target_rock = body.get('target_rock')
    if target_rock not in ('shale', 'silt', 'sandstone'):
        raise BusinessError("target_rock is outside its supported vocabulary", 400, code="input")
    min_overlap = body.get('min_overlap')
    if type(min_overlap) is not int or not 5 <= min_overlap <= 100:
        raise BusinessError("min_overlap must be an integer in 5–100", 400, code="input")
    tolerance = body.get('tolerance')
    if type(tolerance) is not int or not 0 <= tolerance <= 200:
        raise BusinessError("tolerance must be an integer in 0–200", 400, code="input")
    values = dict(origin=origin, start_cm=start_cm, finish_cm=finish_cm, target_rock=target_rock, min_overlap=min_overlap, tolerance=tolerance)
    previous = conn.execute("SELECT * FROM cross_bore_briefs WHERE record_id=?", (record_id,)).fetchone()
    if previous:
        if any(previous[key] != value for key, value in values.items()):
            raise BusinessError("Record ID already identifies different data", code="duplicate")
        return dict(previous)
    validate(conn, values)
    conn.execute(
        'INSERT INTO cross_bore_briefs ("record_id", "origin", "start_cm", "finish_cm", "target_rock", "min_overlap", "tolerance") VALUES (?, ?, ?, ?, ?, ?, ?)',
        (record_id, origin, start_cm, finish_cm, target_rock, min_overlap, tolerance),
    )
    return get(conn, record_id)


from domain import core

def validate(conn,value):
    basis=core.get(conn,value['origin'])
    if not basis['top_cm']<=value['start_cm']<value['finish_cm']<=basis['bottom_cm']:
        raise BusinessError('Target window must stay within source core',422,code='extent')
    if basis['rock']!=value['target_rock']:
        raise BusinessError('Reference query does not match mapped lithology',422,code='lithology')

def windows(conn, brief):
    primary = core.get(conn,brief['origin'])
    core.coverage(conn,{'record_id':primary['record_id']},'viewer')
    candidates=conn.execute("""
        SELECT c.*, s.record_id AS survey, s.revision AS survey_revision, s.offset_cm,
               s.residual, b.datum, b.revision AS bore_revision, b.collar_cm
        FROM core_slabs c JOIN boreholes b ON c.bore=b.record_id
        JOIN core_surveys s ON s.core=c.record_id
        WHERE c.bore!=? AND c.rock=? AND s.status='analyzed' AND b.condition='charted'
        ORDER BY s.record_id
    """,(primary['bore'],brief['target_rock'])).fetchall()
    width = brief['finish_cm']-brief['start_cm']
    output=[]
    for row in candidates:
        left, right = row['top_cm']+row['offset_cm'],row['bottom_cm']+row['offset_cm']
        overlap = min(right, brief['finish_cm'])-max(left,brief['start_cm'])
        if overlap<0 or overlap*100 < width*brief['min_overlap'] or row['residual']>brief['tolerance']:
            continue
        output.append({'core':row['record_id'],'survey':row['survey'],'interval':[left,right],
                       'overlap_percent':100*overlap//width,'datum':row['datum'],
                       'bore_revision':row['bore_revision'],'survey_revision':row['survey_revision'],
                       'residual':row['residual']})
    return sorted(output,key=lambda item:(-item['overlap_percent'],item['residual'],item['survey']))

def preview(conn,body,role):
    request=get(conn,body.get('record_id'))
    return {'matches':windows(conn,request),'brief_revision':request['revision']}
