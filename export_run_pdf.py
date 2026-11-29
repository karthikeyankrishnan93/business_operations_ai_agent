import sys
import json
import html
import logging
from pathlib import Path
from contextlib import closing
from psycopg2.extras import RealDictCursor
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import (
    SimpleDocTemplate,
    Paragraph,
    Spacer,
    Table,
    TableStyle,
)

from app.task4_audit_trail import (
    get_db_connection,
    redact_sensitive_data,
)

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

PROJECT_ROOT = Path(__file__).resolve().parent

def format_value(value):
    value = redact_sensitive_data(value)

    if isinstance(value, (dict, list)):
        value = json.dumps(value, indent=2, default=str)

    return html.escape(str(value if value is not None else "-"))

def export_run_pdf(run_id):
    with closing(get_db_connection()) as conn:
        with conn.cursor(cursor_factory=RealDictCursor) as cur:

            cur.execute(
                """
                SELECT run_id, user_input, status
                FROM agent_runs
                WHERE run_id = %s
                """,
                (run_id,)
            )
            run = cur.fetchone()

            if not run:
                raise ValueError("Run not found.")

            cur.execute(
                """
                SELECT created_at, event_type, thought,
                       action, action_input, observation,
                       tokens_used, status
                FROM agent_steps
                WHERE run_id = %s
                ORDER BY created_at, step_id
                """,
                (run_id,)
            )
            steps = cur.fetchall()

            cur.execute(
                """
                SELECT tool_name, status, reviewer,
                       review_comment, requested_at,
                       reviewed_at
                FROM pending_actions
                WHERE run_id = %s
                ORDER BY requested_at
                """,
                (run_id,)
            )
            approvals = cur.fetchall()

    run = redact_sensitive_data(dict(run))
    steps = [redact_sensitive_data(dict(s)) for s in steps]
    approvals = [redact_sensitive_data(dict(a)) for a in approvals]

    output_dir = PROJECT_ROOT / "outputs" / "run_reports"
    output_dir.mkdir(parents=True, exist_ok=True)

    pdf_path = output_dir / f"{run_id}_audit_trail.pdf"

    styles = getSampleStyleSheet()
    story = []

    story.append(Paragraph(
        "Business Operations AI Agent",
        styles["Title"]
    ))
    story.append(Paragraph(
        "Database Audit Trail Report",
        styles["Heading2"]
    ))
    story.append(Spacer(1, 12))

    summary = [
        ["Run ID", format_value(run["run_id"])],
        ["User Input", format_value(run["user_input"])],
        ["Status", format_value(run["status"])],
    ]

    table = Table(summary, colWidths=[35 * mm, 130 * mm])
    table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (0, -1), colors.lightgrey),
        ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("PADDING", (0, 0), (-1, -1), 7),
    ]))
    story.append(table)

    story.append(Spacer(1, 15))
    story.append(Paragraph(
        f"Agent Execution Steps ({len(steps)})",
        styles["Heading2"]
    ))

    for index, step in enumerate(steps, 1):
        story.append(Paragraph(
            f"Step {index}: {format_value(step['event_type'])}",
            styles["Heading3"]
        ))

        for label in (
            "created_at", "thought", "action",
            "action_input", "observation",
            "tokens_used", "status"
        ):
            story.append(Paragraph(
                f"<b>{label.replace('_', ' ').title()}:</b> "
                f"{format_value(step.get(label))}",
                styles["BodyText"]
            ))
            story.append(Spacer(1, 4))

    story.append(Spacer(1, 12))
    story.append(Paragraph(
        f"Approval and Rejection History ({len(approvals)})",
        styles["Heading2"]
    ))

    for index, item in enumerate(approvals, 1):
        story.append(Paragraph(
            f"Review {index}: {format_value(item['tool_name'])}",
            styles["Heading3"]
        ))

        for label in (
            "status", "reviewer", "review_comment",
            "requested_at", "reviewed_at"
        ):
            story.append(Paragraph(
                f"<b>{label.replace('_', ' ').title()}:</b> "
                f"{format_value(item.get(label))}",
                styles["BodyText"]
            ))

    story.append(Spacer(1, 12))
    story.append(Paragraph(
        "Confidentiality: Sensitive information is redacted.",
        styles["Italic"]
    ))

    document = SimpleDocTemplate(
        str(pdf_path),
        pagesize=A4,
        rightMargin=18 * mm,
        leftMargin=18 * mm,
        topMargin=18 * mm,
        bottomMargin=18 * mm
    )

    document.build(story)

    logger.info("PDF report generated: %s", pdf_path)
    return pdf_path

if __name__ == "__main__":
    if len(sys.argv) != 2:
        print("Usage: python export_run_pdf.py <run_id>")
        sys.exit(1)

    try:
        result = export_run_pdf(sys.argv[1])
        print("\nPDF EXPORT SUCCESSFUL")
        print(f"File: {result}")

    except Exception as error:
        logger.exception("PDF export failed")
        print(f"PDF export failed: {error}")
        sys.exit(1)