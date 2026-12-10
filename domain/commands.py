"""Operations exposed to the HTTP and local CLI dispatchers."""
from domain import bore, core, survey, brief, reference

OPERATIONS = {
    'bore-datum': (bore.baseline, ("admin", "operator", "viewer")),
    'compare-rock-windows': (brief.preview, ("admin", "operator", "viewer")),
    'core-continuity': (core.coverage, ("admin", "operator", "viewer")),
    'file-rock-reference': (reference.create, ("admin", "operator")),
    'history-bore': (bore.history, ("admin", "operator")),
    'history-brief': (brief.history, ("admin", "operator")),
    'history-core': (core.history, ("admin", "operator")),
    'history-reference': (reference.history, ("admin", "operator")),
    'history-survey': (survey.history, ("admin", "operator")),
    'ingest-core': (core.create, ("admin", "operator")),
    'isolate-bore': (bore.change, ("admin",)),
    'list-bore': (bore.list_records, ("admin", "operator", "viewer")),
    'list-brief': (brief.list_records, ("admin", "operator", "viewer")),
    'list-core': (core.list_records, ("admin", "operator", "viewer")),
    'list-reference': (reference.list_records, ("admin", "operator", "viewer")),
    'list-survey': (survey.list_records, ("admin", "operator", "viewer")),
    'measure-tile': (survey.create, ("admin", "operator")),
    'open-rock-query': (brief.create, ("admin", "operator")),
    'pixel-from-depth': (survey.pixel_window, ("admin", "operator", "viewer")),
    'print-rock-reference': (reference.resolve, ("admin", "operator", "viewer")),
    'register-bore': (bore.create, ("admin", "operator")),
    'void-survey': (survey.change, ("admin",)),
}

NO_REPLAY = ('bore-datum', 'compare-rock-windows', 'core-continuity', 'history-bore', 'history-brief', 'history-core', 'history-reference', 'history-survey', 'list-bore', 'list-brief', 'list-core', 'list-reference', 'list-survey', 'pixel-from-depth', 'print-rock-reference')
