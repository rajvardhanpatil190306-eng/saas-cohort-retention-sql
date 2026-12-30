"""Execute all SaaS cohort & churn SQL scripts and print formatted results."""

from pathlib import Path
import sqlite3

ROOT_DIR = Path(__file__).resolve().parent.parent
DB_PATH = ROOT_DIR / "data" / "saas_analytics.db"
SQL_FILES = [
    ROOT_DIR / "sql" / "02_cohort_retention.sql",
    ROOT_DIR / "sql" / "03_ltv_and_churn_lifespan.sql",
    ROOT_DIR / "sql" / "04_early_warning_signals.sql",
]


def split_sql_statements(sql_text: str) -> list[str]:
    """Split a SQL file into individual non-empty statements."""
    statements = []
    current = []
    for line in sql_text.splitlines():
        stripped = line.strip()
        if stripped.startswith("--") or not stripped:
            if not current:
                continue
        current.append(line)
        if stripped.endswith(";"):
            stmt = "\n".join(current).strip()
            if stmt:
                statements.append(stmt)
            current = []
    if current:
        stmt = "\n".join(current).strip()
        if stmt:
            statements.append(stmt)
    return statements


def format_table(headers: list[str], rows: list[tuple]) -> str:
    """Format query output as a clean ASCII table."""
    if not rows:
        return "(0 rows)"
    str_rows = [[str(val) if val is not None else "-" for val in row] for row in rows]
    widths = [
        max(len(headers[i]), max(len(r[i]) for r in str_rows))
        for i in range(len(headers))
    ]
    sep = "+-" + "-+-".join("-" * w for w in widths) + "-+"
    header_line = "| " + " | ".join(headers[i].ljust(widths[i]) for i in range(len(headers))) + " |"
    lines = [sep, header_line, sep]
    for r in str_rows:
        lines.append("| " + " | ".join(r[i].ljust(widths[i]) for i in range(len(headers))) + " |")
    lines.append(sep)
    return "\n".join(lines)


def main() -> None:
    if not DB_PATH.exists():
        raise FileNotFoundError(
            f"Database not found at {DB_PATH}. Run scripts/generate_data.py first."
        )

    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()

    for sql_file in SQL_FILES:
        print(f"\n{'=' * 78}")
        print(f"FILE: {sql_file.name}")
        print("=" * 78)
        statements = split_sql_statements(sql_file.read_text(encoding="utf-8"))
        for idx, stmt in enumerate(statements, start=1):
            print(f"\n--- Query {idx} ---")
            cursor.execute(stmt)
            headers = [desc[0] for desc in cursor.description] if cursor.description else []
            rows = cursor.fetchall()
            print(format_table(headers, rows))

    conn.close()


if __name__ == "__main__":
    main()
