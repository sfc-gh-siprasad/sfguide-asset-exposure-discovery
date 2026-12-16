"""One data interface, two sources: bundled CSVs (Sample) and Snowflake (Live).

Live locally:  SNOWFLAKE_CONNECTION_NAME=<connection> streamlit run app/streamlit_app.py
Live mode reads EXPOSURE_INVENTORY (a dynamic table) and OWNER_SUGGESTIONS from sql/setup.sql, can ask
Cortex (AI_EMBED + AI_COMPLETE) for a fresh owner suggestion, and writes decisions to OWNERSHIP_DECISIONS.
"""

import json
import os
from pathlib import Path

import pandas as pd

import exposure as X

DATA = Path(__file__).resolve().parents[1] / "data"
DB, SCHEMA = "EXPOSURE_DISCOVERY", "DATA"
ROLE, WAREHOUSE = "EXPOSURE_ROLE", "EXPOSURE_WH"
MODEL, EMBED = "llama3.3-70b", "snowflake-arctic-embed-m-v1.5"
TABLES = ("app_inventory", "cmdb_assets", "external_scan", "dns_records", "waf_sites", "cloud_resources")
TEXT = ["host", "status", "domain", "ip", "dns_type", "dns_target", "open_ports", "risky_ports", "http_title", "technology",
        "cert_org", "last_seen", "ci_id", "cmdb_matched_by", "owner_team", "business_service", "business_unit",
        "resource_id", "cloud", "cloud_account", "cloud_state", "tag_app", "tag_owner", "hosting"]

_CONN = None


class LiveUnavailable(Exception):
    pass


def live_configured() -> bool:
    if os.environ.get("SNOWFLAKE_CONNECTION_NAME"):
        return True
    try:
        from snowflake.snowpark.context import get_active_session
        get_active_session()
        return True
    except Exception:
        return False


def _session():
    global _CONN
    try:
        from snowflake.snowpark.context import get_active_session
        return "snowpark", get_active_session()
    except Exception:
        pass
    if _CONN is not None and not _CONN.is_closed():
        return "connector", _CONN
    try:
        import snowflake.connector
    except ImportError as exc:
        raise LiveUnavailable("Install snowflake-connector-python to use Live mode.") from exc
    name = os.environ.get("SNOWFLAKE_CONNECTION_NAME")
    if not name:
        raise LiveUnavailable("Set SNOWFLAKE_CONNECTION_NAME to a connection in your Snowflake config.")
    try:
        # qmark binding (?) everywhere: Snowpark's Session.sql only supports ?, so one query text works on both paths.
        _CONN = snowflake.connector.connect(connection_name=name, role=ROLE, warehouse=WAREHOUSE, database=DB,
                                            schema=SCHEMA, paramstyle="qmark",
                                            enable_server_session_keep_alive_auto_detection=False)
    except Exception as exc:
        raise LiveUnavailable(f"Could not connect with '{name}': {exc}") from exc
    return "connector", _CONN


def query(sql: str, params: list | None = None) -> pd.DataFrame:
    kind, h = _session()
    if kind == "snowpark":
        df = h.sql(sql, params=params).to_pandas()
    else:
        cur = h.cursor()
        try:
            cur.execute(sql, params)
            df = cur.fetch_pandas_all() if cur.description else pd.DataFrame()
        finally:
            cur.close()
    df.columns = [c.lower() for c in df.columns]
    return df


def _obj(v):
    return json.loads(v) if isinstance(v, str) else v


def sample_frames() -> dict:
    f = {n: pd.read_csv(DATA / f"{n}.csv", dtype=str, keep_default_na=False) for n in TABLES}
    inv = X.inventory(f)
    sugg = {r["host"]: X.sample_suggestion(r, f["app_inventory"]) for _, r in inv[inv["status"].isin(X.NEEDS_OWNER)].iterrows()}
    return {"inv": inv, "apps": f["app_inventory"], "suggestions": sugg}


def live_frames() -> dict:
    inv = query(f"SELECT * FROM {DB}.{SCHEMA}.EXPOSURE_INVENTORY")
    for c in TEXT:
        inv[c] = inv[c].map(lambda v: "" if v is None or (isinstance(v, float) and pd.isna(v)) else str(v))
    for c in ("in_scan", "in_dns", "in_cmdb", "in_cloud", "on_waf", "web"):
        inv[c] = inv[c].astype(bool)
    inv["severity"] = inv["severity"].astype(int)
    inv["status_rank"] = inv["status"].map(X.STATUSES.index)
    inv = inv.sort_values(["severity", "host"], ascending=[False, True]).reset_index(drop=True)
    apps = query(f"SELECT * FROM {DB}.{SCHEMA}.APP_INVENTORY ORDER BY app_id")
    return {"inv": inv, "apps": apps, "suggestions": {}}


def stored_suggestion(host: str) -> dict | None:
    df = query(f"SELECT owner_team, app_name, confidence, reason, candidates FROM {DB}.{SCHEMA}.OWNER_SUGGESTIONS "
               "WHERE host = ?", [host])
    if not len(df):
        return None
    r = df.iloc[0]
    return {"owner_team": r["owner_team"], "app_name": r["app_name"], "confidence": r["confidence"],
            "reason": r["reason"], "candidates": _obj(r["candidates"])}


def suggest_live(host: str) -> dict:
    """A fresh suggestion: embed the evidence, rank applications by cosine similarity, then AI_COMPLETE picks one.
    Uses the same prompt function (OWNER_PROMPT) as setup."""
    df = query(f"""
WITH e AS (
  SELECT host, status, evidence, AI_EMBED('{EMBED}', evidence) AS v FROM {DB}.{SCHEMA}.EXPOSURE_INVENTORY WHERE host = ?
), c AS (
  SELECT a.app_name, a.owner_team, ROUND(VECTOR_COSINE_SIMILARITY(e.v, a.emb), 3) AS similarity,
         ROW_NUMBER() OVER (ORDER BY VECTOR_COSINE_SIMILARITY(e.v, a.emb) DESC, a.app_id) AS rank
  FROM e CROSS JOIN {DB}.{SCHEMA}.APP_EMBEDDINGS a QUALIFY rank <= 3
), l AS (
  SELECT LISTAGG(rank || ') ' || app_name || ' (owner: ' || owner_team || ')', '; ') WITHIN GROUP (ORDER BY rank) AS cands,
         ARRAY_AGG(OBJECT_CONSTRUCT('app_name', app_name, 'owner_team', owner_team, 'similarity', similarity))
           WITHIN GROUP (ORDER BY rank) AS candidates
  FROM c
)
SELECT AI_COMPLETE(model => '{MODEL}', prompt => {DB}.{SCHEMA}.OWNER_PROMPT(e.status, e.evidence, l.cands),
                   model_parameters => {{'temperature': 0}},
                   response_format => TYPE OBJECT(owner_team STRING, app_name STRING, confidence STRING, reason STRING)) AS r,
       l.candidates
FROM e, l""", [host])
    r, cands = _obj(df.iloc[0]["r"]), _obj(df.iloc[0]["candidates"])
    return {**{k: r.get(k, "") for k in ("owner_team", "app_name", "confidence", "reason")}, "candidates": cands}


def save_decision(host: str, status: str, decision: str, owner_team: str, note: str) -> None:
    query(f"INSERT INTO {DB}.{SCHEMA}.OWNERSHIP_DECISIONS (host, status, decision, owner_team, note) VALUES (?, ?, ?, ?, ?)",
          [host, status, decision, owner_team, note])


def decisions(host: str) -> pd.DataFrame:
    return query(f"SELECT decided_at, decision, owner_team, note FROM {DB}.{SCHEMA}.OWNERSHIP_DECISIONS "
                 "WHERE host = ? ORDER BY decided_at DESC", [host])
