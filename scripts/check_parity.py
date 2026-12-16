"""Check that the SQL matching (EXPOSURE_INVENTORY in sql/setup.sql) and the Python matching (app/exposure.py)
give identical rows.

    SNOWFLAKE_CONNECTION_NAME=<connection> python3 scripts/check_parity.py --live
Run sql/setup.sql first. Without --live it only prints the Python summary.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "app"))
import data_sources as ds  # noqa: E402

COLS = ["status", "severity", "domain", "in_scan", "in_dns", "in_cmdb", "in_cloud", "on_waf", "web", "ip", "dns_type",
        "dns_target", "open_ports", "risky_ports", "http_title", "technology", "cert_org", "ci_id", "cmdb_matched_by",
        "owner_team", "business_service", "business_unit", "resource_id", "cloud", "cloud_account", "cloud_state", "tag_app",
        "tag_owner", "hosting"]


def compare(py, sql) -> list:
    py, sql = py.set_index("host"), sql.set_index("host")
    out = []
    if set(py.index) != set(sql.index):
        out.append(f"hosts differ: only Python {sorted(set(py.index) - set(sql.index))[:5]}, "
                   f"only SQL {sorted(set(sql.index) - set(py.index))[:5]}")
    for h in sorted(set(py.index) & set(sql.index)):
        for c in COLS:
            a, b = py.at[h, c], sql.at[h, c]
            if str(a) != str(b):
                out.append(f"{h}.{c}: Python {a!r} vs SQL {b!r}")
    return out


def main():
    py = ds.sample_frames()["inv"]
    print("Python:", len(py), py["status"].value_counts().to_dict())
    if "--live" in sys.argv:
        sql = ds.live_frames()["inv"]
        print("SQL:   ", len(sql), sql["status"].value_counts().to_dict())
        diff = compare(py, sql)
        print("PARITY", "OK: identical rows" if not diff else f"FAILED ({len(diff)} differences)")
        for d in diff[:30]:
            print("  ", d)
        sys.exit(1 if diff else 0)


if __name__ == "__main__":
    main()
