import streamlit as st

import common
import exposure as X

ctx = common.header("Gap queue", "Every asset that needs action, most severe first. Select a row to investigate it.")
inv = ctx["inv"]
gaps = inv[inv["status"] != "Managed"]

with st.container(horizontal=True, vertical_alignment="bottom"):
    status = st.multiselect("Status", X.STATUSES[:-1], key="q_status", placeholder="All gaps")
    hosting = st.multiselect("Hosting", sorted(gaps["hosting"].unique()), key="q_hosting", placeholder="All")
    domain = st.multiselect("Domain", sorted(gaps["domain"].unique()), key="q_domain", placeholder="All")
    search = st.text_input("Search hostnames", key="q_search", placeholder="e.g. promo")

q = gaps[gaps["status"].isin(status or X.STATUSES[:-1])]
if hosting:
    q = q[q["hosting"].isin(hosting)]
if domain:
    q = q[q["domain"].isin(domain)]
if search:
    q = q[q["host"].str.contains(search.strip().lower(), regex=False)]
q = q.reset_index(drop=True)

with st.container(horizontal=True):
    st.metric("In view", len(q), border=True)
    st.metric("Need an owner", int(q["status"].isin(X.NEEDS_OWNER).sum()), border=True)
    st.metric("Risky open ports", int((q["risky_ports"] != "").sum()), border=True)
    st.metric("End-of-life technology", int(q["technology"].str.contains("end of life", case=False).sum()), border=True)

common.mode_badge(ctx["live"], "From the EXPOSURE_INVENTORY dynamic table")
if not len(q):
    st.info("No gaps match these filters.", icon=":material/filter_alt_off:")
    st.stop()
view = q.assign(
    sources=q.apply(lambda r: " · ".join(n for k, n in (("in_scan", "Scan"), ("in_dns", "DNS"), ("in_cmdb", "CMDB"),
                                                         ("in_cloud", "Cloud"), ("on_waf", "WAF")) if r[k]), axis=1),
    owner=q["owner_team"].replace("", "Unknown"))
sel = st.dataframe(
    view[["severity", "status", "host", "sources", "hosting", "owner", "risky_ports", "technology"]],
    hide_index=True, on_select="rerun", selection_mode="single-row", key="queue_table",
    alt="Gaps sorted by severity with status, hostname, the sources that see each one, hosting, owner, risky ports and technology",
    column_config={"severity": st.column_config.ProgressColumn("Severity", format="%d", min_value=0, max_value=100, width="small"),
                   "status": "Status", "host": st.column_config.TextColumn("Hostname", width=275),
                   "hosting": "Hosting", "owner": "Owner (inventory)", "risky_ports": st.column_config.TextColumn("Risky ports", width="small"),
                   "technology": "Technology", "sources": "Seen by"})
rows = sel.selection.rows
if rows:
    r = q.iloc[rows[0]]
    with st.container(horizontal=True, vertical_alignment="center"):
        common.status_badge(r["status"])
        st.markdown(f"`{r['host']}` · {X.STATUS_HELP[r['status']]}")
        st.space("stretch")
        if st.button("Investigate", type="primary", icon=":material/travel_explore:"):
            common.open_asset(r["host"])
else:
    st.caption("Select a row to open its evidence trail and owner suggestion.")
