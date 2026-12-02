import os
from contextlib import contextmanager

import psycopg
from psycopg.rows import dict_row


@contextmanager
def tx(role: str, tenant: str | None = None):
    """Una transazione per chiamata. role: API | AUTH | WORKER (DSN distinti)."""
    with psycopg.connect(os.environ[f"{role}_DSN"], row_factory=dict_row) as conn:
        if tenant:
            # equivalente parametrico di SET LOCAL: attiva la RLS
            conn.execute("SELECT set_config('app.tenant_id', %s, true)", (str(tenant),))

        def q(sql, params=()):
            cur = conn.execute(sql, params)
            return cur.fetchall() if cur.description else []

        yield q
