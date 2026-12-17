"""Shared state, the Sample / Live switch, status styling, and AI pacing."""

import concurrent.futures
import os
import random
import time

import streamlit as st

import data_sources as ds
import exposure as X

SAMPLE, LIVE = "Sample", "Live"
ASSETS = os.path.join(os.path.dirname(__file__), "assets")
# Sample-mode AI answers wait 4-8 seconds like real calls. Tests and screenshot capture set
# AED_SAMPLE_DELAY=0 to skip the wait; readers never need to.
DELAY = float(os.environ.get("AED_SAMPLE_DELAY", "1"))
# One small shared pool for Live AI calls, instead of a new pool per click.
EXECUTOR = concurrent.futures.ThreadPoolExecutor(max_workers=4, thread_name_prefix="cortex")
# Status colors, most urgent first (same order as exposure.STATUSES). Also in docs/DESIGN.md and docs/try/try.css.
STATUS_COLOR = {"Dangling DNS": "#B42318", "Shadow IT": "#B54708", "Ownership gap": "#6D3FD6", "Unprotected": "#0B6E8A",
                "Managed": "#6B7280"}
STATUS_BADGE = {"Dangling DNS": "red", "Shadow IT": "orange", "Ownership gap": "violet", "Unprotected": "blue",
                "Managed": "gray"}
STATUS_ICON = {"Dangling DNS": ":material/link_off:", "Shadow IT": ":material/visibility_off:",
               "Ownership gap": ":material/person_off:", "Unprotected": ":material/shield:", "Managed": ":material/verified:"}


@st.cache_data(ttl="1h", show_spinner="Matching the six sources")
def _sample():
    return ds.sample_frames()


@st.cache_data(ttl="10m", show_spinner="Reading EXPOSURE_INVENTORY from Snowflake")
def _live():
    return ds.live_frames()


def header(title: str, caption: str = "") -> dict:
    """Wordmark, page title and the Sample / Live switch. Returns the data context."""
    st.logo(os.path.join(ASSETS, "wordmark.svg"), icon_image=os.path.join(ASSETS, "icon.svg"), size="large")
    # Widget state is scoped to a page, so the choice lives in a plain session key.
    if "data_mode" not in st.session_state:
        st.session_state.data_mode = LIVE if ds.live_configured() else SAMPLE
    st.session_state.mode_switch = st.session_state.data_mode

    def _changed():
        st.session_state.data_mode = st.session_state.mode_switch or st.session_state.data_mode

    left, right = st.columns([5, 2], vertical_alignment="bottom")
    with left:
        st.title(title)
        if caption:
            st.caption(caption)
    with right:
        st.segmented_control("Data", [SAMPLE, LIVE], key="mode_switch", on_change=_changed, label_visibility="collapsed",
                             help="Sample runs on bundled synthetic data with no account. Live runs against Snowflake.")
    live = st.session_state.data_mode == LIVE
    if live and not ds.live_configured():
        with st.container(border=True):
            st.markdown("**Live mode needs a Snowflake connection.** Run `sql/setup.sql`, then restart with:")
            st.code("SNOWFLAKE_CONNECTION_NAME=<your_connection> streamlit run app/streamlit_app.py", language="bash")
            st.caption("See the README's Live mode section. Switch to Sample to explore the bundled data.")
        st.stop()
    if live:
        try:
            d = _live()
        except Exception as exc:
            # Don't silently swap in Sample data: say what failed and stop.
            st.error(f"Could not read from Snowflake: {exc}", icon=":material/error:", title="Live mode is unavailable")
            st.caption("Check that sql/setup.sql ran and the connection can use EXPOSURE_ROLE, or switch to Sample.")
            st.stop()
    else:
        d = _sample()
    return {"live": live, **d}


def mode_badge(live: bool, live_text: str):
    if live:
        st.badge(live_text, icon=":material/bolt:", color="violet")
    else:
        st.badge("Sample data", icon=":material/science:", color="gray")


def status_badge(status: str):
    st.badge(status, icon=STATUS_ICON[status], color=STATUS_BADGE[status])


def open_asset(host: str):
    st.session_state.host = host
    st.switch_page("app_pages/detail.py")


def staged(steps: list, call=None, live_label: str = "Suggestion", done_label=None) -> dict:
    """Run an AI step behind the same staged progress in both modes.

    Sample mode (call is None): show the steps over 4-8 seconds with jitter.
    Live mode: run call() in a worker thread, advance the same steps until it returns, then report
    the measured latency. done_label(value, seconds) can name the outcome. Returns {"value", "error", "seconds"}.
    """
    start = time.monotonic()
    future = EXECUTOR.submit(call) if call is not None else None
    per_step = random.uniform(4, 8) * DELAY / len(steps) if call is None else 1.5
    with st.status(":shimmer[Working]", type="compact", expanded=True) as outer:
        for i, step in enumerate(steps):
            last = i == len(steps) - 1
            with st.status(step, type="step") as s:
                if future is None:
                    time.sleep(per_step)
                elif last:
                    while not future.done():
                        time.sleep(0.2)
                else:
                    deadline = time.monotonic() + per_step
                    while time.monotonic() < deadline and not future.done():
                        time.sleep(0.2)
                failed = future is not None and future.done() and future.exception() is not None
                s.update(state="error" if failed and last else "complete")
        seconds = time.monotonic() - start
        value, error = None, None
        if future is not None:
            error = future.exception()
            value = None if error else future.result()
        if error:
            outer.update(label=f"{live_label} failed after {seconds:.1f} s", state="error", expanded=False)
        elif future is not None:
            label = done_label(value, seconds) if done_label else f"{live_label} ready in {seconds:.1f} s"
            outer.update(label=label, state="complete", expanded=False)
        else:
            outer.update(label=f"Sample response in {seconds:.1f} s (simulated)", state="complete", expanded=False)
    return {"value": value, "error": str(error) if error else None, "seconds": seconds}


def gap_count(inv, status=None):
    return int((inv["status"] == status).sum()) if status else int((inv["status"] != "Managed").sum())
