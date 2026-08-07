from unittest.mock import patch

import pytest

from app.core.db import get_connection


@patch("app.core.db.get_secret", return_value="value")
@patch("app.core.db.psycopg2.connect")
def test_get_connection_closes_the_connection(mock_connect, _mock_secret):
    conn = mock_connect.return_value

    with get_connection() as yielded:
        assert yielded is conn
        conn.close.assert_not_called()

    conn.close.assert_called_once()


@patch("app.core.db.get_secret", return_value="value")
@patch("app.core.db.psycopg2.connect")
def test_get_connection_closes_on_error(mock_connect, _mock_secret):
    conn = mock_connect.return_value

    with pytest.raises(RuntimeError):
        with get_connection():
            raise RuntimeError("query failed")

    conn.close.assert_called_once()


@patch("app.core.db.get_secret", side_effect=lambda name: f"<{name}>")
@patch("app.core.db.psycopg2.connect")
def test_get_connection_requires_tls(mock_connect, _mock_secret):
    with get_connection():
        pass

    assert mock_connect.call_args.kwargs["sslmode"] == "require"
    assert mock_connect.call_args.kwargs["host"] == "<db-host>"
