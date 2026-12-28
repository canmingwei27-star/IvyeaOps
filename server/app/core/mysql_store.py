"""Connection and transaction helpers for MySQL-backed modules."""
from contextlib import contextmanager
import os
from functools import lru_cache


def enabled():
    return os.getenv("WEB1_MYSQL_CORE") == "1"


def connect(**options):
    import pymysql

    return pymysql.connect(
        host=os.environ["DB_HOST"], port=int(os.getenv("DB_PORT", "3306")),
        user=os.environ["DB_USER"], password=os.environ["DB_PASSWORD"],
        database=os.environ["DB_NAME"], charset="utf8mb4", connect_timeout=5,
        read_timeout=10, write_timeout=10, **options,
    )


class Record:
    """Expose both named fields and positional values to business queries."""

    def __init__(self, columns, values):
        self._values = values
        self._fields = dict(zip(columns, values))

    def keys(self):
        return self._fields.keys()

    def __getitem__(self, key):
        return self._fields[key] if isinstance(key, str) else self._values[key]

    def __iter__(self):
        return iter(self._values)

    def __len__(self):
        return len(self._values)


def _record_cursor():
    from pymysql.cursors import Cursor

    class RecordCursor(Cursor):
        def _do_get_result(self):
            super()._do_get_result()
            if self.description and self._rows:
                columns = [field[0] for field in self.description]
                self._rows = [Record(columns, values) for values in self._rows]

    return RecordCursor


def _statement(sql):
    if sql.startswith("INSERT OR REPLACE INTO "):
        sql = sql.replace("INSERT OR REPLACE INTO ", "REPLACE INTO ", 1)
    if sql.startswith("INSERT OR IGNORE INTO "):
        sql = sql.replace("INSERT OR IGNORE INTO ", "INSERT IGNORE INTO ", 1)
    return sql.replace("%", "%%").replace("?", "%s")


class StoreCursor:
    def __init__(self, cursor):
        self.cursor = cursor

    def commit(self):
        self.cursor.connection.commit()

    def executemany(self, sql, rows):
        return self.cursor.executemany(_statement(sql), rows)

    def execute(self, sql, params=()):
        self.cursor.execute(_statement(sql), params)
        return self.cursor


@contextmanager
def transaction():
    from pymysql.constants import CLIENT
    from pymysql.cursors import DictCursor

    with connect(cursorclass=DictCursor, client_flag=CLIENT.FOUND_ROWS) as connection:
        with connection.cursor() as cursor:
            try:
                yield StoreCursor(cursor)
                connection.commit()
            except BaseException:
                connection.rollback()
                raise


class Connection:
    """Own a connection for modules managing their own commit and close."""

    def __init__(self, *, dictionaries=False, autocommit=False):
        from pymysql.cursors import Cursor
        from pymysql.constants import CLIENT

        self.db = connect(cursorclass=_record_cursor() if dictionaries else Cursor, autocommit=autocommit,
                          client_flag=CLIENT.FOUND_ROWS)

    def execute(self, sql, params=()):
        cursor = self.db.cursor()
        cursor.execute(_statement(sql), params)
        return cursor

    def commit(self):
        self.db.commit()

    def executemany(self, sql, rows):
        cursor = self.db.cursor()
        cursor.executemany(_statement(sql), list(rows))
        return cursor

    def rollback(self):
        self.db.rollback()

    def close(self):
        self.db.close()

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, traceback):
        try:
            if exc_type is None:
                self.commit()
            else:
                self.rollback()
        finally:
            self.close()


def ensure_schema(statements):
    _initialize(os.environ["DB_HOST"], os.getenv("DB_PORT", "3306"), os.environ["DB_NAME"], statements)


@lru_cache(maxsize=64)
def _initialize(host, port, database, statements):
    with transaction() as conn:
        for statement in statements:
            conn.execute(statement)
        conn.execute("CREATE TABLE IF NOT EXISTS module_locks (module VARCHAR(64) PRIMARY KEY) ENGINE=InnoDB")


@contextmanager
def module_transaction(lock=""):
    """Serialize state transitions across processes until commit or rollback."""
    with connect(cursorclass=_record_cursor()) as connection:
        with connection.cursor() as cursor:
            if lock:
                cursor.execute(
                    "INSERT INTO module_locks (module) VALUES (%s) ON DUPLICATE KEY UPDATE module=module",
                    (lock,),
                )
            yield StoreCursor(cursor)
            connection.commit()
