CREATE TABLE field_references (
    record_id TEXT PRIMARY KEY CHECK (length(trim(record_id)) BETWEEN 1 AND 64),
    revision INTEGER NOT NULL DEFAULT 1 CHECK (revision >= 1),
    "brief" TEXT REFERENCES cross_bore_briefs(record_id) NOT NULL,
    "cited_run" TEXT REFERENCES core_surveys(record_id) NOT NULL,
    "reviewer" TEXT CHECK (length(trim(reviewer)) BETWEEN 2 AND 40) NOT NULL,
    "max_residual" INTEGER CHECK ("max_residual" BETWEEN 0 AND 30) NOT NULL
);
CREATE INDEX field_references_by_brief
    ON field_references ("brief", record_id);

CREATE TABLE field_references_revisions (
    record_id TEXT NOT NULL REFERENCES field_references(record_id),
    revision INTEGER NOT NULL CHECK(revision >= 1),
    snapshot TEXT NOT NULL CHECK(json_valid(snapshot)),
    recorded_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY(record_id, revision)
);
CREATE TRIGGER field_references_capture_insert
AFTER INSERT ON field_references
BEGIN
    INSERT INTO field_references_revisions (record_id, revision, snapshot)
    VALUES (new.record_id, new.revision, json_object('brief', new."brief", 'cited_run', new."cited_run", 'reviewer', new."reviewer", 'max_residual', new."max_residual"));
END;
CREATE TRIGGER field_references_capture_revision
AFTER UPDATE ON field_references
BEGIN
    SELECT CASE WHEN old.record_id != new.record_id OR new.revision != old.revision + 1
                THEN RAISE(ABORT, 'A revised record must keep its identity and advance one revision') END;
    INSERT INTO field_references_revisions (record_id, revision, snapshot)
    VALUES (new.record_id, new.revision, json_object('brief', new."brief", 'cited_run', new."cited_run", 'reviewer', new."reviewer", 'max_residual', new."max_residual"));
END;
