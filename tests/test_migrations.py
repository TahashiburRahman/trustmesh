from pathlib import Path

from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, inspect, text


def test_migrations_upgrade_and_downgrade_sqlite(tmp_path, monkeypatch):
    database = tmp_path / "migration-check.db"
    database_url = f"sqlite:///{database.as_posix()}"
    monkeypatch.setenv("TRUSTMESH_DATABASE_URL", database_url)
    config = Config(str(Path(__file__).parents[1] / "alembic.ini"))

    command.upgrade(config, "head")
    engine = create_engine(database_url)
    schema = inspect(engine)
    assert {"agents", "grants", "audit_events", "alembic_version"} <= set(schema.get_table_names())
    assert "credential_version" in {column["name"] for column in schema.get_columns("agents")}

    command.downgrade(config, "base")
    assert set(inspect(engine).get_table_names()) == {"alembic_version"}
    engine.dispose()


def test_upgrade_adopts_existing_create_all_schema_without_losing_agent(tmp_path, monkeypatch):
    database = tmp_path / "legacy.db"
    database_url = f"sqlite:///{database.as_posix()}"
    monkeypatch.setenv("TRUSTMESH_DATABASE_URL", database_url)
    config = Config(str(Path(__file__).parents[1] / "alembic.ini"))

    command.upgrade(config, "0001_initial")
    engine = create_engine(database_url)
    with engine.begin() as connection:
        connection.execute(text("DROP TABLE alembic_version"))
        connection.execute(text("""INSERT INTO agents
            (id, name, owner, description, capabilities_json, public_key_b64, status, created_at, revoked_at)
            VALUES ('legacy-agent', 'legacy', 'test', '', '[]', 'cHVibGljLWtleQ==', 'PENDING',
                    '2026-12-29 00:00:00', NULL)"""))

    command.upgrade(config, "head")
    inspector = inspect(engine)
    assert "credential_version" in {column["name"] for column in inspector.get_columns("agents")}
    with engine.connect() as connection:
        agent = connection.execute(text("SELECT id, credential_version FROM agents WHERE id='legacy-agent'")).one()
    assert agent == ("legacy-agent", 0)
    engine.dispose()
