import pandas as pd
import streamlit as st

import common
import data_sources as ds
import exposure as X

ctx = common.header("Asset detail", "The evidence trail across six sources, and who should own the fix")
inv = ctx["inv"]
hosts = inv["host"].tolist()  # most severe first
default = st.session_state.get("host", hosts[0])
host = st.selectbox("Asset", hosts, index=hosts.index(default) if default in hosts else 0, key="detail_host",
                    format_func=lambda h: f"{h}  ·  {inv.loc[inv['host'] == h, 'status'].iloc[0]}")
st.session_state.host = host
r = inv[inv["host"] == host].iloc[0]

with st.container(horizontal=True):
    st.metric("Status", r["status"], border=True)
    st.metric("Severity", int(r["severity"]), border=True)
    st.metric("Hosting", r["hosting"], border=True)
    st.metric("Owner in inventory", r["owner_team"] or "None", border=True)
with st.container(horizontal=True, vertical_alignment="center"):
    common.status_badge(r["status"])
    st.caption(X.STATUS_HELP[r["status"]])


def yes(v):
    return "Yes" if v else "No"


left, right = st.columns([3, 2])
with left:
    with st.container(border=True):
        st.subheader("Evidence trail")
        common.mode_badge(ctx["live"], "Matched in the EXPOSURE_INVENTORY dynamic table")
        trail = pd.DataFrame([
            {"Source": "External scan", "Sees it": yes(r["in_scan"]),
             "Record": (f"{r['ip']} · ports {r['open_ports']} · “{r['http_title']}” · {r['technology']}"
                        + (f" · certificate: {r['cert_org']}" if r["cert_org"] else "")) if r["in_scan"] else "Not seen"},
            {"Source": "Public DNS", "Sees it": yes(r["in_dns"]),
             "Record": f"{r['dns_type']} → {r['dns_target']}" if r["in_dns"] else "No record"},
            {"Source": "Inventory (CMDB)", "Sees it": yes(r["in_cmdb"]),
             "Record": (f"{r['ci_id']} · {r['business_service']} · {r['owner_team']} (matched by {r['cmdb_matched_by']})"
                        if r["in_cmdb"] else "No record by hostname or IP")},
            {"Source": "Cloud", "Sees it": yes(r["in_cloud"]),
             "Record": (f"{r['resource_id']} · {r['cloud']} {r['cloud_account']} · {r['cloud_state']}"
                        + (f" · tags app={r['tag_app'] or '–'}, owner={r['tag_owner'] or '–'}")) if r["resource_id"]
             else "No matching resource"},
            {"Source": "WAF", "Sees it": yes(r["on_waf"]),
             "Record": "Protected" if r["on_waf"] else ("Serves web traffic without the WAF" if r["web"] else "Not listed")},
        ])
        st.dataframe(trail, hide_index=True, alt=f"What each source records about {host}",
                     column_config={"Record": st.column_config.TextColumn(width="large")})
    with st.container(border=True):
        st.subheader("Why this severity")
        parts = X.severity_parts(r)
        if parts:
            st.dataframe(pd.DataFrame(parts, columns=["Reason", "Points"]), hide_index=True,
                         alt="The points behind this asset's severity")
        else:
            st.caption("Managed assets carry no severity.")

with right:
    with st.container(border=True):
        if r["status"] in X.NEEDS_OWNER:
            st.subheader("Suggested owner")
            key = f"sugg_{host}_{ctx['live']}"
            labels = ["Reading the evidence from EXPOSURE_INVENTORY",
                      "Ranking applications by AI_EMBED similarity to the evidence",
                      "Choosing an owner with Cortex AI_COMPLETE"]
            ask = st.button("Suggest an owner", icon=":material/person_search:", type="primary", key=f"ask_{host}")
            fresh = st.session_state.pop(f"fresh_{host}", False)
            if ask or fresh:
                if ctx["live"]:
                    look = None
                    if ask:
                        # The steps shown match what runs: a stored suggestion is only a table read.
                        look = common.staged(["Looking up the suggestion stored in OWNER_SUGGESTIONS"],
                                             call=lambda: ds.stored_suggestion(host),
                                             done_label=lambda v, s: (f"Stored suggestion found in {s:.1f} s" if v else
                                                                      f"No stored suggestion ({s:.1f} s): asking Cortex"))
                    if look and look["error"]:
                        st.session_state[key] = {"error": look["error"], "seconds": look["seconds"]}
                    elif look and look["value"]:
                        st.session_state[key] = {**look["value"], "stored": True, "mocked": False, "seconds": look["seconds"]}
                    else:
                        run = common.staged(labels, call=lambda: ds.suggest_live(host))
                        st.session_state[key] = ({"error": run["error"], "seconds": run["seconds"]} if run["error"] else
                                                 {**run["value"], "stored": False, "mocked": False, "seconds": run["seconds"]})
                else:
                    run = common.staged(labels)
                    st.session_state[key] = {**ctx["suggestions"][host], "mocked": True, "seconds": run["seconds"]}
            out = st.session_state.get(key)
            if out and out.get("error"):
                st.error(out["error"], icon=":material/error:", title=f"The suggestion failed after {out['seconds']:.1f} s")
            elif out:
                if out["mocked"]:
                    st.badge("Sample AI response", icon=":material/info:", color="orange")
                elif out["stored"]:
                    st.badge(f"Written by Cortex AI_COMPLETE at setup · read from OWNER_SUGGESTIONS in {out['seconds']:.1f} s",
                             icon=":material/bolt:", color="violet")
                else:
                    st.badge(f"Generated by Cortex AI_EMBED + AI_COMPLETE in {out['seconds']:.1f} s",
                             icon=":material/bolt:", color="violet")
                st.markdown(f"### {out['owner_team']}")
                st.caption(f"Application: {out['app_name']} · confidence: {out['confidence']}")
                st.markdown(out["reason"])
                st.caption("Candidates considered, most similar first: " + "; ".join(
                    f"{c['app_name']} ({c['owner_team']})" for c in out["candidates"]))
                if out.get("stored"):
                    st.button("Ask Cortex again", icon=":material/refresh:", key=f"again_{host}",
                              on_click=lambda: st.session_state.update({f"fresh_{host}": True}),
                              help="Skip the suggestion stored at setup and run AI_EMBED and AI_COMPLETE now")
            else:
                st.caption("Ranks the application inventory against this asset's evidence, then picks the most likely "
                           "owning team and says what they should do next.")
            suggested = (out or {}).get("owner_team", "")
        else:
            st.subheader("Recommended action")
            suggested = r["owner_team"]
            if r["status"] == "Unprotected":
                st.markdown(f"Ask **{r['owner_team']}** to put `{host}` behind the WAF, or confirm why it can't be.")
            else:
                st.markdown(f"Managed by **{r['owner_team'] or 'its inventory owner'}**. No action needed.")

    with st.container(border=True):
        st.subheader("Record a decision")
        teams = sorted(ctx["apps"]["owner_team"].unique())
        with st.form(f"decide_{host}", border=False):
            choice = st.radio("Decision", ["Accept", "Reassign", "Dismiss"], horizontal=True,
                              captions=["Route to the suggested owner", "Route to another team", "Not ours, or a false match"])
            team = st.selectbox("Owner team", teams, index=teams.index(suggested) if suggested in teams else 0)
            note = st.text_area("Analyst note", placeholder="e.g. Confirmed with the team lead; ticket raised to add it to the inventory")
            if st.form_submit_button("Record decision", icon=":material/task_alt:", type="primary"):
                owner = "" if choice == "Dismiss" else team
                if ctx["live"]:
                    try:
                        ds.save_decision(host, r["status"], choice, owner, note)
                        st.success(f"Recorded {choice} for {host} in OWNERSHIP_DECISIONS.", icon=":material/check:")
                    except Exception as exc:
                        st.error(f"Could not record the decision: {exc}", icon=":material/error:")
                else:
                    st.session_state.setdefault("decisions", []).insert(
                        0, {"host": host, "decision": choice, "owner_team": owner, "note": note})
                    st.success(f"Recorded {choice} for {host} in this session (Sample mode).", icon=":material/check:")
        if ctx["live"]:
            try:
                past = ds.decisions(host)
            except Exception as exc:
                past = None
                st.error(f"Could not read past decisions: {exc}", icon=":material/error:")
        else:
            past = pd.DataFrame([d for d in st.session_state.get("decisions", []) if d["host"] == host])
        if past is not None and len(past):
            st.caption("Decisions for this asset")
            st.dataframe(past.drop(columns=["host"], errors="ignore"), hide_index=True, alt="Past decisions for this asset")
