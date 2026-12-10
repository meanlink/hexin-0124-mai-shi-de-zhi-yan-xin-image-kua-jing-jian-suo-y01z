CREATE TABLE cross_bore_briefs (
    record_id TEXT PRIMARY KEY CHECK (length(trim(record_id)) BETWEEN 1 AND 64),
    revision INTEGER NOT NULL DEFAULT 1 CHECK (revision >= 1),
    "origin" TEXT REFERENCES core_slabs(record_id) NOT NULL,
    "start_cm" INTEGER CHECK ("start_cm" BETWEEN 0 AND 1000000) NOT NULL,
    "finish_cm" INTEGER CHECK ("finish_cm" BETWEEN 1 AND 1000000) NOT NULL,
    "target_rock" TEXT CHECK ("target_rock" IN ('shale', 'silt', 'sandstone')) NOT NULL,
    "min_overlap" INTEGER CHECK ("min_overlap" BETWEEN 5 AND 100) NOT NULL,
    "tolerance" INTEGER CHECK ("tolerance" BETWEEN 0 AND 200) NOT NULL
);
CREATE INDEX cross_bore_briefs_by_origin
    ON cross_bore_briefs ("origin", record_id);

CREATE TABLE cross_bore_briefs_revisions (
    record_id TEXT NOT NULL REFERENCES cross_bore_briefs(record_id),
    revision INTEGER NOT NULL CHECK(revision >= 1),
    snapshot TEXT NOT NULL CHECK(json_valid(snapshot)),
    recorded_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY(record_id, revision)
);
CREATE TRIGGER cross_bore_briefs_capture_insert
AFTER INSERT ON cross_bore_briefs
BEGIN
    INSERT INTO cross_bore_briefs_revisions (record_id, revision, snapshot)
    VALUES (new.record_id, new.revision, json_object('origin', new."origin", 'start_cm', new."start_cm", 'finish_cm', new."finish_cm", 'target_rock', new."target_rock", 'min_overlap', new."min_overlap", 'tolerance', new."tolerance"));
END;
CREATE TRIGGER cross_bore_briefs_capture_revision
AFTER UPDATE ON cross_bore_briefs
BEGIN
    SELECT CASE WHEN old.record_id != new.record_id OR new.revision != old.revision + 1
                THEN RAISE(ABORT, 'A revised record must keep its identity and advance one revision') END;
    INSERT INTO cross_bore_briefs_revisions (record_id, revision, snapshot)
    VALUES (new.record_id, new.revision, json_object('origin', new."origin", 'start_cm', new."start_cm", 'finish_cm', new."finish_cm", 'target_rock', new."target_rock", 'min_overlap', new."min_overlap", 'tolerance', new."tolerance"));
END;
