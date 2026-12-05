"""Метаданные схемы БД (unit, без подключения к PostgreSQL).

Проверяем, что в ``Base.metadata`` есть все таблицы SPEC.md §4, а также
нужные индексы, ограничения и размерность эмбеддинга. Поведение ORM на
живой БД — в ``tests/integration/test_schema_db.py``.
"""

from __future__ import annotations

from app.db.base import Base
from app.db.models import EMBEDDING_DIM, Level

SPEC_TABLES = {
    "annotated_games",
    "audit_logs",
    "commentaries",
    "edits",
    "engine_cache",
    "export_jobs",
    "games",
    "llm_calls",
    "llm_evaluations",
    "motifs",
    "moves",
    "prompts",
    "retrieval_cache",
    "semantic_cache",
    "usage_daily",
    "users",
}


def test_metadata_contains_exactly_spec_tables() -> None:
    assert set(Base.metadata.tables) == SPEC_TABLES


def test_users_have_email_verification_flag() -> None:
    """KI-041: `users.is_verified` NOT NULL, legacy-строки — true."""
    users = Base.metadata.tables["users"]
    column = users.c.is_verified
    assert column.nullable is False
    assert column.server_default is not None


def test_users_have_tier_and_stripe_customer_for_billing() -> None:
    """T-083: тариф — NOT NULL с CHECK, Stripe Customer — nullable UNIQUE."""
    users = Base.metadata.tables["users"]
    tier = users.c.tier
    assert tier.nullable is False
    assert tier.server_default is not None
    stripe_customer = users.c.stripe_customer_id
    assert stripe_customer.nullable is True
    constraints = {c.name for c in users.constraints if c.name}
    assert "ck_users_tier" in constraints
    assert "uq_users_stripe_customer_id" in constraints


def test_engine_cache_table_has_unique_key_and_ttl_index() -> None:
    """T-108: ключ кэша — позиция + версия движка + depth/multipv."""
    table = Base.metadata.tables["engine_cache"]
    assert table.c.fen_hash.nullable is False
    assert table.c.engine_version.nullable is False
    assert table.c.depth.nullable is False
    assert table.c.multipv.nullable is False
    names = {
        constraint.name
        for constraint in table.constraints
        if constraint.name
    }
    assert "uq_engine_cache_key" in names
    indexes = {index.name for index in table.indexes}
    assert "ix_engine_cache_created" in indexes


def test_export_jobs_table_has_status_and_integrity_fields() -> None:
    """KI-050: фоновая выгрузка — статус, снимок фильтров, файл, sha256."""
    table = Base.metadata.tables["export_jobs"]
    assert table.c.status.nullable is False
    assert table.c.actor.nullable is False
    assert table.c.filters.nullable is False
    assert table.c.rows_exported.nullable is False
    indexes = {index.name for index in table.indexes}
    assert "ix_export_jobs_created" in indexes
    assert "ix_export_jobs_status_created" in indexes
    checks = {
        str(constraint.name)
        for constraint in table.constraints
        if constraint.name
    }
    assert any("status" in name for name in checks)


def test_llm_calls_table_has_trace_and_indexes() -> None:
    """T-030: durable-история LLM — обязательные поля и индексы."""
    calls = Base.metadata.tables["llm_calls"]
    assert calls.c.trace_id.nullable is False
    assert calls.c.span_id.nullable is False
    assert calls.c.latency_ms.nullable is False
    assert calls.c.status.nullable is False
    unique = {
        constraint.name for constraint in calls.constraints if constraint.name
    }
    assert "uq_llm_calls_trace_span" in unique
    indexes = {index.name for index in calls.indexes}
    assert {
        "ix_llm_calls_created_brin",
        "ix_llm_calls_model_created",
        "ix_llm_calls_level_created",
    } <= indexes


def test_usage_daily_table_has_unique_and_indexes() -> None:
    """T-031b: durable-агрегат — уникальность субъекта/дня и индексы."""
    table = Base.metadata.tables["usage_daily"]
    assert table.c.subject_type.nullable is False
    assert table.c.subject_key.nullable is False
    assert table.c.day.nullable is False
    assert table.c.tokens_in.nullable is False
    unique = {
        constraint.name for constraint in table.constraints if constraint.name
    }
    assert "uq_usage_daily_subject_day" in unique
    indexes = {index.name for index in table.indexes}
    assert {
        "ix_usage_daily_day_subject",
        "ix_usage_daily_subject_day",
    } <= indexes


def test_moves_index_and_embedding_dimension() -> None:
    moves = Base.metadata.tables["moves"]
    indexes = {index.name for index in moves.indexes}
    assert "ix_moves_game_id_ply" in indexes

    embedding = Base.metadata.tables["annotated_games"].c.embedding
    assert getattr(embedding.type, "dim", None) == EMBEDDING_DIM == 768

    level_column = Base.metadata.tables["users"].c.level
    assert level_column.nullable is False


def test_level_enum_values() -> None:
    assert [level.value for level in Level] == ["beginner", "club", "gm"]
    assert Level("gm") is Level.gm


def test_llm_evaluations_table_has_scores() -> None:
    evaluations = Base.metadata.tables["llm_evaluations"]
    assert evaluations.c.model.nullable is False
    assert evaluations.c.accuracy_score.nullable is False
    assert evaluations.c.usefulness_score.nullable is False
    assert evaluations.c.style_score.nullable is False


def test_semantic_cache_table_has_vector_and_key() -> None:
    cache = Base.metadata.tables["semantic_cache"]
    assert getattr(cache.c.fen_embedding.type, "dim", None) == 768
    assert cache.c.prompt_hash.nullable is False


def test_audit_logs_table_has_hash_columns() -> None:
    audit = Base.metadata.tables["audit_logs"]
    assert audit.c.prev_hash.nullable is False
    assert audit.c.current_hash.nullable is False
    assert audit.c.details.nullable is False


def test_prompts_table_has_unique_level_and_version() -> None:
    prompts = Base.metadata.tables["prompts"]
    unique = {
        constraint.name
        for constraint in prompts.constraints
        if constraint.name == "uq_prompts_level"
    }
    assert unique == {"uq_prompts_level"}
    assert prompts.c.version.nullable is False
    assert prompts.c.updated_at.nullable is False
