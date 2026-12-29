"""Initial PostgreSQL stewardship schema.

Revision ID: 20261229_0001
Revises:
Create Date: 2026-12-29
"""

from alembic import op
import sqlalchemy as sa


revision = "20261229_0001"
down_revision = None
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "cases",
        sa.Column("case_number", sa.String(), primary_key=True),
        sa.Column("customer", sa.String(), nullable=False),
        sa.Column("business_unit", sa.String(), nullable=False),
        sa.Column("owner", sa.String(), nullable=False),
        sa.Column("stage", sa.String(), nullable=False),
        sa.Column("status", sa.String(), nullable=False),
        sa.Column("requested_regulations", sa.JSON(), nullable=False),
        sa.Column("finished_goods", sa.JSON(), nullable=False),
        sa.Column("opened_at", sa.String(), nullable=False),
        sa.Column("updated_at", sa.String(), nullable=False),
    )
    op.create_table(
        "bom_items",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("case_number", sa.String(), sa.ForeignKey("cases.case_number"), nullable=False),
        sa.Column("part", sa.String(), nullable=False),
        sa.Column("revision", sa.String()),
        sa.Column("description", sa.String()),
        sa.Column("level", sa.Integer()),
        sa.Column("quantity", sa.Integer()),
        sa.Column("supplier", sa.String()),
        sa.Column("status", sa.String()),
    )
    op.create_table(
        "assessments",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("case_number", sa.String(), sa.ForeignKey("cases.case_number"), nullable=False),
        sa.Column("part", sa.String(), nullable=False),
        sa.Column("regulation", sa.String(), nullable=False),
        sa.Column("status", sa.String(), nullable=False),
        sa.Column("coverage", sa.String(), nullable=False),
        sa.Column("review", sa.String(), nullable=False),
        sa.UniqueConstraint("case_number", "part", "regulation"),
    )
    op.create_table(
        "audit_events",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("case_number", sa.String()),
        sa.Column("action", sa.String(), nullable=False),
        sa.Column("actor", sa.String(), nullable=False),
        sa.Column("detail", sa.String(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("CURRENT_TIMESTAMP"), nullable=False),
    )
    op.create_index("idx_cases_status", "cases", ["status"])
    op.create_index("idx_bom_items_case", "bom_items", ["case_number"])
    op.create_index("idx_assessments_case", "assessments", ["case_number"])
    op.create_table(
        "tracker_change_sets",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("case_number", sa.String(), nullable=False),
        sa.Column("status", sa.String(), nullable=False, server_default="Pending Approval"),
        sa.Column("approved_by", sa.String()),
        sa.Column("approved_at", sa.DateTime(timezone=True)),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("CURRENT_TIMESTAMP"), nullable=False),
        sa.UniqueConstraint("case_number"),
    )
    op.create_table(
        "tracker_change_items",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("change_set_id", sa.Integer(), sa.ForeignKey("tracker_change_sets.id"), nullable=False),
        sa.Column("sheet", sa.String(), nullable=False),
        sa.Column("row_key", sa.String(), nullable=False),
        sa.Column("field", sa.String(), nullable=False),
        sa.Column("original_value", sa.String()),
        sa.Column("proposed_value", sa.String()),
        sa.Column("reason", sa.String(), nullable=False),
        sa.Column("source", sa.String(), nullable=False),
        sa.UniqueConstraint("change_set_id", "sheet", "row_key", "field"),
    )
    op.create_table(
        "coc_certificates",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("certificate_number", sa.String(), nullable=False, unique=True),
        sa.Column("case_number", sa.String(), sa.ForeignKey("cases.case_number"), nullable=False),
        sa.Column("finished_goods", sa.JSON(), nullable=False),
        sa.Column("issued_by", sa.String(), nullable=False),
        sa.Column("approval_identity", sa.String(), nullable=False),
        sa.Column("evidence_references", sa.JSON(), nullable=False),
        sa.Column("issue_status", sa.String(), nullable=False),
        sa.Column("issued_at", sa.DateTime(timezone=True), server_default=sa.text("CURRENT_TIMESTAMP"), nullable=False),
    )
    op.create_table(
        "suppliers",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("name", sa.String(), nullable=False),
        sa.Column("vendor_number", sa.String(), unique=True),
        sa.Column("email", sa.String()),
        sa.Column("mas_loc", sa.String()),
        sa.Column("category", sa.String()),
        sa.Column("po", sa.String()),
        sa.Column("buyer", sa.String()),
        sa.Column("site", sa.String()),
    )
    op.create_table(
        "supplier_requests",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("case_number", sa.String(), sa.ForeignKey("cases.case_number"), nullable=False),
        sa.Column("supplier_id", sa.Integer(), sa.ForeignKey("suppliers.id"), nullable=False),
        sa.Column("part", sa.String()),
        sa.Column("regulations", sa.String(), nullable=False),
        sa.Column("request_status", sa.String(), nullable=False, server_default="Open"),
        sa.Column("requested_at", sa.DateTime(timezone=True), server_default=sa.text("CURRENT_TIMESTAMP"), nullable=False),
        sa.Column("due_at", sa.String()),
        sa.Column("reply_at", sa.DateTime(timezone=True)),
        sa.Column("evidence_document", sa.String()),
    )
    op.create_table(
        "supplier_followups",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("request_id", sa.Integer(), sa.ForeignKey("supplier_requests.id"), nullable=False),
        sa.Column("followup_at", sa.DateTime(timezone=True), server_default=sa.text("CURRENT_TIMESTAMP"), nullable=False),
        sa.Column("actor", sa.String(), nullable=False),
        sa.Column("note", sa.String(), nullable=False),
    )
    op.create_table(
        "tasks",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("title", sa.String(), nullable=False),
        sa.Column("description", sa.String()),
        sa.Column("case_number", sa.String(), sa.ForeignKey("cases.case_number")),
        sa.Column("assignee", sa.String(), nullable=False),
        sa.Column("task_type", sa.String(), nullable=False),
        sa.Column("due_at", sa.String()),
        sa.Column("priority", sa.String(), nullable=False, server_default="Normal"),
        sa.Column("status", sa.String(), nullable=False, server_default="Open"),
        sa.Column("completed_at", sa.DateTime(timezone=True)),
    )
    op.create_table(
        "notifications",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("recipient", sa.String(), nullable=False),
        sa.Column("title", sa.String(), nullable=False),
        sa.Column("message", sa.String(), nullable=False),
        sa.Column("case_number", sa.String()),
        sa.Column("read_at", sa.DateTime(timezone=True)),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("CURRENT_TIMESTAMP"), nullable=False),
    )
    op.create_index("idx_supplier_requests_case", "supplier_requests", ["case_number"])
    op.create_index("idx_supplier_requests_supplier", "supplier_requests", ["supplier_id"])
    op.create_index("idx_tasks_status", "tasks", ["status"])
    op.create_index("idx_tasks_assignee", "tasks", ["assignee"])
    op.create_index("idx_notifications_recipient", "notifications", ["recipient"])
    op.create_index("idx_notifications_read", "notifications", ["read_at"])


def downgrade():
    for name, table in (
        ("idx_notifications_read", "notifications"),
        ("idx_notifications_recipient", "notifications"),
        ("idx_tasks_assignee", "tasks"),
        ("idx_tasks_status", "tasks"),
        ("idx_supplier_requests_supplier", "supplier_requests"),
        ("idx_supplier_requests_case", "supplier_requests"),
    ):
        op.drop_index(name, table_name=table)
    op.drop_table("notifications")
    op.drop_table("tasks")
    op.drop_table("supplier_followups")
    op.drop_table("supplier_requests")
    op.drop_table("suppliers")
    op.drop_table("coc_certificates")
    op.drop_table("tracker_change_items")
    op.drop_table("tracker_change_sets")
    op.drop_index("idx_assessments_case", table_name="assessments")
    op.drop_index("idx_bom_items_case", table_name="bom_items")
    op.drop_index("idx_cases_status", table_name="cases")
    op.drop_table("audit_events")
    op.drop_table("assessments")
    op.drop_table("bom_items")
    op.drop_table("cases")
