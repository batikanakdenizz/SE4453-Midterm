from contextlib import contextmanager

import psycopg2

from app.core.keyvault import get_secret


@contextmanager
def get_connection():
    """Yield a PostgreSQL connection and close it when the block exits.

    psycopg2's own connection context manager commits or rolls back the
    transaction but deliberately leaves the connection open for reuse. Without
    an explicit close the server accumulates one idle backend per request, so
    the connection is closed here in a finally block.
    """
    conn = psycopg2.connect(
        host=get_secret("db-host"),
        dbname=get_secret("db-name"),
        user=get_secret("db-user"),
        password=get_secret("db-password"),
        port=5432,
        sslmode="require",
    )
    try:
        with conn:
            yield conn
    finally:
        conn.close()
