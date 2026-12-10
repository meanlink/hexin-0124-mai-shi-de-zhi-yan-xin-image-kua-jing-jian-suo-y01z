"""交付旁证票."""
import json

from runtime.errors import BusinessError


def get(conn, record_id):
    if type(record_id) is not str or not record_id:
        raise BusinessError("Missing record ID", 400, code="input")
    row = conn.execute(
        "SELECT * FROM field_references WHERE record_id=?",
        (record_id,),
    ).fetchone()
    if row is None:
        raise BusinessError("Unknown 交付旁证票", 404, code="not_found")
    return dict(row)


def list_records(conn, body, role):
    limit = body.get("limit", 25)
    after = body.get("after", "")
    if type(limit) is not int or not 1 <= limit <= 100:
        raise BusinessError("limit must be an integer between 1 and 100", 400, code="input")
    if type(after) is not str or len(after) > 64:
        raise BusinessError("after must be a record ID", 400, code="input")
    criterion = body.get('brief')
    if 'brief' in body:
        if type(criterion) is not str:
            raise BusinessError("brief has an invalid value for its filter", 400, code="input")
        rows = conn.execute('SELECT * FROM field_references WHERE "brief"=? AND record_id>? ORDER BY record_id LIMIT ?', (criterion, after, limit + 1)).fetchall()
    else:
        rows = conn.execute(
            "SELECT * FROM field_references WHERE record_id>? ORDER BY record_id LIMIT ?",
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
        "SELECT revision,snapshot,recorded_at FROM field_references_revisions "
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
    brief = body.get('brief')
    if type(brief) is not str or not conn.execute(
        "SELECT 1 FROM cross_bore_briefs WHERE record_id=?", (brief,),
    ).fetchone():
        raise BusinessError("Unknown brief", 422, code="reference")
    cited_run = body.get('cited_run')
    if type(cited_run) is not str or not conn.execute(
        "SELECT 1 FROM core_surveys WHERE record_id=?", (cited_run,),
    ).fetchone():
        raise BusinessError("Unknown cited_run", 422, code="reference")
    if type(body.get('reviewer')) is not str:
        raise BusinessError("reviewer must be text", 400, code="input")
    reviewer = body['reviewer'].strip()
    if not 2 <= len(reviewer) <= 40:
        raise BusinessError("reviewer length outside 2–40", 400, code="input")
    max_residual = body.get('max_residual')
    if type(max_residual) is not int or not 0 <= max_residual <= 30:
        raise BusinessError("max_residual must be an integer in 0–30", 400, code="input")
    values = dict(brief=brief, cited_run=cited_run, reviewer=reviewer, max_residual=max_residual)
    previous = conn.execute("SELECT * FROM field_references WHERE record_id=?", (record_id,)).fetchone()
    if previous:
        if any(previous[key] != value for key, value in values.items()):
            raise BusinessError("Record ID already identifies different data", code="duplicate")
        return dict(previous)
    validate(conn, values)
    conn.execute(
        'INSERT INTO field_references ("record_id", "brief", "cited_run", "reviewer", "max_residual") VALUES (?, ?, ?, ?, ?)',
        (record_id, brief, cited_run, reviewer, max_residual),
    )
    return get(conn, record_id)


from domain import brief

def material(conn,value):
    query=brief.get(conn,value['brief'])
    for candidate in brief.windows(conn,query):
        if candidate['survey']==value['cited_run'] and candidate['residual']<=value['max_residual']:
            return candidate,query['revision']
    raise BusinessError('Run cannot support this cross-bore reference',code='reference_stale')

def validate(conn,value):
    material(conn,value)

def resolve(conn,body,role):
    ref=get(conn,body.get('record_id'))
    candidate, query_revision = material(conn,ref)
    return {'source':candidate,'reviewer':ref['reviewer'],'ticket_revision':ref['revision'],
            'query_revision':query_revision}
