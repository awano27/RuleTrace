"""Bounded, local SQLite checks. No connection to a business database."""
import csv
import json
import re
import sqlite3
import time
from collections import Counter
from difflib import SequenceMatcher
from pathlib import Path

from . import Problem

SAMPLES = Path(__file__).with_name("samples")
DEFAULT = json.loads((SAMPLES/"schema.json").read_text("utf-8"))
BOOK = {"bookings":{"table":"bookings","columns":{"booking_id":"TEXT","minutes_left":"INTEGER"}}}
LIMIT = 500
IDENT = re.compile(r"[a-zA-Z_]\w{0,62}",re.ASCII)
PAIR = re.compile(r"\b([a-z_]\w*)\.(\w+)\s*=\s*([a-z_]\w*)\.(\w+)\b", re.I)
ROLES = ("orders","payments")

def validate_schema(schema):
    try:
        if set(schema)-{"orders","payments","constraints"} or len(schema.get("constraints",[]))>30:
            raise Problem("スキーマに未対応の項目があります。")
        for role in ROLES:
            st = schema[role]
            if set(st)!={"table","columns","labels","blank"}:
                raise Problem("未定義の表設定です。")
            cols = st["columns"]
            names = [st["table"], *cols]
            if any(not IDENT.fullmatch(n) or n.lower().startswith("sqlite_") for n in names):
                raise Problem("表名・列名には英数字と下線を使ってください。")
            if len(cols)!=len(DEFAULT[role]["columns"]) or st.get("blank") not in ("null","empty"):
                raise Problem("スキーマの列数・空欄設定が不正です。")
            if list(cols.values())[-1]!="INTEGER":
                raise Problem("金額は整数で指定してください。")
            if any(t!="TEXT" for t in list(cols.values())[:-1]):
                raise Problem("ID・結合キーは文字列で統一してください。","review")
            if not isinstance(st["labels"],list) or len(st["labels"])!=len(cols) or not all(isinstance(s,str) and len(s)<=60 for s in st["labels"]):
                raise Problem("列の表示名を確認してください。")
        if schema["orders"]["table"].lower()==schema["payments"]["table"].lower():
            raise Problem("異なる2表を指定してください。")
        for c in schema.get("constraints",[]):
            extra = {"range":{"min","max"},"reference":{"to","keys"}}.get(c["kind"],set())
            if set(c)!={"table","kind","cols","source","confirmed"}|extra:
                raise Problem("未定義の制約設定です。")
            if c["kind"] not in ["unique","required","range","equal","different","reference"] or c["table"] not in ROLES:
                raise Problem("対象外の制約です。")
            if not isinstance(c["confirmed"],bool) or c["source"] not in ["human","copilot","answer"]:
                raise Problem("制約の出所と確認状態を指定してください。")
            if not c["cols"] or not set(c["cols"])<=set(schema[c["table"]]["columns"]):
                raise Problem("制約の列が存在しません。")
            if c["kind"] in ["equal","different"] and len(c["cols"])!=2:
                raise Problem("2列を指定してください。")
            if c["kind"]=="reference" and (c["to"] not in ROLES or len(c["keys"])!=len(c["cols"]) or
                                           not set(c["keys"])<=set(schema[c["to"]]["columns"])):
                raise Problem("参照先の列を確認してください。")
            if c["kind"]=="range" and (len(c["cols"])!=1 or any(type(c[k]) not in (int,str)
                    or (type(c[k])==int and abs(c[k])>10**15) for k in ("min","max")) or c["min"]>c["max"]):
                raise Problem("値域が不正です。")
    except (TypeError, KeyError, IndexError):
        raise Problem("スキーマの形式を確認してください。") from None

def violations(schema, data):
    tables={k:[dict(zip(schema[k]["columns"],r,strict=True)) for r in data[k]] for k in ROLES}
    result=[]
    for c in schema.get("constraints",[]):
        if not c["confirmed"]:
            continue
        keys = [tuple(r[x] for x in c["cols"]) for r in tables[c["table"]]]
        freq=Counter(keys)
        kind=c["kind"]
        refs = {tuple(r[x] for x in c["keys"]) for r in tables[c["to"]]} if kind=="reference" else set()
        def valid(k):
            if kind=="unique": return freq[k]==1
            if kind=="required": return None not in k
            if kind=="equal": return k[0]==k[1]
            if kind=="different": return k[0]!=k[1]
            if kind=="reference": return k in refs
            return k[0] is not None and c["min"]<=k[0]<=c["max"]
        try:
            result.append(sum(not valid(k) for k in keys))
        except TypeError:
            raise Problem("値域と列の型が一致しません。") from None
    return result

def read_csv(schema, role, path, encoding="utf-8-sig", delim=","):
    if delim not in [",","\t",";"] or encoding not in ["utf-8-sig","cp932"]:
        raise Problem("区切りまたは文字コードを確認してください。")
    st=schema[role]
    rows=[]
    try:
        with path.open(encoding=encoding,newline="") as f:
            r=csv.reader(f,delimiter=delim,strict=True)
            if next(r)!=list(st["columns"]):
                raise Problem("CSV列が宣言と異なります。")
            for line in r:
                if len(rows)>=LIMIT or len(line)!=len(st["columns"]) or any(len(x)>256 for x in line):
                    raise Problem("CSVの行数・列数または長さが対象外です。")
                if not re.fullmatch(r"-?[0-9]{1,15}",line[-1]):
                    raise Problem("CSV金額は整数で指定してください。")
                rows.append([x if x or st["blank"]=="empty" else None for x in line[:-1]]+[int(line[-1])])
    except (OSError, UnicodeError, csv.Error, StopIteration):
        raise Problem("CSVを読み取れません。") from None
    if any(x[0] is None or x[0]=="" for x in rows) or len({x[0] for x in rows})!=len(rows):
        raise Problem("入力の行IDが空欄または重複しています。","review")
    return rows

def check_sql(sql, kind):
    if not isinstance(sql,str) or len(sql)>6000:
        raise Problem("SQLは6,000文字までです。")
    sql=sql.strip().removesuffix(";").strip()
    if not re.match(r"^select\s",sql,re.I) or re.search(
            r";|--|/\*|\x00|\b(attach|detach|pragma|update|delete|drop|insert|alter|create|with|limit|offset|intersect|except|group|having|cross|left|right|outer|full|natural|collate|cast|returning|replace|load_extension|sqlite_\w+)\b",sql,re.I):
        raise Problem("読み取り専用の対応SELECTを指定してください。")
    # No arbitrary literal strings: a submitted query must not echo private
    # material in an output column. These literals are the sample IDs only.
    if re.search(r"""['"`\[\]]""", re.sub(r"'(?:[OPB]\d+|)'","",sql)):
        raise Problem("SQL内の文字列リテラルや引用識別子は対象外です。")
    pieces=re.split(r"\bunion\s+all\b",sql,flags=re.I)
    if len(pieces)>3 or re.search(r"\bunion\b",''.join(pieces),re.I):
        raise Problem("対象外の集合演算です。")
    for s in pieces:
        if len(re.findall(r"\bselect\b",s,re.I))!=1 or len(re.findall(r"\bfrom\b",s,re.I))!=1:
            raise Problem("入れ子のSQLには対応していません。")
        if kind=="orders":
            match=re.search(r"\bfrom\s+\w+(?:\s+(?:as\s+)?\w+)?\s+(?:inner\s+)?join\s+\w+(?:\s+(?:as\s+)?\w+)?\s+on\s+(.+?)(?=\s+where\b|\s+order\s+by\b|$)",s.strip(),re.I|re.S)
            if not match or not all(PAIR.fullmatch(t.strip()) for t in re.split(r"\band\b",match[1],flags=re.I)):
                raise Problem("注文と決済の2表を、別名付きの等値 INNER JOIN で指定してください。")
        elif not re.search(r"\bfrom\s+bookings\s*(?:where\b|order\s+by\b|$)",s.strip(),re.I):
            raise Problem("bookings 表に対するSELECTが必要です。")
    return sql

def execute(schema, data, sql, kind="orders", timeout=0.4):
    sql=check_sql(sql,kind)
    if kind=="orders":
        for segment in re.split(r"\bunion\s+all\b",sql,flags=re.I):
            aliases={}
            for table,alias in re.findall(r"\b(?:from|join)\s+(\w+)\s+(?:as\s+)?(\w+)",segment,re.I):
                for role in ROLES:
                    if table.lower()==schema[role]["table"].lower():
                        aliases[alias.lower()]={n.lower():t for n,t in schema[role]["columns"].items()}
            if len(aliases)!=2:
                raise Problem("2表それぞれに別の別名を指定してください。")
            for a,c,b,d in PAIR.findall(segment.lower()):
                if aliases.get(a,{}).get(c)!=aliases.get(b,{}).get(d):
                    raise Problem("結合する列の型または列名を確認してください。","review")
    if timeout<=0:
        raise Problem("検証の制限時間を超えました。")
    conn=sqlite3.connect(":memory:")
    tables={}
    try:
        for role,rows in data.items():
            st=schema[role]
            table=st["table"]
            cols=st["columns"]
            tables[table]=set(cols)
            decl=", ".join(f'"{k}" {v}' for k,v in cols.items())
            conn.execute(f'CREATE TABLE "{table}" ({decl})')
            conn.executemany(f'INSERT INTO "{table}" VALUES ({",".join("?" for _ in cols)})',rows)
        conn.execute("PRAGMA query_only=ON")
        conn.setlimit(sqlite3.SQLITE_LIMIT_LENGTH,100_000)
        conn.setlimit(sqlite3.SQLITE_LIMIT_EXPR_DEPTH,40)
        conn.setlimit(sqlite3.SQLITE_LIMIT_COLUMN,16)
        def guard(action,table,col,db,src):
            ok=(action==sqlite3.SQLITE_SELECT or
                (action==sqlite3.SQLITE_READ and table in tables and col in tables[table]) or
                (action==sqlite3.SQLITE_FUNCTION and col in {"abs","coalesce","ifnull","round","nullif"}))
            return sqlite3.SQLITE_OK if ok else sqlite3.SQLITE_DENY
        end=time.monotonic()+timeout
        conn.set_authorizer(guard)
        conn.set_progress_handler(lambda: int(time.monotonic()>end),250)
        cursor=conn.execute(sql)
        width=3 if kind=="orders" else 2
        if len(cursor.description)!=width:
            raise Problem("SQLの出力列数が異なります。")
        result=cursor.fetchmany(LIMIT+1)
        if len(result)>LIMIT:
            raise Problem("検証上限の500行を超えました。")
        for r in result:
            if type(r[-1])!=int or abs(r[-1])>10**15 or any(type(v)!=str or len(v)>256 for v in r[:-1]):
                raise Problem("出力は文字列のIDと整数の金額または料率に限定しています。")
        return [list(row) for row in result]
    except sqlite3.Error as ex:
        if getattr(ex,"sqlite_errorcode",None)==sqlite3.SQLITE_INTERRUPT:
            raise Problem("検証の制限時間を超えました。") from None
        raise Problem("SQLiteで実行できません。列名・構文・許可された操作を確認してください。") from None
    finally:
        conn.close()

def alternatives(sql, schema):
    """Generate type-compatible substitutions and single conjunct deletions."""
    sql=check_sql(sql,"orders")
    out=[]
    for m in re.finditer(r"\bon\s+(.+?)(?=\s+(where|order\s+by|union\s+all)\b|$)",sql,re.I|re.S):
        pieces=re.split(r"\s+and\s+",m[1],flags=re.I)
        for i,t in enumerate(pieces):
            if len(pieces)>1:
                out.append(("drop",sql[:m.start(1)]+" AND ".join(pieces[:i]+pieces[i+1:])+sql[m.end(1):]))
            for pair in PAIR.finditer(t):
                for idx in (2,4):
                    name=pair[idx]
                    for role in ROLES:
                        cols=schema[role]["columns"]
                        if name not in cols:
                            continue
                        similar=[k for k in cols if k!=name and cols[k]==cols[name]]
                        for other in sorted(similar,key=lambda k: -SequenceMatcher(None,name,k).ratio())[:2]:
                            changed=pieces.copy()
                            changed[i]=t[:pair.start(idx)]+other+t[pair.end(idx):]
                            out.append(("replace",sql[:m.start(1)]+" AND ".join(changed)+sql[m.end(1):]))
    return out

def compare(expected, actual):
    e,a=Counter(map(tuple,expected)),Counter(map(tuple,actual))
    ek,ak=Counter(r[:-1] for r in e.elements()),Counter(r[:-1] for r in a.elements())
    missing=list((ek-ak).elements())
    extra=list((ak-ek).elements())
    dup=sum(v-1 for v in Counter(r[0] for r in actual).values())
    amount=sum((e-a).values())-len(missing)
    return {"ok":e==a,"missing":len(missing),"extra":len(extra),"duplicates":dup,"amount":amount}

def statement(kind, rule, schema, hours=24, fee=50):
    if kind=="cancel":
        op=">=" if rule=="inclusive" else ">"
        return f"SELECT booking_id, CASE WHEN minutes_left {op} {hours*60} THEN 0 ELSE {fee} END AS fee_rate\nFROM bookings;"
    k=list(schema["orders"]["columns"])
    p=list(schema["payments"]["columns"])
    store=k[1 if rule=="order" else 2]
    return (f'SELECT o.{k[0]}, p.{p[0]}, p.{p[3]}\nFROM {schema["orders"]["table"]} o\n'
            f'JOIN {schema["payments"]["table"]} p\n  ON p.{p[1]} = o.{store}\n AND p.{p[2]} = o.{k[3]};')

def examples(schema,mode="any",avoid=(),rule="order"):
    """Enumerate small contrasting inputs, trying equal-total permutations first."""
    values=set(avoid)
    def unique(v):
        while v in values:
            v = v+1 if type(v)==int else "X"+v
        return v
    a,b,x,y,oid,oid2,pid,pid2 = map(unique, ["A","B","00123","123","O1","O2","P1","P2"])
    for amount in [4000,1000,1,0]+[c["min"] for c in schema.get("constraints",[]) if c["kind"]=="range" and isinstance(c["min"],int)]:
        cash=unique(amount)
        for sale,recv,nums in [((a,b),(b,a),(x,x)),((a,a),(a,a),(x,y)),((a,a),(b,b),(x,y)),((a,b),(a,b),(x,x)),
                               ((a,b),(b,a),(x,y)),((a,b),(a,b),(x,y))]:
            if mode=="same" and sale!=recv or mode=="different" and sale==recv:
                continue
            rows={"orders":[[oid,sale[0],recv[0],nums[0],cash],[oid2,sale[1],recv[1],nums[1],cash]],
                  "payments":[[pid,sale[0],nums[0],cash],[pid2,sale[1],nums[1],cash]]}
            if rule=="pickup":
                for o,p in zip(rows["orders"],rows["payments"]):
                    p[1]=o[2]
                if nums[0]==nums[1]:
                    rows["payments"][0][1],rows["payments"][1][1]=rows["payments"][1][1],rows["payments"][0][1]
            if not any(violations(schema,rows)):
                yield rows
