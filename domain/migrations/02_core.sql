CREATE TABLE core_slabs (
    record_id TEXT PRIMARY KEY CHECK (length(trim(record_id)) BETWEEN 1 AND 64),
    revision INTEGER NOT NULL DEFAULT 1 CHECK (revision >= 1),
    "bore" TEXT REFERENCES boreholes(record_id) NOT NULL,
    "top_cm" INTEGER CHECK ("top_cm" BETWEEN 0 AND 1000000) NOT NULL,
    "bottom_cm" INTEGER CHECK ("bottom_cm" BETWEEN 1 AND 1000000) NOT NULL,
    "recovery" INTEGER CHECK ("recovery" BETWEEN 0 AND 100) NOT NULL,
    "rock" TEXT CHECK ("rock" IN ('shale', 'silt', 'sandstone')) NOT NULL
);
CREATE INDEX core_slabs_by_bore
    ON core_slabs ("bore", record_id);

CREATE TABLE core_slabs_revisions (
    record_id TEXT NOT NULL REFERENCES core_slabs(record_id),
    revision INTEGER NOT NULL CHECK(revision >= 1),
    snapshot TEXT NOT NULL CHECK(json_valid(snapshot)),
    recorded_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY(record_id, revision)
);
CREATE TRIGGER core_slabs_capture_insert
AFTER INSERT ON core_slabs
BEGIN
    INSERT INTO core_slabs_revisions (record_id, revision, snapshot)
    VALUES (new.record_id, new.revision, json_object('bore', new."bore", 'top_cm', new."top_cm", 'bottom_cm', new."bottom_cm", 'recovery', new."recovery", 'rock', new."rock"));
END;
CREATE TRIGGER core_slabs_capture_revision
AFTER UPDATE ON core_slabs
BEGIN
    SELECT CASE WHEN old.record_id != new.record_id OR new.revision != old.revision + 1
                THEN RAISE(ABORT, 'A revised record must keep its identity and advance one revision') END;
    INSERT INTO core_slabs_revisions (record_id, revision, snapshot)
    VALUES (new.record_id, new.revision, json_object('bore', new."bore", 'top_cm', new."top_cm", 'bottom_cm', new."bottom_cm", 'recovery', new."recovery", 'rock', new."rock"));
END;
