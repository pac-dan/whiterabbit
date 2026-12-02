"""Add missing columns at startup (GAPS.md G-06).

After db.create_all(), add_missing_columns() adds any column a model has that
its table lacks. Only nullable columns are added, with ALTER TABLE ADD COLUMN,
which works on SQLite and Postgres. A failure because another instance added
the column first is ignored. No Alembic step is needed for the owner.
"""
import logging

from sqlalchemy import inspect, text

logger = logging.getLogger(__name__)


def add_missing_columns(db):
    """Add every missing nullable model column; return the 'table.column' names added."""
    engine = db.engine
    dialect = engine.dialect
    quote = dialect.identifier_preparer.quote
    added = []

    existing_tables = set(inspect(engine).get_table_names())
    for table in db.metadata.sorted_tables:
        if table.name not in existing_tables:
            continue
        have = {c['name'] for c in inspect(engine).get_columns(table.name)}
        for column in table.columns:
            if column.name in have:
                continue
            if not column.nullable or column.primary_key:
                logger.warning('Column %s.%s is missing and is not nullable; not added',
                               table.name, column.name)
                continue
            col_type = column.type.compile(dialect=dialect)
            sql = f'ALTER TABLE {quote(table.name)} ADD COLUMN {quote(column.name)} {col_type}'
            try:
                with engine.begin() as conn:
                    conn.execute(text(sql))
                added.append(f'{table.name}.{column.name}')
                logger.info('Added column %s.%s', table.name, column.name)
            except Exception as exc:
                now = {c['name'] for c in inspect(engine).get_columns(table.name)}
                if column.name in now:  # another instance got there first
                    continue
                logger.warning('Column %s.%s not added: %s', table.name, column.name, exc)
    return added
