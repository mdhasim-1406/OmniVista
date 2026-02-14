"""initial phase2

Revision ID: 20260213_000001
Revises:
Create Date: 2026-02-13 00:00:01
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision = "20260213_000001"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    severity_enum = postgresql.ENUM("LOW", "MEDIUM", "HIGH", "CRITICAL", name="severity_enum")
    incident_status_enum = postgresql.ENUM(
        "OPEN", "INVESTIGATING", "RESOLVED", "DISMISSED", name="incident_status_enum"
    )
    log_source_enum = postgresql.ENUM(
        "API", "WEBHOOK_GITHUB", "WEBHOOK_CUSTOM", "POLL", name="log_source_enum"
    )
    investigation_status_enum = postgresql.ENUM(
        "QUEUED", "RUNNING", "COMPLETED", "FAILED", "ABORTED", name="investigation_status_enum"
    )
    step_type_enum = postgresql.ENUM(
        "CLASSIFICATION",
        "MEMORY_LOOKUP",
        "CONTEXT_GATHERING",
        "HYPOTHESIS_GENERATION",
        "HYPOTHESIS_VERIFICATION",
        "ROOT_CAUSE_SYNTHESIS",
        "LEARNING",
        name="step_type_enum",
    )

    severity_enum.create(op.get_bind(), checkfirst=True)
    incident_status_enum.create(op.get_bind(), checkfirst=True)
    log_source_enum.create(op.get_bind(), checkfirst=True)
    investigation_status_enum.create(op.get_bind(), checkfirst=True)
    step_type_enum.create(op.get_bind(), checkfirst=True)

    op.create_table(
        "incidents",
        sa.Column("fingerprint", sa.String(length=64), nullable=False),
        sa.Column("title", sa.String(length=500), nullable=False),
        sa.Column("raw_error", sa.Text(), nullable=False),
        sa.Column("parsed_error", sa.JSON(), nullable=True),
        sa.Column(
            "source",
            postgresql.ENUM(
                "API",
                "WEBHOOK_GITHUB",
                "WEBHOOK_CUSTOM",
                "POLL",
                name="log_source_enum",
                create_type=False,
            ),
            nullable=False,
        ),
        sa.Column(
            "severity",
            postgresql.ENUM("LOW", "MEDIUM", "HIGH", "CRITICAL", name="severity_enum", create_type=False),
            nullable=True,
        ),
        sa.Column(
            "status",
            postgresql.ENUM(
                "OPEN",
                "INVESTIGATING",
                "RESOLVED",
                "DISMISSED",
                name="incident_status_enum",
                create_type=False,
            ),
            nullable=False,
            server_default="OPEN",
        ),
        sa.Column("language", sa.String(length=50), nullable=True),
        sa.Column("framework", sa.String(length=100), nullable=True),
        sa.Column("repo_url", sa.String(length=500), nullable=True),
        sa.Column("branch", sa.String(length=200), nullable=True),
        sa.Column("occurrence_count", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("first_seen_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("last_seen_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("metadata", sa.JSON(), nullable=False),
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_incidents_fingerprint", "incidents", ["fingerprint"], unique=False)
    op.create_index("ix_incidents_severity", "incidents", ["severity"], unique=False)
    op.create_index("ix_incidents_status", "incidents", ["status"], unique=False)
    op.create_index("ix_incidents_created_at_desc", "incidents", ["created_at"], unique=False)
    op.create_index("ix_incidents_status_severity", "incidents", ["status", "severity"], unique=False)

    op.create_table(
        "investigations",
        sa.Column("incident_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("correlation_id", sa.String(length=36), nullable=False),
        sa.Column(
            "status",
            postgresql.ENUM(
                "QUEUED",
                "RUNNING",
                "COMPLETED",
                "FAILED",
                "ABORTED",
                name="investigation_status_enum",
                create_type=False,
            ),
            nullable=False,
            server_default="QUEUED",
        ),
        sa.Column("root_cause", sa.Text(), nullable=True),
        sa.Column("fix_suggestion", sa.Text(), nullable=True),
        sa.Column("confidence", sa.Float(), nullable=True),
        sa.Column("total_cost_cents", sa.Float(), nullable=False, server_default="0.0"),
        sa.Column("total_tokens", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("models_used", sa.JSON(), nullable=False),
        sa.Column("duration_ms", sa.Integer(), nullable=True),
        sa.Column("hypothesis_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("commits_analyzed", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("similar_incidents_found", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("from_cache", sa.String(length=10), nullable=False, server_default="false"),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["incident_id"], ["incidents.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_investigations_incident_id", "investigations", ["incident_id"], unique=False)
    op.create_index(
        "ix_investigations_correlation_id", "investigations", ["correlation_id"], unique=False
    )

    op.create_table(
        "trace_steps",
        sa.Column("investigation_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("sequence", sa.Integer(), nullable=False),
        sa.Column(
            "stage",
            postgresql.ENUM(
                "CLASSIFICATION",
                "MEMORY_LOOKUP",
                "CONTEXT_GATHERING",
                "HYPOTHESIS_GENERATION",
                "HYPOTHESIS_VERIFICATION",
                "ROOT_CAUSE_SYNTHESIS",
                "LEARNING",
                name="step_type_enum",
                create_type=False,
            ),
            nullable=False,
        ),
        sa.Column("action", sa.String(length=200), nullable=False),
        sa.Column("input_summary", sa.Text(), nullable=True),
        sa.Column("result_summary", sa.Text(), nullable=True),
        sa.Column("result_data", sa.JSON(), nullable=True),
        sa.Column("model_used", sa.String(length=100), nullable=True),
        sa.Column("tokens_used", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("cost_cents", sa.Float(), nullable=False, server_default="0.0"),
        sa.Column("reasoning", sa.Text(), nullable=True),
        sa.Column("duration_ms", sa.Integer(), nullable=True),
        sa.Column("was_cached", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("self_correction_attempts", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["investigation_id"], ["investigations.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_trace_steps_investigation_id", "trace_steps", ["investigation_id"], unique=False)

    op.create_table(
        "hypotheses",
        sa.Column("investigation_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("rank", sa.Integer(), nullable=False),
        sa.Column("title", sa.String(length=500), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("confidence", sa.Float(), nullable=False),
        sa.Column("evidence", sa.JSON(), nullable=False),
        sa.Column("affected_files", sa.JSON(), nullable=False),
        sa.Column("verification_status", sa.String(length=20), nullable=False, server_default="pending"),
        sa.Column("verification_reasoning", sa.Text(), nullable=True),
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["investigation_id"], ["investigations.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_hypotheses_investigation_id", "hypotheses", ["investigation_id"], unique=False)

    op.create_table(
        "resolutions",
        sa.Column("incident_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("investigation_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("root_cause", sa.Text(), nullable=False),
        sa.Column("fix_applied", sa.Text(), nullable=False),
        sa.Column("fix_category", sa.String(length=100), nullable=True),
        sa.Column("was_ai_correct", sa.String(length=10), nullable=True),
        sa.Column("human_notes", sa.Text(), nullable=True),
        sa.Column("resolved_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("indexed_in_vector_store", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["incident_id"], ["incidents.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["investigation_id"], ["investigations.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_resolutions_incident_id", "resolutions", ["incident_id"], unique=False)

    op.create_table(
        "commit_contexts",
        sa.Column("investigation_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("repo", sa.String(length=500), nullable=False),
        sa.Column("commit_sha", sa.String(length=40), nullable=False),
        sa.Column("author", sa.String(length=200), nullable=True),
        sa.Column("message", sa.String(length=1000), nullable=True),
        sa.Column("committed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("files_changed", sa.JSON(), nullable=False),
        sa.Column("diff_summary", sa.Text(), nullable=True),
        sa.Column("has_dependency_change", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("has_config_change", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("raw_diff", sa.Text(), nullable=True),
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["investigation_id"], ["investigations.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_commit_contexts_investigation_id", "commit_contexts", ["investigation_id"], unique=False
    )
    op.create_index("ix_commit_contexts_commit_sha", "commit_contexts", ["commit_sha"], unique=False)


def downgrade() -> None:
    op.drop_index("ix_commit_contexts_commit_sha", table_name="commit_contexts")
    op.drop_index("ix_commit_contexts_investigation_id", table_name="commit_contexts")
    op.drop_table("commit_contexts")

    op.drop_index("ix_resolutions_incident_id", table_name="resolutions")
    op.drop_table("resolutions")

    op.drop_index("ix_hypotheses_investigation_id", table_name="hypotheses")
    op.drop_table("hypotheses")

    op.drop_index("ix_trace_steps_investigation_id", table_name="trace_steps")
    op.drop_table("trace_steps")

    op.drop_index("ix_investigations_correlation_id", table_name="investigations")
    op.drop_index("ix_investigations_incident_id", table_name="investigations")
    op.drop_table("investigations")

    op.drop_index("ix_incidents_status_severity", table_name="incidents")
    op.drop_index("ix_incidents_created_at_desc", table_name="incidents")
    op.drop_index("ix_incidents_status", table_name="incidents")
    op.drop_index("ix_incidents_severity", table_name="incidents")
    op.drop_index("ix_incidents_fingerprint", table_name="incidents")
    op.drop_table("incidents")

    op.execute("DROP TYPE IF EXISTS step_type_enum")
    op.execute("DROP TYPE IF EXISTS investigation_status_enum")
    op.execute("DROP TYPE IF EXISTS log_source_enum")
    op.execute("DROP TYPE IF EXISTS incident_status_enum")
    op.execute("DROP TYPE IF EXISTS severity_enum")
