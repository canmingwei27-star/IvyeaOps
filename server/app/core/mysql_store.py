"""Connection and transaction helpers for MySQL-backed modules."""
from contextlib import contextmanager
import os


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


class StoreCursor:
    def __init__(self, cursor):
        self.cursor = cursor

    def commit(self):
        self.cursor.connection.commit()

    def executemany(self, sql, rows):
        return self.cursor.executemany(sql.replace("?", "%s"), rows)

    def execute(self, sql, params=()):
        self.cursor.execute(sql.replace("?", "%s"), params)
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
