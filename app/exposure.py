"""Exposure matching: the same rules as sql/setup.sql (Part D), in pandas.

Every internet-facing name (from the external scan or public DNS) becomes one asset. It is matched to the
asset inventory (CMDB), cloud resources and the WAF, then given one coverage status and a severity.
sql/setup.sql implements the same rules in SQL; scripts/check_parity.py compares the two.
"""

import re

import pandas as pd

STATUSES = ["Dangling DNS", "Shadow IT", "Ownership gap", "Unprotected", "Managed"]
NEEDS_OWNER = ["Dangling DNS", "Shadow IT", "Ownership gap"]
STATUS_POINTS = {"Dangling DNS": 40, "Shadow IT": 30, "Ownership gap": 20, "Unprotected": 15, "Managed": 0}
RISKY_PORTS = {21, 22, 3306, 3389, 5432, 8080, 9200}
WEB_PORTS = {80, 443}
STATUS_HELP = {
    "Dangling DNS": "A DNS record points at a cloud resource that was deleted, so someone else could claim it",
    "Shadow IT": "Seen from the internet but in no internal source: no inventory record and no cloud resource",
    "Ownership gap": "A running cloud resource with no inventory record, so no accountable owner",
    "Unprotected": "Owned and serving web traffic, but not behind the WAF",
    "Managed": "In the inventory with an owner, and behind the WAF if it serves web traffic",
}


def norm(h) -> str:
    """Lower-case, trim, drop a trailing dot and a leading 'www.' (same as NORM_HOST in SQL)."""
    if h is None or (isinstance(h, float) and pd.isna(h)) or h == "":
        return ""
    h = str(h).strip().lower().rstrip(".")
    return h[4:] if h.startswith("www.") else h


def ports(s) -> set:
    return {int(p) for p in str(s or "").split(",") if p.strip()}


def inventory(f: dict) -> pd.DataFrame:
    """One row per internet-facing asset with its matches, status and severity."""
    scan = f["external_scan"].assign(host=lambda d: d["hostname"].map(norm))
    dns = f["dns_records"].assign(host=lambda d: d["name"].map(norm),
                                  tgt=lambda d: d.apply(lambda r: norm(r["target"]) if r["record_type"] == "CNAME"
                                                        else str(r["target"]), axis=1))
    cmdb = f["cmdb_assets"].assign(host=lambda d: d["hostname"].map(norm))
    cloud = f["cloud_resources"].assign(pdns=lambda d: d["public_dns"].map(norm))
    waf = set(f["waf_sites"]["hostname"].map(norm))
    apps = f["app_inventory"]
    team_bu = apps.drop_duplicates("owner_team").set_index("owner_team")["business_unit"].to_dict()

    s_by = scan.set_index("host")
    d_by = dns.set_index("host")
    c_host = cmdb.set_index("host")
    c_ip = cmdb.set_index("ip")
    rows = []
    for host in sorted(set(scan["host"]) | set(dns["host"])):
        s = s_by.loc[host] if host in s_by.index else None
        d = d_by.loc[host] if host in d_by.index else None
        dns_ip = d["tgt"] if d is not None and d["record_type"] == "A" else ""
        cname = d["tgt"] if d is not None and d["record_type"] == "CNAME" else ""
        ip = s["ip"] if s is not None else dns_ip
        if host in c_host.index:
            c, matched_by = c_host.loc[host], "hostname"
        elif ip and ip in c_ip.index:
            c, matched_by = c_ip.loc[ip], "IP address"
        else:
            c, matched_by = None, ""

        def hit(state):
            m = cloud[(cloud["state"] == state) & (((cloud["public_ip"] == ip) & (ip != "")) |
                                                   ((cloud["pdns"] == cname) & (cname != "")))]
            return m.iloc[0] if len(m) else None

        live, dead = hit("running"), hit("deleted")
        p = ports(s["open_ports"]) if s is not None else set()
        web = bool(p & WEB_PORTS)
        on_waf = host in waf
        if dead is not None and live is None:
            status = "Dangling DNS"
        elif c is None and live is None:
            status = "Shadow IT"
        elif c is None:
            status = "Ownership gap"
        elif web and not on_waf:
            status = "Unprotected"
        else:
            status = "Managed"
        title = str(s["http_title"]) if s is not None else ""
        tech = str(s["technology"]) if s is not None else ""
        risky = sorted(p & RISKY_PORTS)
        sev = 0 if status == "Managed" else (STATUS_POINTS[status] + (20 if risky else 0)
                                             + (10 if re.search("login|admin", title, re.I) else 0)
                                             + (10 if "end of life" in tech.lower() else 0))
        cl = live if live is not None else dead
        owner = c["owner_team"] if c is not None else ""
        rows.append({
            "host": host, "status": status, "severity": sev,
            "domain": ".".join(host.split(".")[-2:]),
            "in_scan": s is not None, "in_dns": d is not None, "in_cmdb": c is not None,
            "in_cloud": live is not None, "on_waf": on_waf, "web": web,
            "ip": ip, "dns_type": d["record_type"] if d is not None else "", "dns_target": d["target"] if d is not None else "",
            "open_ports": ",".join(str(x) for x in sorted(p)), "risky_ports": ",".join(str(x) for x in risky),
            "http_title": title, "technology": tech,
            "cert_org": str(s["cert_org"]) if s is not None else "", "last_seen": str(s["last_seen"]) if s is not None else "",
            "ci_id": c["ci_id"] if c is not None else "", "cmdb_matched_by": matched_by,
            "owner_team": owner, "business_service": c["business_service"] if c is not None else "",
            "business_unit": team_bu.get(owner, "Unattributed"),
            "resource_id": cl["resource_id"] if cl is not None else "", "cloud": cl["cloud"] if cl is not None else "",
            "cloud_account": cl["account"] if cl is not None else "", "cloud_state": cl["state"] if cl is not None else "",
            "tag_app": cl["tag_app"] if cl is not None else "", "tag_owner": cl["tag_owner"] if cl is not None else "",
            "hosting": (cl["cloud"] if live is not None else "Data center" if c is not None else
                        f"{dead['cloud']} (deleted)" if dead is not None else "Unknown"),
        })
    inv = pd.DataFrame(rows)
    inv["status_rank"] = inv["status"].map(STATUSES.index)
    return inv.sort_values(["severity", "host"], ascending=[False, True]).reset_index(drop=True)


def evidence_text(r) -> str:
    """The evidence for one asset as plain text: the input for owner matching (same as EVIDENCE in SQL)."""
    parts = [f"Hostname {r['host']}"]
    for label, key in (("Page title", "http_title"), ("Technology", "technology"), ("Certificate organization", "cert_org"),
                       ("Cloud account", "cloud_account"), ("Cloud app tag", "tag_app"), ("Cloud owner tag", "tag_owner"),
                       ("DNS", "dns_target")):
        if r[key]:
            parts.append(f"{label} {r[key]}")
    return ". ".join(parts)


# Words every record shares (bank name, cloud names, generic page words) say nothing about the owner.
STOP = {"example", "the", "and", "for", "www", "meridianbank", "meridianpay", "meridian", "bank", "prod", "aws", "azure",
        "login", "sign", "in", "of", "na", "web", "page", "portal", "hostname", "dns", "cloud", "account", "app", "tag",
        "owner", "technology", "title", "certificate", "organization", "nginx", "iis", "load", "balancer", "platform"}


def _tokens(s: str) -> set:
    return {t for t in re.split(r"[^a-z0-9]+", s.lower()) if len(t) >= 2 and not t.isdigit() and t not in STOP}


def candidates(r, apps: pd.DataFrame, k: int = 3) -> pd.DataFrame:
    """Sample mode's owner candidates: token overlap between the evidence and each application record.
    Live mode ranks the same records by AI_EMBED cosine similarity instead (see sql/setup.sql)."""
    ev = _tokens(evidence_text(r))
    a = apps.copy()
    a["score"] = a.apply(lambda x: len(ev & _tokens(" ".join([x["app_name"], x["description"], x["domains"],
                                                              x["owner_team"]]))), axis=1)
    return a.sort_values(["score", "app_id"], ascending=[False, True]).head(k).reset_index(drop=True)


def sample_suggestion(r, apps: pd.DataFrame) -> dict:
    """Templated owner suggestion for Sample mode, built from the evidence and the top candidate."""
    c = candidates(r, apps)
    top = c.iloc[0]
    shared = sorted(_tokens(evidence_text(r)) & _tokens(" ".join([top["app_name"], top["description"], top["domains"]])))
    conf = "High" if top["score"] >= 3 else "Medium" if top["score"] == 2 else "Low"
    why = {"Dangling DNS": "Ask them to delete or repoint the record before someone else claims the cloud name.",
           "Shadow IT": "Ask them to confirm the asset and add it to the inventory, or take it down.",
           "Ownership gap": "Ask them to add the resource to the inventory under their service."}[r["status"]]
    return {"owner_team": top["owner_team"], "app_name": top["app_name"], "confidence": conf,
            "reason": (f"The evidence shares {', '.join(shared[:4]) or 'little'} with {top['app_name']}, which "
                       f"{top['owner_team']} owns. {why}"),
            "candidates": c[["app_name", "owner_team"]].to_dict("records")}


def severity_parts(r) -> list:
    """(reason, points) behind one asset's severity, matching the formula in inventory()."""
    if r["status"] == "Managed":
        return []
    out = [(f"Status: {r['status']}", STATUS_POINTS[r["status"]])]
    if r["risky_ports"]:
        out.append((f"Risky open port {r['risky_ports']}", 20))
    if re.search("login|admin", r["http_title"] or "", re.I):
        out.append((f"Login or admin page ({r['http_title']})", 10))
    if "end of life" in (r["technology"] or "").lower():
        out.append((f"End-of-life technology ({r['technology']})", 10))
    return out
