import altair as alt
import pandas as pd
import streamlit as st

import common
import exposure as X

ctx = common.header("Exposure overview", "Every internet-facing name, matched across scan, DNS, WAF, cloud and inventory records")
inv = ctx["inv"]
gaps = inv[inv["status"] != "Managed"]
need = inv[inv["status"].isin(X.NEEDS_OWNER)]

with st.container(horizontal=True):
    st.metric("Internet-facing assets", len(inv), border=True,
              help="Distinct hostnames seen by the external scan or in public DNS, after normalizing names")
    st.metric("Fully managed", f"{(inv['status'] == 'Managed').mean():.0%}", border=True,
              help="Owned in the inventory, and behind the WAF if it serves web traffic")
    st.metric("Need an owner", len(need), border=True, help="Dangling DNS, shadow IT and ownership gaps")
    st.metric("Dangling DNS", common.gap_count(inv, "Dangling DNS"), border=True,
              help="Records pointing at deleted cloud resources: someone else could claim them")
    st.metric("Owned but unprotected", common.gap_count(inv, "Unprotected"), border=True)

common.mode_badge(ctx["live"], "From the EXPOSURE_INVENTORY dynamic table")
colors = alt.Scale(domain=X.STATUSES[:-1], range=[common.STATUS_COLOR[s] for s in X.STATUSES[:-1]])

left, right = st.columns([3, 2])
with left:
    with st.container(border=True):
        st.subheader("Gaps by business unit")
        st.caption("Unattributed means no inventory record names an owner, so the gap belongs to nobody yet.")
        by = gaps.groupby(["business_unit", "status"]).size().reset_index(name="assets")
        order = by.groupby("business_unit")["assets"].sum().sort_values(ascending=False).index.tolist()
        st.altair_chart(
            alt.Chart(by).mark_bar().encode(
                x=alt.X("assets:Q", title="Assets with a gap"), y=alt.Y("business_unit:N", sort=order, title=None, axis=alt.Axis(labelOverlap=False, labelLimit=200)),
                color=alt.Color("status:N", scale=colors, title="Status", legend=alt.Legend(orient="bottom")),
                order=alt.Order("status_rank:Q"), tooltip=["business_unit", "status", "assets"])
            .transform_calculate(status_rank=f"indexof({X.STATUSES}, datum.status)").properties(height=34 * len(order) + 40))
with right:
    with st.container(border=True):
        st.subheader("Coverage status")
        st.caption("Most urgent first. Each asset has exactly one status.")
        for s in X.STATUSES:
            n = common.gap_count(inv, s)
            with st.container(horizontal=True, vertical_alignment="center"):
                common.status_badge(s)
                st.markdown(f"**{n}**")
            st.caption(X.STATUS_HELP[s])

with st.container(border=True):
    st.subheader("Which sources see each gap")
    st.caption("Share of assets in each status that each source knows about. Gaps hide where sources don't overlap.")
    srcs = {"in_scan": "External scan", "in_dns": "Public DNS", "in_cmdb": "Inventory (CMDB)", "in_cloud": "Running cloud resource",
            "on_waf": "WAF"}
    m = inv.groupby("status")[list(srcs)].mean().reindex(X.STATUSES).rename(columns=srcs)
    m.insert(0, "Assets", inv["status"].value_counts().reindex(X.STATUSES).fillna(0).astype(int))
    st.dataframe(m, alt="Share of assets in each status known to each source",
                 column_config={c: st.column_config.ProgressColumn(c, format="percent", min_value=0, max_value=1)
                                for c in srcs.values()})

with st.container(border=True):
    st.subheader("Most urgent gaps")
    top = gaps.head(6)
    for _, r in top.iterrows():
        with st.container(horizontal=True, vertical_alignment="center"):
            common.status_badge(r["status"])
            st.markdown(f"`{r['host']}` · severity **{r['severity']}** · {r['hosting']}")
            st.space("stretch")
            if st.button("Open", key=f"open_{r['host']}", icon=":material/arrow_forward:", type="tertiary"):
                common.open_asset(r["host"])
