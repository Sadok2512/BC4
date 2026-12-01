from types import SimpleNamespace

from app.schemas.settings import Actor


class RecordingSession:
    def __init__(self):
        self.statements = []
        self.closed = False

    def execute(self, statement, params=None):
        self.statements.append((str(statement), params))
        raise AssertionError("unexpected database access")

    def in_transaction(self):
        return False

    def close(self):
        self.closed = True


def test_get_db_sets_15_second_timeout_only_for_reads(monkeypatch):
    import app.db as db_module

    class Session(RecordingSession):
        def execute(self, statement, params=None):
            self.statements.append((str(statement), params))

    read_session = Session()
    monkeypatch.setattr(db_module, "SessionLocal", lambda: read_session)
    dependency = db_module.get_db(SimpleNamespace(method="GET"))
    assert next(dependency) is read_session
    dependency.close()
    assert [sql for sql, _ in read_session.statements] == [
        "SET LOCAL statement_timeout = 15000"
    ]

    write_session = Session()
    monkeypatch.setattr(db_module, "SessionLocal", lambda: write_session)
    dependency = db_module.get_db(SimpleNamespace(method="POST"))
    assert next(dependency) is write_session
    dependency.close()
    assert write_session.statements == []


def test_evidence_is_deterministic_and_does_not_touch_database():
    from app.routes.tasks import evidence, result

    db = RecordingSession()
    args = (db, "project", "SELECT 1", {"capture": "capture"}, {"rows": 1})
    first = evidence(*args)
    second = evidence(*args)
    assert first == second
    assert len(first) == 32
    assert db.statements == []

    cached = result(first, actor=Actor(login="admin@test", role="admin"), db=db)
    assert cached["project_id"] == "project"
    assert cached["population"] == {"rows": 1}
    assert db.statements == []


def test_capture_stamp_uses_capture_metadata_without_counts():
    from app.signaling.capture_cache import capture_stamp

    class MappingResult:
        def mappings(self):
            return self

        def one_or_none(self):
            return {
                "decoder_version": "1.12.0",
                "decoded_at": "2026-12-01T00:00:00Z",
                "n_records": 363423,
            }

    class Db:
        def __init__(self):
            self.sql = ""

        def execute(self, statement, params):
            self.sql = str(statement)
            assert params == {"pid": "project", "cap": "capture"}
            return MappingResult()

    db = Db()
    stamp = capture_stamp(db, "project", "capture")
    assert stamp.record_count == 363423
    assert "count(" not in db.sql.lower()
    assert "stg_event" not in db.sql.lower()
