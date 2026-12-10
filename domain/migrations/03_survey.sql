CREATE TABLE core_surveys (
    record_id TEXT PRIMARY KEY CHECK (length(trim(record_id)) BETWEEN 1 AND 64),
    revision INTEGER NOT NULL DEFAULT 1 CHECK (revision >= 1),
    "core" TEXT REFERENCES core_slabs(record_id) NOT NULL,
    "offset_cm" INTEGER CHECK ("offset_cm" BETWEEN -200 AND 200) NOT NULL,
    "residual" INTEGER CHECK ("residual" BETWEEN 0 AND 50) NOT NULL,
    "tile_px" INTEGER CHECK ("tile_px" BETWEEN 100 AND 100000) NOT NULL,
    "method" TEXT CHECK ("method" IN ('staff', 'lead')) NOT NULL,
    "status" TEXT CHECK ("status" IN ('analyzed', 'void')) NOT NULL
);
CREATE INDEX core_surveys_by_core
    ON core_surveys ("core", record_id);

CREATE TABLE core_surveys_revisions (
    record_id TEXT NOT NULL REFERENCES core_surveys(record_id),
    revision INTEGER NOT NULL CHECK(revision >= 1),
    snapshot TEXT NOT NULL CHECK(json_valid(snapshot)),
    recorded_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY(record_id, revision)
);
CREATE TRIGGER core_surveys_capture_insert
AFTER INSERT ON core_surveys
BEGIN
    INSERT INTO core_surveys_revisions (record_id, revision, snapshot)
    VALUES (new.record_id, new.revision, json_object('core', new."core", 'offset_cm', new."offset_cm", 'residual', new."residual", 'tile_px', new."tile_px", 'method', new."method", 'status', new."status"));
END;
CREATE TRIGGER core_surveys_capture_revision
AFTER UPDATE ON core_surveys
BEGIN
    SELECT CASE WHEN old.record_id != new.record_id OR new.revision != old.revision + 1
                THEN RAISE(ABORT, 'A revised record must keep its identity and advance one revision') END;
    INSERT INTO core_surveys_revisions (record_id, revision, snapshot)
    VALUES (new.record_id, new.revision, json_object('core', new."core", 'offset_cm', new."offset_cm", 'residual', new."residual", 'tile_px', new."tile_px", 'method', new."method", 'status', new."status"));
END;
