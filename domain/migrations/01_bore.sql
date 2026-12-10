CREATE TABLE boreholes (
    record_id TEXT PRIMARY KEY CHECK (length(trim(record_id)) BETWEEN 1 AND 64),
    revision INTEGER NOT NULL DEFAULT 1 CHECK (revision >= 1),
    "site" TEXT CHECK (length(trim(site)) BETWEEN 3 AND 24) NOT NULL,
    "final_cm" INTEGER CHECK ("final_cm" BETWEEN 1 AND 1000000) NOT NULL,
    "collar_cm" INTEGER CHECK ("collar_cm" BETWEEN -1000 AND 1000) NOT NULL,
    "datum" TEXT CHECK ("datum" IN ('kelly', 'collar')) NOT NULL,
    "condition" TEXT CHECK ("condition" IN ('charted', 'isolated')) NOT NULL
);
CREATE INDEX boreholes_by_site
    ON boreholes ("site", record_id);

CREATE TABLE boreholes_revisions (
    record_id TEXT NOT NULL REFERENCES boreholes(record_id),
    revision INTEGER NOT NULL CHECK(revision >= 1),
    snapshot TEXT NOT NULL CHECK(json_valid(snapshot)),
    recorded_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY(record_id, revision)
);
CREATE TRIGGER boreholes_capture_insert
AFTER INSERT ON boreholes
BEGIN
    INSERT INTO boreholes_revisions (record_id, revision, snapshot)
    VALUES (new.record_id, new.revision, json_object('site', new."site", 'final_cm', new."final_cm", 'collar_cm', new."collar_cm", 'datum', new."datum", 'condition', new."condition"));
END;
CREATE TRIGGER boreholes_capture_revision
AFTER UPDATE ON boreholes
BEGIN
    SELECT CASE WHEN old.record_id != new.record_id OR new.revision != old.revision + 1
                THEN RAISE(ABORT, 'A revised record must keep its identity and advance one revision') END;
    INSERT INTO boreholes_revisions (record_id, revision, snapshot)
    VALUES (new.record_id, new.revision, json_object('site', new."site", 'final_cm', new."final_cm", 'collar_cm', new."collar_cm", 'datum', new."datum", 'condition', new."condition"));
END;
