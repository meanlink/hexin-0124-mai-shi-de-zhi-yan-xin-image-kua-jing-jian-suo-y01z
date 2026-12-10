"""取芯照片段."""
import json

from runtime.errors import BusinessError


def get(conn, record_id):
    if type(record_id) is not str or not record_id:
        raise BusinessError("Missing record ID", 400, code="input")
    row = conn.execute(
        "SELECT * FROM core_slabs WHERE record_id=?",
        (record_id,),
    ).fetchone()
    if row is None:
        raise BusinessError("Unknown 取芯照片段", 404, code="not_found")
    return dict(row)


def list_records(conn, body, role):
    limit = body.get("limit", 25)
    after = body.get("after", "")
    if type(limit) is not int or not 1 <= limit <= 100:
        raise BusinessError("limit must be an integer between 1 and 100", 400, code="input")
    if type(after) is not str or len(after) > 64:
        raise BusinessError("after must be a record ID", 400, code="input")
    criterion = body.get('bore')
    if 'bore' in body:
        if type(criterion) is not str:
            raise BusinessError("bore has an invalid value for its filter", 400, code="input")
        rows = conn.execute('SELECT * FROM core_slabs WHERE "bore"=? AND record_id>? ORDER BY record_id LIMIT ?', (criterion, after, limit + 1)).fetchall()
    else:
        rows = conn.execute(
            "SELECT * FROM core_slabs WHERE record_id>? ORDER BY record_id LIMIT ?",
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
        "SELECT revision,snapshot,recorded_at FROM core_slabs_revisions "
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
    bore = body.get('bore')
    if type(bore) is not str or not conn.execute(
        "SELECT 1 FROM boreholes WHERE record_id=?", (bore,),
    ).fetchone():
        raise BusinessError("Unknown bore", 422, code="reference")
    top_cm = body.get('top_cm')
    if type(top_cm) is not int or not 0 <= top_cm <= 1000000:
        raise BusinessError("top_cm must be an integer in 0–1000000", 400, code="input")
    bottom_cm = body.get('bottom_cm')
    if type(bottom_cm) is not int or not 1 <= bottom_cm <= 1000000:
        raise BusinessError("bottom_cm must be an integer in 1–1000000", 400, code="input")
    recovery = body.get('recovery')
    if type(recovery) is not int or not 0 <= recovery <= 100:
        raise BusinessError("recovery must be an integer in 0–100", 400, code="input")
    rock = body.get('rock')
    if rock not in ('shale', 'silt', 'sandstone'):
        raise BusinessError("rock is outside its supported vocabulary", 400, code="input")
    values = dict(bore=bore, top_cm=top_cm, bottom_cm=bottom_cm, recovery=recovery, rock=rock)
    previous = conn.execute("SELECT * FROM core_slabs WHERE record_id=?", (record_id,)).fetchone()
    if previous:
        if any(previous[key] != value for key, value in values.items()):
            raise BusinessError("Record ID already identifies different data", code="duplicate")
        return dict(previous)
    validate(conn, values)
    conn.execute(
        'INSERT INTO core_slabs ("record_id", "bore", "top_cm", "bottom_cm", "recovery", "rock") VALUES (?, ?, ?, ?, ?, ?)',
        (record_id, bore, top_cm, bottom_cm, recovery, rock),
    )
    return get(conn, record_id)


from domain import bore

def validate(conn,value):
    hole = bore.get(conn,value['bore'])
    if hole['condition']!='charted':
        raise BusinessError('Bore identity is uncertain',422,code='isolation')
    if not value['top_cm'] < value['bottom_cm'] <= hole['final_cm']:
        raise BusinessError('Depth interval does not fit the drilling log',422,code='depth')
    if value['recovery']<55:
        raise BusinessError('Not enough recovered core for indexing',422,code='recovery')

def coverage(conn,body,role):
    slab = get(conn,body.get('record_id'))
    hole = bore.get(conn,slab['bore'])
    if hole['condition']!='charted':
        raise BusinessError('Bore logs must resolve the conflict first',code='isolation')
    return {'interval':[slab['top_cm'],slab['bottom_cm']], 'rock':slab['rock'],
            'expected_recovered_cm':(slab['bottom_cm']-slab['top_cm'])*slab['recovery']//100,
            'datum':hole['datum'],'bore_revision':hole['revision']}
