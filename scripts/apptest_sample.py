"""Sample-mode AppTest: every page renders, the queue opens an asset, a suggestion runs, a decision records."""
import os

os.environ["AED_SAMPLE_DELAY"] = "0"
os.environ.pop("SNOWFLAKE_CONNECTION_NAME", None)
from streamlit.testing.v1 import AppTest  # noqa: E402

APP = "/Users/siprasad/work/sfguide-asset-exposure-discovery/app/streamlit_app.py"
os.chdir(os.path.dirname(APP))
for page in ("app_pages/overview.py", "app_pages/queue.py", "app_pages/detail.py"):
    at = AppTest.from_file(APP, default_timeout=60)
    at.switch_page(page).run()
    print(page, "exceptions:", [e.value for e in at.exception], "metrics:", [(m.label, m.value) for m in at.metric][:5])

at = AppTest.from_file(APP, default_timeout=60)
at.switch_page("app_pages/detail.py").run()
print("first asset:", at.selectbox(key="detail_host").value)
at.button(key="ask_" + at.selectbox(key="detail_host").value).click().run()
print("exceptions:", [e.value for e in at.exception])
print("badges/markdown:", [m.value for m in at.markdown][-6:])
at.selectbox(key="detail_host").set_value("citrix-04.meridianbank.example").run()
print("unprotected exceptions:", [e.value for e in at.exception], [m.value for m in at.markdown if "WAF" in m.value][:1])
