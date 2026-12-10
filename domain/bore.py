"""钻孔测深基准."""
import json

from runtime.errors import BusinessError


def get(conn, record_id):
    if type(record_id) is not str or not record_id:
        raise BusinessError("Missing record ID", 400, code="input")
    row = conn.execute(
        "SELECT * FROM boreholes WHERE record_id=?",
        (record_id,),
    ).fetchone()
    if row is None:
        raise BusinessError("Unknown 钻孔测深基准", 404, code="not_found")
    return dict(row)


def list_records(conn, body, role):
    limit = body.get("limit", 25)
    after = body.get("after", "")
    if type(limit) is not int or not 1 <= limit <= 100:
        raise BusinessError("limit must be an integer between 1 and 100", 400, code="input")
    if type(after) is not str or len(after) > 64:
        raise BusinessError("after must be a record ID", 400, code="input")
    criterion = body.get('site')
    if 'site' in body:
        if type(criterion) is not str:
            raise BusinessError("site has an invalid value for its filter", 400, code="input")
        rows = conn.execute('SELECT * FROM boreholes WHERE "site"=? AND record_id>? ORDER BY record_id LIMIT ?', (criterion, after, limit + 1)).fetchall()
    else:
        rows = conn.execute(
            "SELECT * FROM boreholes WHERE record_id>? ORDER BY record_id LIMIT ?",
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
        "SELECT revision,snapshot,recorded_at FROM boreholes_revisions "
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
    if type(body.get('site')) is not str:
        raise BusinessError("site must be text", 400, code="input")
    site = body['site'].strip()
    if not 3 <= len(site) <= 24:
        raise BusinessError("site length outside 3–24", 400, code="input")
    final_cm = body.get('final_cm')
    if type(final_cm) is not int or not 1 <= final_cm <= 1000000:
        raise BusinessError("final_cm must be an integer in 1–1000000", 400, code="input")
    collar_cm = body.get('collar_cm')
    if type(collar_cm) is not int or not -1000 <= collar_cm <= 1000:
        raise BusinessError("collar_cm must be an integer in -1000–1000", 400, code="input")
    datum = body.get('datum')
    if datum not in ('kelly', 'collar'):
        raise BusinessError("datum is outside its supported vocabulary", 400, code="input")
    condition = body.get('condition')
    if condition not in ('charted', 'isolated'):
        raise BusinessError("condition is outside its supported vocabulary", 400, code="input")
    values = dict(site=site, final_cm=final_cm, collar_cm=collar_cm, datum=datum, condition=condition)
    previous = conn.execute("SELECT * FROM boreholes WHERE record_id=?", (record_id,)).fetchone()
    if previous:
        if any(previous[key] != value for key, value in values.items()):
            raise BusinessError("Record ID already identifies different data", code="duplicate")
        return dict(previous)
    validate(conn, values)
    conn.execute(
        'INSERT INTO boreholes ("record_id", "site", "final_cm", "collar_cm", "datum", "condition") VALUES (?, ?, ?, ?, ?, ?)',
        (record_id, site, final_cm, collar_cm, datum, condition),
    )
    return get(conn, record_id)


def validate(conn,value):
    if value['condition']!='charted':
        raise BusinessError('Start with a charted bore',422,code='condition')
    if value['datum']=='collar' and value['collar_cm']!=0:
        raise BusinessError('Collar coordinate must use zero offset',422,code='datum')
    if value['final_cm']<100:
        raise BusinessError('Source must include at least one meter',422,code='depth')

def baseline(conn,body,role):
    hole = get(conn,body.get('record_id'))
    datum = hole['collar_cm'] if hole['datum']=='kelly' else 0
    return {'datum':hole['datum'],'depth_range_cm':[datum,datum+hole['final_cm']],
            'bore_revision':hole['revision'],'condition':hole['condition']}


def change(conn, body, role):
    current = get(conn, body.get('record_id'))
    revision = body.get('expected')
    if type(revision) is not int or revision != current['revision']:
        raise BusinessError('Source revision does not match', code='stale')
    if current['condition'] == 'isolated':
        return current
    if current['condition'] != 'charted':
        raise BusinessError('This state does not allow the transition', code='state')
    conn.execute('UPDATE boreholes SET condition=?,revision=revision+1 WHERE record_id=?',
                 ('isolated', current['record_id']))
    return get(conn, current['record_id'])
