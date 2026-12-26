#!/usr/bin/env python3
"""Inventory an IvyeaOps data directory before switching storage engines."""

from __future__ import annotations

import argparse
import base64
import hashlib
import json
import os
import sqlite3
import sys
from collections import Counter
from contextlib import closing
from pathlib import Path

SQLITE_HEADER = b"SQLite format 3\x00"
SIDECARS = ("-wal", "-shm", "-journal")


def _identifier(name: str) -> str:
    return '"' + name.replace('"', '""') + '"'


def _database(path: Path, count_rows: bool) -> dict:
    uri = path.as_uri() + "?mode=ro"
    with closing(sqlite3.connect(uri, uri=True)) as conn:
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA query_only=ON")
        conn.execute("BEGIN")
        entries = conn.execute(
            "SELECT name, type, tbl_name, sql FROM sqlite_master "
            "WHERE name NOT GLOB 'sqlite_*' ORDER BY type, name"
        ).fetchall()
        objects = []
        for row in entries:
            item = dict(row)
            if row["type"] == "table":
                name = _identifier(row["name"])
                item["columns"] = [
                    dict(col) for col in conn.execute(f"PRAGMA table_xinfo({name})")
                ]
                item["foreign_keys"] = [
                    dict(key) for key in conn.execute(f"PRAGMA foreign_key_list({name})")
                ]
                if count_rows:
                    item["rows"] = conn.execute(f"SELECT COUNT(*) FROM {name}").fetchone()[0]
            objects.append(item)
        return {
            "user_version": conn.execute("PRAGMA user_version").fetchone()[0],
            "objects": objects,
        }


def inventory(data_dir: Path, *, count_rows: bool = False) -> dict:
    """Read only schema and optional row counts. File values and credentials stay private."""
    root = data_dir.resolve(strict=True)
    if not root.is_dir():
        raise ValueError("输入必须是 IvyeaOps 数据目录")

    databases = []
    file_types: Counter = Counter()
    file_bytes: Counter = Counter()
    issues = []
    for path in sorted(root.rglob("*")):
        relative = path.relative_to(root)
        if path.is_symlink():
            issues.append({"path": relative.as_posix(), "reason": "symlink_skipped"})
            continue
        if path.is_dir() or relative.parts[0] in ("backups", "logs"):
            continue
        if path.name.endswith(SIDECARS):
            continue
        try:
            if not path.is_file():
                issues.append({"path": relative.as_posix(), "reason": "not_regular_file"})
                continue
            with path.open("rb") as handle:
                sqlite_header = handle.read(len(SQLITE_HEADER)) == SQLITE_HEADER
            if sqlite_header:
                databases.append({
                    "path": relative.as_posix(),
                    "wal_present": path.with_name(path.name + "-wal").exists(),
                    **_database(path, count_rows),
                })
            elif path.suffix.lower() in {".sqlite", ".sqlite3", ".db"}:
                issues.append({"path": relative.as_posix(), "reason": "unrecognized_database"})
            else:
                suffix = path.suffix.lower() or "(none)"
                file_types[suffix] += 1
                file_bytes[suffix] += path.stat().st_size
        except (OSError, sqlite3.Error) as exc:
            issues.append({"path": relative.as_posix(), "reason": type(exc).__name__})
    return {
        "databases": databases,
        "files_by_extension": {
            extension: {"files": count, "bytes": file_bytes[extension]}
            for extension, count in sorted(file_types.items())
        },
        "issues": issues,
    }


def _mysql_identifier(name: str) -> str:
    if not isinstance(name, str) or not name or "\x00" in name or len(name) > 64:
        raise ValueError("MySQL 表名或列名无效")
    return "`" + name.replace("`", "``") + "`"


def _row_digest(row) -> int:
    fields = []
    for value in row:
        if isinstance(value, (bytes, bytearray, memoryview)):
            fields.append(["binary", base64.b64encode(value).decode("ascii")])
        elif value is None or isinstance(value, (str, int, float)):
            fields.append([type(value).__name__, value])
        else:
            raise ValueError(f"未核对的字段类型 {type(value).__name__}")
    payload = json.dumps(fields, ensure_ascii=False, separators=(",", ":"), allow_nan=False)
    return int.from_bytes(hashlib.sha256(payload.encode("utf-8")).digest(), "big")


def _copy_table(source, mysql, table: str, destination: str, columns: list[str]) -> dict:
    selected = ", ".join(_identifier(col) for col in columns)
    target_columns = ", ".join(_mysql_identifier(col) for col in columns)
    dest = _mysql_identifier(destination)
    marks = ",".join("%s" for _ in columns)
    source_rows = source.execute(f"SELECT {selected} FROM {_identifier(table)}")
    count = 0
    fingerprint = 0
    modulus = 2 ** 256
    with mysql.cursor() as target:
        while batch := source_rows.fetchmany(500):
            for row in batch:
                fingerprint = (fingerprint + _row_digest(row)) % modulus
            target.executemany(f"INSERT INTO {dest} ({target_columns}) VALUES ({marks})", batch)
            count += len(batch)

    # Streaming query bounds memory for large report tables. Accumulating hashes
    # as a multiset lets source and destination use different row orders.
    from pymysql.cursors import SSCursor

    actual_count = 0
    actual_digest = 0
    with mysql.cursor(SSCursor) as verify:
        verify.execute(f"SELECT {target_columns} FROM {dest}")
        for row in verify:
            actual_digest = (actual_digest + _row_digest(row)) % modulus
            actual_count += 1
    if (actual_count, actual_digest) != (count, fingerprint):
        raise ValueError(f"MySQL 数据校验失败：{destination}")
    return {"table": destination, "rows": count}


def _require_target(cursor, name: str, columns: list[str]) -> None:
    # Open the table inside the transaction to hold its MySQL metadata lock
    # while verifying the engine and copying data.
    ident = _mysql_identifier(name)
    cursor.execute(f"SELECT 1 FROM {ident} LIMIT 1 FOR UPDATE")
    if cursor.fetchone() is not None:
        raise ValueError(f"MySQL 目标表已有数据：{name}")
    cursor.execute(
        "SELECT ENGINE FROM information_schema.TABLES WHERE TABLE_SCHEMA=DATABASE() AND TABLE_NAME=%s",
        (name,),
    )
    engine = cursor.fetchone()
    if not engine or engine[0] != "InnoDB":
        raise ValueError(f"目标表必须是 InnoDB：{name}")
    cursor.execute(f"SHOW COLUMNS FROM {ident}")
    if {row[0] for row in cursor.fetchall()} != set(columns):
        raise ValueError(f"MySQL 目标表字段与 SQLite 字段不一致：{name}")


def copy_sqlite(data_dir: Path, mapping: dict) -> list[dict]:
    """Copy every table in the preflight report into empty, reviewed MySQL tables."""
    import pymysql

    root = data_dir.resolve(strict=True)
    report = inventory(root)
    if report["issues"]:
        raise ValueError("源目录有未识别数据，须先核对盘点结果")
    if not isinstance(mapping, dict):
        raise ValueError("迁移映射必须是 JSON 对象")
    required = {
        (db["path"], obj["name"])
        for db in report["databases"]
        for obj in db["objects"]
        if obj["type"] == "table"
    }
    if not required or any(not isinstance(tables, dict) for tables in mapping.values()):
        raise ValueError("源目录没有业务表，或者迁移映射无效")
    supplied = {(path, table) for path, tables in mapping.items() for table in tables}
    if supplied != required:
        missing = sorted(required - supplied)
        unexpected = sorted(supplied - required)
        raise ValueError(f"映射必须覆盖所有源表，缺少 {missing}，多出 {unexpected}")
    outputs = [dest for tables in mapping.values() for dest in tables.values()]
    for name in outputs:
        _mysql_identifier(name)
    if len({name.casefold() for name in outputs}) != len(outputs):
        raise ValueError("MySQL 目标表名重复")

    settings = {key: os.environ.get(f"IVYEA_OPS_MYSQL_{key.upper()}") for key in
                ("host", "user", "password", "database")}
    if not all(settings.values()):
        raise ValueError("缺少 MySQL 连接环境变量（HOST、USER、PASSWORD、DATABASE）")
    ca = os.environ.get("IVYEA_OPS_MYSQL_SSL_CA")
    with closing(pymysql.connect(
        **settings, port=int(os.environ.get("IVYEA_OPS_MYSQL_PORT", "3306")),
        charset="utf8mb4", autocommit=False, connect_timeout=5,
        ssl_ca=ca, ssl_verify_cert=bool(ca), ssl_verify_identity=bool(ca),
    )) as mysql:
        mysql.begin()
        try:
            items = []
            with mysql.cursor() as cur:
                cur.execute("SELECT @@SESSION.sql_mode")
                modes = set(cur.fetchone()[0].split(","))
                if not (modes & {"STRICT_ALL_TABLES", "STRICT_TRANS_TABLES"}):
                    raise ValueError("MySQL 必须开启严格模式")
                for db in report["databases"]:
                    path = db["path"]
                    if path not in mapping:
                        continue
                    with closing(sqlite3.connect((root / path).as_uri() + "?mode=ro", uri=True)) as source:
                        source.execute("PRAGMA query_only=ON")
                        source.execute("BEGIN")
                        # The reviewed mapping defines parent-before-child import order.
                        for table, destination in mapping[path].items():
                            columns = [row[1] for row in source.execute(
                                f"PRAGMA table_info({_identifier(table)})"
                            )]
                            _require_target(cur, destination, columns)
                            items.append(_copy_table(source, mysql, table, destination, columns))
            mysql.commit()
        except BaseException:
            mysql.rollback()
            raise
    return items


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("data_dir", type=Path)
    parser.add_argument("--count-rows", action="store_true", help="对每张表读取行数")
    parser.add_argument("--copy-sqlite", type=Path, metavar="MAPPING",
                        help="从离线数据快照导入映射中的表，目标必须是空的 InnoDB 表")
    args = parser.parse_args()
    try:
        if args.copy_sqlite:
            mapping = json.loads(args.copy_sqlite.read_text(encoding="utf-8"))
            report = {"copied": copy_sqlite(args.data_dir, mapping), "issues": []}
        else:
            report = inventory(args.data_dir, count_rows=args.count_rows)
    except (OSError, ValueError) as exc:
        parser.exit(2, f"{exc}\n")
    output = json.dumps(report, ensure_ascii=False, indent=2)
    sys.stdout.buffer.write(output.encode("utf-8") + b"\n")
    return int(bool(report["issues"]))


if __name__ == "__main__":
    sys.exit(main())
