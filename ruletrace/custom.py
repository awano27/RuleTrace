"""Run user-defined rules on bounded synthetic fixtures in a fresh SQLite database."""
from collections import Counter
import json
import math
import operator
from pathlib import Path
import re
import sqlite3
import time

from . import Problem, boundaries

POLICY = json.loads((Path(__file__).parent / "samples" / "custom.json").read_text("utf-8"))
OPS = {">=": operator.ge, ">": operator.gt, "<=": operator.le,
       "<": operator.lt, "=": operator.eq, "!=": operator.ne}
FORMAT = "カスタムルールの JSON と入力例を確認してください。"
NAMES = "表名と列名は半角英字または _ で始まる英数字と _ の63文字以内です。予約語と重複は使えません。"
VALUES = "入力行と期待値の列数・型・上限を確認してください。"
QUERY = "定義した表を使い、読み取り専用の SELECT を1文入力してください。"
OUTPUT = "出力の列名と順序が一致しません。AS で期待する列名を指定してください。"


def require(condition, message=FORMAT):
    if not condition:
        raise Problem(message)


def keys(obj, names):
    require(isinstance(obj, dict) and set(obj) == set(names.split()))


def integer(value):
    return type(value) is int and abs(value) <= POLICY["magnitude"]


def sequence(items, limit, minimum=1):
    require(isinstance(items, list) and minimum <= len(items) <= limit, VALUES)
    return items


def label(value):
    require(isinstance(value, str) and value.strip() and len(value) <= 64 and "\0" not in value)


def identifiers(names):
    seen = set()
    for name in names:
        require(isinstance(name, str) and re.fullmatch(POLICY["ident"], name, re.ASCII), NAMES)
        lower = name.lower()
        require(lower not in seen and lower not in POLICY["reserved"]
                and not lower.startswith("sqlite_") and lower not in {"__proto__", "constructor", "prototype"}, NAMES)
        seen.add(lower)


def cell(value, kind=None):
    if value is None:
        return True
    if isinstance(value, str):
        return kind in (None, "TEXT") and len(value) <= 256 and "\0" not in value
    return (kind != "TEXT" and (integer(value) or
            (kind != "INTEGER" and type(value) is float and math.isfinite(value)
             and abs(value) <= POLICY["magnitude"])))


def validate(spec):
    require(isinstance(spec, dict))
    if spec.get("kind") == "threshold":
        keys(spec, "kind table id input output op limit yes no values")
        identifiers([spec["table"]])
        identifiers([spec["id"], spec["input"], spec["output"]])
        require(spec["op"] in POLICY["ops"] and all(integer(spec[k]) for k in ("limit", "yes", "no")))
        require(abs(spec["limit"]) < POLICY["magnitude"], VALUES)
        values = sequence(spec["values"], POLICY["cases"], 0)
        require(all(map(integer, values)) and len(set(values)) == len(values), VALUES)
        return
    keys(spec, "kind tables output cases")
    require(spec["kind"] == "cases")
    tables = sequence(spec["tables"], POLICY["tables"])
    for table in tables:
        keys(table, "name columns")
        for c in sequence(table["columns"], POLICY["columns"]):
            keys(c, "name type")
            require(c["type"] in POLICY["types"], VALUES)
        identifiers(c["name"] for c in table["columns"])
    names = [table["name"] for table in tables]
    identifiers(names)
    identifiers(sequence(spec["output"], POLICY["columns"]))
    for case in sequence(spec["cases"], POLICY["cases"]):
        keys(case, "name rows expected")
        label(case["name"])
        require(isinstance(case["rows"], dict) and set(case["rows"]) == set(names), VALUES)
        for t in tables:
            for row in sequence(case["rows"][t["name"]], POLICY["rows"], 0):
                columns = t["columns"]
                require(isinstance(row, list) and len(row) == len(columns)
                        and all(cell(v, c["type"]) for v, c in zip(row, columns)), VALUES)
        for row in sequence(case["expected"], POLICY["outputRows"], 0):
            require(isinstance(row, list) and len(row) == len(spec["output"]) and all(map(cell, row)), VALUES)


def plan(record, sql):
    require(isinstance(record, dict))
    keys(record, "format name spec" + (" sql" if "sql" in record else ""))
    require(record["format"] == POLICY["format"])
    label(record["name"])
    require(len(json.dumps(record, ensure_ascii=False, separators=(",", ":")).encode("utf-8")) <= POLICY["maxChars"])
    if "sql" in record:
        require(isinstance(record["sql"], str) and 0 < len(record["sql"]) <= 6000)
    spec = record["spec"]
    validate(spec)
    if spec["kind"] == "cases":
        return spec, None
    name, key, column = spec["table"], spec["id"], spec["input"]
    definitions = {key: "TEXT", column: "INTEGER"}
    tables = [{"name": name, "columns": [{"name": c, "type": t} for c, t in definitions.items()]}]
    terms, points, truncated, partial = boundaries.analyze(sql, "custom", {"custom": {"table": name, "columns": definitions}})
    limit = spec["limit"]
    fixed = [limit - 1, limit, limit + 1] + spec["values"]
    values = dict.fromkeys(fixed + [p["value"] for p in points])
    checks = []
    for i, value in enumerate(values, 1):
        expected = spec["yes"] if OPS[spec["op"]](value, limit) else spec["no"]
        rid = f"R{i}"
        checks.append({"name": str(value), "value": value, "derived": value not in fixed,
                       "rows": {name: [[rid, value]]}, "expected": [[rid, expected]]})
    return {"tables": tables, "output": [key, spec["output"]], "cases": checks}, dict(
        terms=terms, partial=partial, truncated=truncated)


def query(text):
    require(isinstance(text, str) and 0 < len(text) <= 6000 and "\0" not in text, QUERY)
    sql = text.strip().removesuffix(";").strip()
    words = re.sub(r"'(?:''|[^'])*'", " '' ", sql).replace("''", "0").lower()
    require(re.match(r"^select\s", words) and not re.search(r"[^a-z0-9_.,=<>+*/%()\s!-]|--|/\*", words), QUERY)
    require(len(re.findall(r"\bselect\b", words)) == 1 and len(re.findall(r"\bfrom\b", words)) == 1
            and len(re.findall(r"\bjoin\b", words)) < POLICY["tables"], QUERY)
    require(not re.search(r"\b(pragma|attach|detach|insert|drop|create|update|delete|alter|with|limit|offset|"
                          r"union|intersect|except|cross|natural|right|full|returning|replace|cast|collate|over|"
                          r"window|recursive|sqlite_\w*|load_extension|like|glob|regexp|match)\b", words), QUERY)
    source = re.split(r"\bfrom\b", words)[1]
    source = re.split(r"\b(?:where|group|having|order)\b", source)[0]
    require("," not in source and "(" not in source and ")" not in source, QUERY)
    allowed = set(POLICY["functions"]) | set("select case when and or where then else in not on between having distinct".split())
    require(all(v in allowed for v in re.findall(r"\b(\w+)\s*\(", words)), QUERY)
    return sql


def _execute(test, case, sql, deadline):
    connection = sqlite3.connect(":memory:")
    try:
        tables = {}
        for t in test["tables"]:
            name = t["name"]
            columns = t["columns"]
            tables[name] = {c["name"] for c in columns}
            decl = ", ".join('"{}" {}'.format(c["name"], c["type"]) for c in columns)
            connection.execute(f'CREATE TABLE "{name}" ({decl})')
            placeholders = ",".join("?" for _ in columns)
            connection.executemany(f'INSERT INTO "{name}" VALUES ({placeholders})', case["rows"][name])
        connection.execute("PRAGMA query_only=ON")
        connection.setlimit(sqlite3.SQLITE_LIMIT_LENGTH, 100_000)
        connection.setlimit(sqlite3.SQLITE_LIMIT_EXPR_DEPTH, 40)
        connection.setlimit(sqlite3.SQLITE_LIMIT_COLUMN, 20)

        def guard(action, table, col, db, src):
            ok = (action == sqlite3.SQLITE_SELECT or
                  (action == sqlite3.SQLITE_READ and table in tables and (not col or col in tables[table])) or
                  (action == sqlite3.SQLITE_FUNCTION and col in POLICY["functions"]))
            return sqlite3.SQLITE_OK if ok else sqlite3.SQLITE_DENY

        connection.set_authorizer(guard)
        connection.set_progress_handler(lambda: int(time.monotonic() > deadline), 250)
        cursor = connection.execute(sql)
        require([col[0].lower() for col in cursor.description] == [c.lower() for c in test["output"]], OUTPUT)
        result = cursor.fetchmany(POLICY["outputRows"] + 1)
        require(len(result) <= POLICY["outputRows"] and all(cell(v) for row in result for v in row), VALUES)
        return [list(row) for row in result]
    except sqlite3.Error:
        raise Problem("SQL を実行できません。表名、列名、式、処理量を確認してください。") from None
    finally:
        connection.close()


def inspect(record, text):
    sql = query(text)
    test, analysis = plan(record, sql)
    end = time.monotonic() + 2
    checks = []
    for case in test["cases"]:
        require(time.monotonic() <= end, "検証の制限時間を超えました。")
        actual = _execute(test, case, sql, end)
        ok = Counter(map(tuple, case["expected"])) == Counter(map(tuple, actual))
        checks.append({**case, "actual": actual, "ok": ok})
    return {"state": "pass" if all(c["ok"] for c in checks) else "fail",
            "checks": checks, "analysis": analysis}


def report(record, sql):
    """Keep row contents, SQL and user-provided labels out of routine CI logs."""
    result = inspect(record, sql)
    return {"state": result["state"], "cases": len(result["checks"]),
            "failed": [i for i, c in enumerate(result["checks"], 1) if not c["ok"]],
            "partial": bool(result["analysis"] and
                            (result["analysis"]["partial"] or result["analysis"]["truncated"]))}
