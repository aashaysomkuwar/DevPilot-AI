from alembic import context

from app.db import Base, engine, pg

with engine.connect() as conn:
    context.configure(connection=conn, target_metadata=Base.metadata, compare_type=True)
    with context.begin_transaction():
        if pg:
            conn.exec_driver_sql("CREATE EXTENSION IF NOT EXISTS vector")
        context.run_migrations()
