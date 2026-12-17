# Asset Exposure Discovery

A Snow Packs example: match external scan, DNS, WAF, cloud and inventory records to find a bank's internet-facing assets that have no owner, no protection, or a DNS record anyone could take over, and suggest who should own each gap.

**Landing page:** https://sfc-gh-siprasad.github.io/sfguide-asset-exposure-discovery/ · **Try it in your browser:** https://sfc-gh-siprasad.github.io/sfguide-asset-exposure-discovery/try/

![Exposure overview: 200 internet-facing assets, 75% fully managed, 34 needing an owner](docs/images/overview.png)

> **Illustrative example.** All data is synthetic, for a fictional bank. The logic is illustrative and is not production, security, or compliance advice. This is not an official Snowflake product and is not supported by Snowflake Support. Provided as is under Apache 2.0.

## What's inside

| Screen | What it shows | Snowflake capability (Live mode) |
| --- | --- | --- |
| Exposure overview | KPIs, gaps by business unit, the count for each status, which sources see each gap | Dynamic table `EXPOSURE_INVENTORY` |
| Gap queue | Every gap by severity, filterable, with the sources that see it | Dynamic table `EXPOSURE_INVENTORY` |
| Asset detail | The evidence trail across six sources, the severity breakdown, a suggested owner, and a decision | `AI_EMBED` + `VECTOR_COSINE_SIMILARITY` for candidates, `AI_COMPLETE` structured output for the pick; decisions in `OWNERSHIP_DECISIONS` |

The app runs in two modes from the same code, with a **Sample / Live** switch in the header:

- **Sample (default without a connection):** bundled synthetic data, no Snowflake account. Owner suggestions are templated from the evidence, wait a few seconds like a real call, and are labelled **Sample AI response**.
- **Live:** the same screens read the objects `sql/setup.sql` creates. Suggestions written by Cortex at setup are read from a table and labelled as such; **Ask Cortex again** runs AI_EMBED and AI_COMPLETE now and shows the measured time. If a live call fails, the app shows the error; it never falls back to sample data.

## Prerequisites

- Python 3.10 or later (tested with 3.12 and Streamlit 1.68).
- For Live mode:
  - A Snowflake account with Cortex AI functions: `AI_EMBED` with `snowflake-arctic-embed-m-v1.5` and `AI_COMPLETE` with `llama3.3-70b`, in your region or through [cross-region inference](https://docs.snowflake.com/en/user-guide/snowflake-cortex/cross-region-inference). Tested on AWS US East 2 with cross-region inference. Any edition.
  - `ACCOUNTADMIN` for Part A of `sql/setup.sql`. It is hard-coded in `sql/setup.sql` and `sql/cleanup.sql`. To use another role that can create and grant a role, a warehouse and a database, change the `USE ROLE` line in Part A of both files. Everything after Part A runs as the least-privilege role `EXPOSURE_ROLE`.
  - A [connection](https://docs.snowflake.com/en/developer-guide/snowflake-cli/connecting/configure-connections) in `~/.snowflake/connections.toml` or `config.toml`.

## Quick start (Sample mode, no account)

```bash
git clone https://github.com/sfc-gh-siprasad/sfguide-asset-exposure-discovery.git
cd sfguide-asset-exposure-discovery
python3 -m venv .venv && source .venv/bin/activate
pip install -r app/requirements.txt
streamlit run app/streamlit_app.py
```

## Live mode

1. Run `sql/setup.sql` top to bottom in a Snowsight worksheet, or `snow sql -c <your_connection> -f sql/setup.sql`. No find-and-replace is needed.
   It is safe to re-run: it reloads the data, rebuilds the inventory and asks Cortex for the owner suggestions again, and it keeps the decisions already recorded in `OWNERSHIP_DECISIONS`.
2. Install the connector: `pip install "snowflake-connector-python[pandas]"`.
3. Start the app with your connection:

   ```bash
   SNOWFLAKE_CONNECTION_NAME=<your_connection> streamlit run app/streamlit_app.py
   ```

   It opens in Live mode.
4. Optional, not yet tested: to run inside Snowflake, create a Streamlit in Snowflake app from `app/` with the `EXPOSURE_WH` warehouse and the `EXPOSURE_ROLE` role. The app's SQL uses `?` bind variables, which is what Snowpark's `Session.sql` supports, and its reads, suggestions and decision writes were checked through a Snowpark session from a laptop. The deployed runtime itself has not been tested.

## Objects created

All in one database, removed by `sql/cleanup.sql`:

| Object | Type | Purpose |
| --- | --- | --- |
| `EXPOSURE_ROLE` | Role | Least-privilege role; owns the database; has `SNOWFLAKE.CORTEX_USER` |
| `EXPOSURE_WH` | Warehouse | XSMALL, 60-second auto-suspend |
| `EXPOSURE_DISCOVERY.DATA` | Database and schema | Everything below |
| `EXTERNAL_SCAN`, `DNS_RECORDS`, `WAF_SITES`, `CLOUD_RESOURCES`, `CMDB_ASSETS`, `APP_INVENTORY` | Tables | The six synthetic sources ([data/README.md](data/README.md)) |
| `EXPOSURE_INVENTORY` | Dynamic table | One row per internet-facing name: matches, status, severity, evidence; target lag 1 hour |
| `APP_EMBEDDINGS`, `OWNER_CANDIDATES` | Tables | Application embeddings and the top 3 candidates for each gap |
| `OWNER_PROMPT` | SQL function | The owner-suggestion prompt, shared by setup and the app |
| `OWNER_SUGGESTIONS` | Table | One AI_COMPLETE suggestion for each of the 34 gaps that need an owner |
| `OWNERSHIP_DECISIONS` | Table | Decisions recorded in the app; kept when setup is re-run |

## Expected cost and time

- **Setup:** about 30 seconds of run time (32 s the first time, 23 s for a re-run, measured on AWS US East 2), plus a few minutes to read along.
- **Warehouse:** about 0.04 credits for setup, a re-run and a click-through of every screen, measured on the XSMALL `EXPOSURE_WH`. It suspends after 60 seconds idle. The dynamic table keeps a 1-hour target lag while it exists, so run `sql/cleanup.sql` (or `ALTER DYNAMIC TABLE EXPOSURE_INVENTORY SUSPEND`) when you're done.
- **Cortex AI:** at setup, AI_EMBED embeds 20 applications and 34 assets, and AI_COMPLETE writes 34 short structured suggestions (a few hundred tokens each). Each **Ask Cortex again** click is one more of each (3 to 4 seconds in testing). See the [consumption table](https://www.snowflake.com/legal-files/CreditConsumptionTable.pdf) for current rates.
- **Cleanup:** `sql/cleanup.sql` removes everything in a few seconds.

## Known limitations

- **Exact matching.** Hostnames match exactly after normalizing (case, trailing dot, `www.`). Wildcard certificates, HTTP redirects, IP ranges and shared IPs are not modelled.
- **Dynamic table refresh.** `EXPOSURE_INVENTORY` uses `UNION`, window functions and lambdas, so Snowflake may choose full refresh rather than incremental; on this data that takes seconds. Its 1-hour target lag means source changes can take up to an hour to show; run `ALTER DYNAMIC TABLE EXPOSURE_INVENTORY REFRESH` to see them now. Suggestions are not part of the dynamic table: they are written at setup, or on demand from the app.
- **Suggestions are suggestions.** The owner is picked from three candidates by similarity and a model, and the confidence is the model's own label. Analysts record the decision. Wording varies between runs.
- **Sample-mode suggestions are templated** from word overlap between the evidence and the application records, not from embeddings, so a few may differ from what Cortex picks in Live mode.
- **Streamlit in Snowflake** has not been tested (see Live mode, step 4).

## Customize with Cortex Code

- "Explain how this pack decides an asset's coverage status, then map its six source tables to my scan, DNS, WAF, cloud and CMDB tables without changing any objects."
- "Replace the synthetic data with views over my development tables. Propose least-privilege access and a validation plan first, and keep `scripts/check_parity.py` passing."
- "Add wildcard-certificate matching and a 'Certificate mismatch' status to EXPOSURE_INVENTORY and app/exposure.py, with a severity rule, and update the gap queue."

For the full walkthrough, see [BUILD-GUIDE.md](BUILD-GUIDE.md).

## How it works

- Six source tables stand in for an attack-surface scan, public DNS, the WAF, two clouds, the CMDB and the application inventory.
- The `EXPOSURE_INVENTORY` dynamic table normalizes names, matches the sources and gives each name one status and a severity. `app/exposure.py` implements the same rules for Sample mode, and `scripts/check_parity.py` checks they agree.
- AI_EMBED shortlists three candidate applications for each gap; AI_COMPLETE picks one and explains why, using one shared prompt function.
- Architecture, KPI formulas and the data-mapping worksheet are in [BUILD-GUIDE.md](BUILD-GUIDE.md); the planted stories are in [data/README.md](data/README.md).

## Repository

| Path | What |
| --- | --- |
| `app/` | Streamlit app; `exposure.py` is the matching logic, `data_sources.py` the Sample and Live sources |
| `sql/setup.sql`, `sql/cleanup.sql` | Snowflake setup (with generated data) and cleanup |
| `scripts/generate_data.py` | Regenerates `data/*.csv` and the data section of `sql/setup.sql` |
| `scripts/check_parity.py` | Compares SQL and Python matching (`--live`) |
| `scripts/build_try_data.py`, `scripts/check_try.py` | Builds and checks the hosted example in `docs/try/` |
| `scripts/capture_screenshots.py`, `scripts/apptest_sample.py` | Screenshots and a Sample-mode smoke test |

## License and disclaimer

Apache 2.0, see [LICENSE](LICENSE). This is an illustrative example on synthetic data, not an official Snowflake product, and not supported by Snowflake Support. Review and test before any production use.

Owner: Siddharth Prasad · Last reviewed: December 2026
