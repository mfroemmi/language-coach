from alembic import context

from app import models  # noqa: F401  (registers all tables)
from app.database import Base, engine


def run(connection):
    context.configure(connection=connection, target_metadata=Base.metadata, render_as_batch=True)
    with context.begin_transaction():
        context.run_migrations()


# The app passes its own connection; the alembic command line uses the configured database.
connection = context.config.attributes.get("connection")
if connection is not None:
    run(connection)
else:
    with engine.begin() as connection:
        run(connection)
