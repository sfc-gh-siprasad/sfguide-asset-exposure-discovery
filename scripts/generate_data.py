"""Deterministic synthetic data for the Asset Exposure Discovery example.

Run: python3 scripts/generate_data.py
Writes data/*.csv and the data section of sql/setup.sql (between the GENERATED DATA markers).
Everything is invented: Meridian Bank, its teams, applications and hosts. Domains use the reserved .example
top-level domain and IPs use documentation ranges, so nothing resolves to a real system.
The same seed always yields the same data. See data/README.md for the planted stories.
"""

import csv
import random
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA, SETUP = ROOT / "data", ROOT / "sql" / "setup.sql"
rng = random.Random(20261216)
BANK, PAY, ATLAS = "meridianbank.example", "meridianpay.example", "atlastrust.example"

# app_id, name, description, owner team, business unit, domains, host prefixes, hosting
APPS = [
    ("APP01", "Online Banking", "Retail customer web banking: accounts, transfers, statements and secure login.",
     "Digital Banking Platform", "Retail Banking", f"online.{BANK} secure.{BANK}", ["online", "secure", "static", "login"], "AWS"),
    ("APP02", "Mobile Banking API", "Backend API for the iOS and Android mobile banking apps, including beta and canary API releases.",
     "Digital Banking Platform", "Retail Banking", f"api.{BANK} m.{BANK}", ["api", "m", "push", "api-gw"], "AWS"),
    ("APP03", "Card Rewards", "Credit card rewards catalog, points balance and redemption portal.",
     "Card Services Technology", "Cards", f"rewards.{BANK}", ["rewards", "rewards-api", "redeem"], "Azure"),
    ("APP04", "Card Authorization Gateway", "Real-time card authorization and 3-D Secure challenge pages.",
     "Card Services Technology", "Cards", f"3ds.{PAY} auth.{PAY}", ["3ds", "auth", "acs"], "Data center"),
    ("APP05", "Merchant Payments Portal", "Merchant onboarding, settlement reports and payment links for business clients.",
     "Payments Engineering", "Payments", f"merchants.{PAY} pay.{PAY}", ["merchants", "pay", "checkout", "links"], "AWS"),
    ("APP06", "Real-Time Payments Hub", "Instant payments gateway and partner callback endpoints.",
     "Payments Engineering", "Payments", f"rtp.{PAY}", ["rtp", "rtp-callback", "partners"], "Data center"),
    ("APP07", "Wealth Client Portal", "Wealth management client portal: portfolios, documents and advisor messages.",
     "Wealth Technology", "Wealth Management", f"wealth.{BANK}", ["wealth", "advisor", "docs-wealth"], "Azure"),
    ("APP08", "Atlas Trust Online", "Trust and estate client portal of Atlas Trust, acquired in 2025; migration to Meridian platforms in progress.",
     "Wealth Technology", "Wealth Management", f"{ATLAS} portal.{ATLAS} clients.{ATLAS}", ["portal"], "Azure"),
    ("APP09", "Mortgage Origination", "Mortgage applications, document upload and broker portal.",
     "Lending Technology", "Lending", f"mortgage.{BANK} brokers.{BANK}", ["mortgage", "brokers", "upload"], "AWS"),
    ("APP10", "Small Business Lending", "Small business loan applications, UAT and decisioning for business lending.",
     "Lending Technology", "Lending", f"sbl.{BANK}", ["sbl", "sbl-api"], "AWS"),
    ("APP11", "Campaign Microsites", "Marketing campaign landing pages, promotions and seasonal offer sites.",
     "Marketing Technology", "Marketing", f"offers.{BANK} promo.{BANK}", ["offers", "promo"], "AWS"),
    ("APP12", "Corporate Website", "Public website: products, branch locator, careers and investor relations.",
     "Marketing Technology", "Marketing", f"{BANK} careers.{BANK} investors.{BANK}", ["careers", "investors", "branches"], "Data center"),
    ("APP13", "Treasury Management", "Corporate treasury: cash positioning, wires, FX rates feeds and FX trading for commercial clients.",
     "Treasury Systems", "Commercial Banking", f"treasury.{BANK}", ["treasury", "wires", "fx"], "Data center"),
    ("APP14", "Customer Identity", "Single sign-on, multi-factor authentication and customer identity service.",
     "Enterprise Identity", "Technology", f"id.{BANK} sso.{BANK}", ["id", "sso", "mfa"], "AWS"),
    ("APP15", "Workforce Remote Access", "Employee VPN and remote desktop gateway.",
     "Corporate IT", "Technology", f"vpn.{BANK} remote.{BANK}", ["vpn", "remote", "citrix"], "Data center"),
    ("APP16", "Corporate Email", "Employee email, calendar and webmail.",
     "Corporate IT", "Technology", f"mail.{BANK}", ["mail", "autodiscover"], "Data center"),
    ("APP17", "Build and Release Pipeline", "CI/CD build servers (Jenkins), artifact repository and Git code review for engineering teams.",
     "Developer Platform", "Technology", f"build.{BANK} artifacts.{BANK}", ["build", "artifacts", "git"], "AWS"),
    ("APP18", "Data Science Workbench", "Notebooks, model-serving endpoints and PostgreSQL analytics databases (pgAdmin) for data science teams.",
     "Data Platform", "Technology", f"notebooks.{BANK}", ["notebooks", "models"], "Azure"),
    ("APP19", "Customer Support Chat", "Customer chat, co-browse and support knowledge base.",
     "Customer Support Technology", "Retail Banking", f"help.{BANK} chat.{BANK}", ["help", "chat"], "Azure"),
    ("APP20", "Status Page", "Public service status, internal status dashboards, Grafana monitoring and Kibana / Elasticsearch logs.",
     "Site Reliability", "Technology", f"status.{BANK}", ["status"], "AWS"),
]
CMDB_SERVICE = {a[0]: a[1] for a in APPS}
TITLES = {"login": "Sign in", "secure": "Secure sign in", "sso": "Sign in", "id": "Sign in", "vpn": "VPN login",
          "remote": "Remote access login", "citrix": "Gateway login", "mail": "Webmail login"}
ip_pools = {"Data center": iter(f"198.51.100.{i}" for i in range(10, 250)),
            "AWS": iter(f"203.0.113.{i}" for i in range(10, 250)),
            "Azure": iter(f"192.0.2.{i}" for i in range(10, 230))}
# Third-party hosting outside Meridian's ranges (acquired company, marketing microsites, test servers).
third_party = iter(f"192.0.2.{i}" for i in range(230, 255))
scan, dns, waf, cloud, cmdb = [], [], [], [], []
_n = {"S": 0, "D": 0, "W": 0, "R": 0, "C": 0}
AS_OF = "2026-12-01"


def nid(p):
    _n[p] += 1
    return f"{p}{_n[p]:04d}"


def messy(host):
    """Sources disagree on formatting: some write upper case, a trailing dot or a www. prefix."""
    x = rng.random()
    return host.upper() if x < 0.06 else host + "." if x < 0.12 else "www." + host if x < 0.16 else host


def seen(days_ago_max=6):
    return f"2026-11-{30 - rng.randint(0, days_ago_max):02d}"


def add_scan(host, ip, open_ports, title, tech, cert_org="Meridian Bank N.A."):
    scan.append({"obs_id": nid("S"), "hostname": messy(host), "ip": ip, "open_ports": ",".join(map(str, open_ports)),
                 "http_title": title, "technology": tech, "cert_org": cert_org, "last_seen": seen()})


def add_dns(host, rtype, target):
    dns.append({"record_id": nid("D"), "zone": ".".join(host.split(".")[-2:]), "name": messy(host),
                "record_type": rtype, "target": target})


def add_cloud(cl, ip, rtype, account, tag_app, tag_owner, state="running", public_dns=""):
    r = {"resource_id": nid("R"), "cloud": cl, "account": account, "resource_type": rtype, "public_ip": ip,
         "public_dns": public_dns, "state": state, "tag_app": tag_app, "tag_owner": tag_owner,
         "created": f"2025-{rng.randint(1, 12):02d}-{rng.randint(1, 28):02d}",
         "deleted": f"2026-{rng.randint(5, 10):02d}-{rng.randint(1, 28):02d}" if state == "deleted" else ""}
    cloud.append(r)
    return r


TECH = {"Data center": ["nginx 1.24", "Apache httpd 2.4", "IIS 10.0", "F5 BIG-IP"],
        "AWS": ["nginx 1.25", "Amazon load balancer", "Node.js Express", "Envoy proxy"],
        "Azure": ["IIS 10.0", "Azure App Service", "Kestrel", "nginx 1.25"]}
ACCOUNT = {"Retail Banking": "retail-prod", "Cards": "cards-prod", "Payments": "payments-prod",
           "Wealth Management": "wealth-prod", "Lending": "lending-prod", "Marketing": "marketing-prod",
           "Commercial Banking": "commercial-prod", "Technology": "platform-prod"}


def managed():
    """The well-run estate: every host is scanned, in DNS, in the CMDB with an owner, and web hosts sit behind the WAF."""
    unprotected = 0
    for app_id, name, desc, team, bu, domains, prefixes, hosting in APPS:
        base = ATLAS if app_id == "APP08" else PAY if PAY in domains else BANK
        hosts = [f"{p}.{base}" for p in prefixes]
        hosts += [f"{rng.choice(prefixes)}-{i:02d}.{base}" for i in range(1, rng.randint(4, 9))]
        if app_id == "APP12":
            hosts.append(BANK)
        if app_id == "APP08":
            continue  # Atlas Trust hosts are planted below (story 1)
        for h in hosts:
            ip = next(ip_pools[hosting])
            p = [443] if rng.random() < 0.85 else [80, 443]
            title = TITLES.get(h.split(".")[0].split("-")[0], name)
            add_scan(h, ip, p, title, rng.choice(TECH[hosting]))
            add_dns(h, "A", ip)
            ci_host = h if rng.random() > 0.08 else h.split(".")[0] + "-prod.corp.internal"  # matched by IP instead
            cmdb.append({"ci_id": nid("C"), "hostname": ci_host, "ip": ip, "business_service": name,
                         "owner_team": team, "environment": "Production", "status": "Operational"})
            if hosting != "Data center":
                add_cloud(hosting, ip, "Load balancer" if hosting == "AWS" else "App Service", f"{hosting.lower()}-{ACCOUNT[bu]}",
                          name.lower().replace(" ", "-"), team.lower().replace(" ", "-"))
            # Story 3: owned web hosts that never made it behind the WAF.
            if rng.random() < 0.09 or (app_id in ("APP09", "APP13") and h.split(".")[0] in ("upload", "wires")):
                unprotected += 1
            else:
                waf.append({"site_id": nid("W"), "hostname": messy(h), "policy_mode": rng.choice(["Block", "Block", "Monitor"])})


def planted():
    # Story 1: Atlas Trust, acquired in 2025. Its hosts are on the internet and in the app inventory,
    # but were never added to the CMDB or a Meridian cloud account.
    for p, ports, title, tech in [("portal", [443], "Atlas Trust client login", "IIS 8.5 (end of life)"),
                                  ("clients", [443], "Client documents", "IIS 8.5 (end of life)"),
                                  ("ftp", [21, 443], "File transfer", "FileZilla Server 0.9 (end of life)"),
                                  ("vpn", [443], "SSL VPN login", "Legacy SSL VPN"),
                                  ("mail", [25, 443], "Outlook Web App", "Exchange 2013 (end of life)"),
                                  ("www", [80, 443], "Atlas Trust", "WordPress 5.2")]:
        h = ATLAS if p == "www" else f"{p}.{ATLAS}"
        ip = next(third_party)
        add_scan(h, ip, ports, title, tech, cert_org="Atlas Trust Company")
        add_dns(h, "A", ip)
    # Story 2: marketing microsites on a third-party host, and forgotten engineering test servers.
    for h, ports, title, tech, org in [(f"holiday-offers.{BANK}", [80, 443], "Holiday savings offer", "WordPress 6.1", "Meridian Bank N.A."),
                                       (f"spring-promo.{BANK}", [80, 443], "Spring savings promotion", "WordPress 5.8", "Meridian Bank N.A."),
                                       (f"student-offers.{BANK}", [443], "Student account offer", "Wix site", "Meridian Bank N.A."),
                                       (f"refer-a-friend.{BANK}", [443], "Refer a friend", "HubSpot landing page", "Meridian Bank N.A."),
                                       (f"jenkins-test.{BANK}", [8080, 443], "Jenkins dashboard login", "Jenkins 2.263 (end of life)", ""),
                                       (f"git-old.{BANK}", [22, 443], "GitLab sign in", "GitLab 13.12 (end of life)", ""),
                                       (f"kibana-dev.{BANK}", [9200, 443], "Kibana", "Elasticsearch 6.8 (end of life)", "")]:
        ip = next(third_party)
        add_scan(h, ip, ports, title, tech, cert_org=org)
        if "promo" in h or "offers" in h or "refer" in h:
            add_dns(h, "A", ip)
    # Story 4: running cloud resources with no CMDB record. Some still carry useful tags.
    tagged = [("AWS", "aws-lending-prod", "mortgage-rate-calculator", "lending-technology", "rates.", [443], "Mortgage rate calculator"),
              ("AWS", "aws-payments-prod", "merchant-payments-portal", "", "merchant-sandbox.", [443], "Merchant sandbox"),
              ("Azure", "azure-cards-prod", "card-rewards", "card-services-technology", "rewards-beta.", [443], "Rewards beta"),
              ("AWS", "aws-platform-prod", "build-and-release", "developer-platform", "artifacts-mirror.", [443, 22], "Artifact mirror"),
              ("Azure", "azure-wealth-prod", "", "wealth-technology", "advisor-preview.", [443], "Advisor preview"),
              ("AWS", "aws-marketing-prod", "campaign-microsites", "", "promo-api.", [443], "Promotions API"),
              ("Azure", "azure-platform-prod", "data-science-workbench", "", "models-staging.", [443, 8080], "Model serving"),
              ("AWS", "aws-retail-prod", "", "", "api-canary.", [443], "API canary"),
              ("AWS", "aws-platform-prod", "", "", "grafana.", [443, 3000], "Grafana login"),
              ("Azure", "azure-retail-prod", "", "", "chat-test.", [443], "Support chat test"),
              ("AWS", "aws-lending-prod", "", "", "sbl-uat.", [443], "Business loan application UAT"),
              ("AWS", "aws-platform-prod", "", "", "db-admin.", [443, 5432], "pgAdmin login"),
              ("Azure", "azure-commercial-prod", "", "", "fx-rates.", [443], "FX rates feed"),
              ("AWS", "aws-retail-prod", "", "", "status-internal.", [443], "Status dashboard")]
    for cl, acct, tag_app, tag_owner, prefix, ports, title in tagged:
        ip = next(ip_pools[cl])
        h = f"{prefix}{PAY if 'merchant' in prefix else BANK}"
        add_cloud(cl, ip, "Virtual machine" if 22 in ports or 5432 in ports else "Load balancer", acct, tag_app, tag_owner)
        add_scan(h, ip, ports, title, rng.choice(TECH[cl]))
        add_dns(h, "A", ip)
    # Story 5: DNS records that still point at deleted cloud resources (takeover risk).
    for cl, acct, name, kind, tag_app in [("AWS", "aws-marketing-prod", "summer-promo", "CNAME", "campaign-microsites"),
                                          ("AWS", "aws-marketing-prod", "black-friday", "CNAME", "campaign-microsites"),
                                          ("Azure", "azure-cards-prod", "rewards-old", "CNAME", "card-rewards"),
                                          ("Azure", "azure-wealth-prod", "advisor-beta", "CNAME", ""),
                                          ("AWS", "aws-lending-prod", "mortgage-calc-v1", "CNAME", "mortgage-origination"),
                                          ("AWS", "aws-retail-prod", "beta-api", "A", ""),
                                          ("Azure", "azure-platform-prod", "notebooks-old", "A", "data-science-workbench")]:
        ip = next(ip_pools[cl])
        pdns = f"{name}-{rng.randint(1000, 9999)}.{'storage.aws' if cl == 'AWS' else 'web.azure'}.example"
        add_cloud(cl, ip, "Storage website" if kind == "CNAME" else "Virtual machine", acct, tag_app, "", state="deleted",
                  public_dns=pdns if kind == "CNAME" else "")
        add_dns(f"{name}.{BANK}", kind, pdns if kind == "CNAME" else ip)


def build():
    managed()
    planted()
    apps = [{"app_id": a, "app_name": n, "description": d, "owner_team": t, "business_unit": b, "domains": dm}
            for a, n, d, t, b, dm, _, _ in APPS]
    return {"app_inventory": apps, "cmdb_assets": cmdb, "external_scan": scan, "dns_records": dns,
            "waf_sites": waf, "cloud_resources": cloud}


COLS = {
    "app_inventory": [("app_id", "s"), ("app_name", "s"), ("description", "s"), ("owner_team", "s"),
                      ("business_unit", "s"), ("domains", "s")],
    "cmdb_assets": [("ci_id", "s"), ("hostname", "s"), ("ip", "s"), ("business_service", "s"), ("owner_team", "s"),
                    ("environment", "s"), ("status", "s")],
    "external_scan": [("obs_id", "s"), ("hostname", "s"), ("ip", "s"), ("open_ports", "s"), ("http_title", "s"),
                      ("technology", "s"), ("cert_org", "s"), ("last_seen", "d")],
    "dns_records": [("record_id", "s"), ("zone", "s"), ("name", "s"), ("record_type", "s"), ("target", "s")],
    "waf_sites": [("site_id", "s"), ("hostname", "s"), ("policy_mode", "s")],
    "cloud_resources": [("resource_id", "s"), ("cloud", "s"), ("account", "s"), ("resource_type", "s"), ("public_ip", "s"),
                        ("public_dns", "s"), ("state", "s"), ("tag_app", "s"), ("tag_owner", "s"), ("created", "d"),
                        ("deleted", "d")],
}


def sval(v, k):
    if v == "" or v is None:
        return "NULL"
    return "'" + str(v).replace("'", "''") + "'"


def main():
    tables = build()
    out = []
    for name, rows in tables.items():
        cols = [c for c, _ in COLS[name]]
        with open(DATA / f"{name}.csv", "w", newline="") as fh:
            w = csv.DictWriter(fh, fieldnames=cols)
            w.writeheader()
            w.writerows({c: r[c] for c in cols} for r in rows)
        vals = ["(" + ", ".join(sval(r[c], k) for c, k in COLS[name]) + ")" for r in rows]
        out.append(f"INSERT INTO {name.upper()} ({', '.join(cols)}) VALUES\n" + ",\n".join(vals) + ";")
    s = SETUP.read_text()
    a, b = "-- BEGIN GENERATED DATA (scripts/generate_data.py)\n", "-- END GENERATED DATA\n"
    SETUP.write_text(s[:s.index(a) + len(a)] + "\n\n".join(out) + "\n" + s[s.index(b):])
    print({k: len(v) for k, v in tables.items()})


if __name__ == "__main__":
    main()
