# Build guide: Asset Exposure Discovery

How the pack is made, how its numbers are defined, and how to adapt it to your own data with Cortex Code (CoCo). Commands, objects, cost and limitations are in the [README](README.md).

## 1. Outcome and users

A bank wants every internet-facing asset to have an accountable owner, protection that fits it, and no DNS record that someone else could take over. The data to check that already exists, but in six systems that rarely agree.

| User | Uses | Decides |
| --- | --- | --- |
| Attack-surface analyst | Gap queue, asset detail | Who owns each gap; accept, reassign or dismiss the suggestion |
| Security engineering lead | Exposure overview | Which gap types and business units to tackle first |
| Application owner | The routed decision | Add the asset to the inventory, put it behind the WAF, or take it down |

## 2. Architecture

```mermaid
flowchart LR
  subgraph Sources
    S[EXTERNAL_SCAN] --- D[DNS_RECORDS] --- W[WAF_SITES]
    C[CLOUD_RESOURCES] --- M[CMDB_ASSETS] --- A[APP_INVENTORY]
  end
  Sources --> I[[EXPOSURE_INVENTORY<br/>dynamic table]]
  A --> E[APP_EMBEDDINGS<br/>AI_EMBED]
  I --> K[OWNER_CANDIDATES<br/>cosine similarity, top 3]
  E --> K
  K --> G[OWNER_SUGGESTIONS<br/>AI_COMPLETE, structured]
  I --> App[Streamlit app]
  G --> App
  App -->|fresh suggestion| F[AI_EMBED + AI_COMPLETE<br/>OWNER_PROMPT]
  App -->|decisions| O[(OWNERSHIP_DECISIONS)]
```

| Snowflake capability | Where | What it does |
| --- | --- | --- |
| [Dynamic tables](https://docs.snowflake.com/en/user-guide/dynamic-tables-about) | `EXPOSURE_INVENTORY` | Normalizes hostnames, matches the six sources, assigns status and severity; refreshes within an hour of a source change |
| [AI_EMBED](https://docs.snowflake.com/en/sql-reference/functions/ai_embed) and `VECTOR_COSINE_SIMILARITY` | `APP_EMBEDDINGS`, `OWNER_CANDIDATES`, the app's fresh suggestion | Ranks applications by how similar their description is to an asset's evidence |
| [AI_COMPLETE structured output](https://docs.snowflake.com/en/sql-reference/functions/ai_complete-structured-outputs) | `OWNER_SUGGESTIONS`, the app's fresh suggestion | Picks one of the three candidates and explains why, as an object with `owner_team`, `app_name`, `confidence`, `reason` |
| SQL UDF | `OWNER_PROMPT` | Holds the prompt once, so setup and the app can't drift apart |
| Least-privilege role | `EXPOSURE_ROLE` | Owns the database; has `SNOWFLAKE.CORTEX_USER` and usage on one XSMALL warehouse |

**Governance.** Everything after Part A of `sql/setup.sql` runs as `EXPOSURE_ROLE`, which owns only the example database. The model sees only the evidence text for one asset and the names and owners of three applications; no credentials or customer data are involved. Decisions record `CURRENT_USER()`.

**Method.** Status is decided in a fixed order, most urgent first, so each asset gets exactly one. Matching is exact after normalizing (lower case, trimmed, no trailing dot, no leading `www.`). The inventory is matched by hostname first, then by IP. A cloud resource matches on its public IP or, for a CNAME record, its provider hostname. The same rules are in `app/exposure.py` (Sample mode) and `sql/setup.sql` Part D (Live mode). `scripts/check_parity.py` checks that the two give identical rows.

## 3. KPIs

| KPI | Definition | Formula | Source | Screen | On the synthetic data |
| --- | --- | --- | --- | --- | --- |
| Internet-facing assets | Distinct normalized names seen by the scan or in public DNS | `COUNT(*)` | `EXPOSURE_INVENTORY` | Overview | 200 |
| Fully managed | Share with an inventory owner, behind the WAF if it serves web traffic, and no dangling record | `AVG(status = 'Managed')` | `EXPOSURE_INVENTORY` | Overview | 75% (150) |
| Need an owner | Dangling DNS, shadow IT and ownership gaps | `COUNT_IF(status IN ('Dangling DNS','Shadow IT','Ownership gap'))` | `EXPOSURE_INVENTORY` | Overview, queue | 34 (stories 1, 2, 4, 5) |
| Dangling DNS | Matches only a deleted cloud resource | `NOT in_cloud AND deleted match` | `EXPOSURE_INVENTORY` | Overview | 7 (story 5) |
| Owned but unprotected | In the inventory, port 80 or 443 open, not on the WAF | `in_cmdb AND web AND NOT on_waf` | `EXPOSURE_INVENTORY` | Overview | 16 (story 3) |
| Severity | Urgency of one gap | Status points (Dangling 40, Shadow 30, Ownership 20, Unprotected 15) + 20 risky port (21, 22, 3306, 3389, 5432, 8080, 9200) + 10 login or admin page + 10 end-of-life technology; Managed is 0 | `EXPOSURE_INVENTORY.severity` | Queue, detail | 15 to 70; Jenkins test server is highest (story 2) |
| Source coverage | Share of assets in a status that a source knows about | `AVG(in_<source>)` by status | `EXPOSURE_INVENTORY` | Overview | Shadow IT: scan 100%, inventory and cloud 0% |

## 4. Build it with CoCo

| Phase | Prompt | Done when |
| --- | --- | --- |
| Understand | "Read `sql/setup.sql` Part D and `app/exposure.py`. Explain how a hostname gets its status, with one example of each status from the data." | You can say why `summer-promo.meridianbank.example` is Dangling DNS |
| Deploy as-is | "Run `sql/setup.sql` on my connection, then start the app in Live mode and open the most severe gap." | The overview shows 200 assets and 34 needing an owner |
| Map your data | "Map my scan, DNS, WAF, cloud and CMDB tables to this pack's six source tables using the worksheet in BUILD-GUIDE.md. Propose views, don't change my tables." | Six views with the pack's column names over your data |
| Adapt the rules | "Add wildcard certificate and redirect matching to EXPOSURE_INVENTORY, and the same in app/exposure.py. Keep scripts/check_parity.py passing." | Parity passes and the new matches show in the evidence trail |
| Adapt the suggestions | "Add service tags and on-call groups to the application text in APP_EMBEDDINGS, and show the confidence reasons in the app." | Suggestions cite the new evidence |
| Tighten governance | "Give analysts a read role on the inventory and a separate role that can insert into OWNERSHIP_DECISIONS." | Analysts can decide but not change the sources |
| Validate | "Compare EXPOSURE_INVENTORY with last quarter's attack-surface review and list differences." | Every difference is explained |

## 5. Map your data

| Pack table.column | Meaning | Your source | Notes |
| --- | --- | --- | --- |
| `EXTERNAL_SCAN.hostname`, `ip`, `open_ports` | What the internet can reach | Attack-surface scanner | `open_ports` is a comma-separated list |
| `EXTERNAL_SCAN.http_title`, `technology`, `cert_org` | Evidence for owner matching and severity | Scanner fingerprints | Mark end-of-life versions with "(end of life)" or change the rule |
| `DNS_RECORDS.name`, `record_type`, `target` | Public names | Authoritative DNS export | A and CNAME only |
| `WAF_SITES.hostname` | Protected hosts | WAF configuration | |
| `CLOUD_RESOURCES.public_ip`, `public_dns`, `state` | Cloud footprint, including deleted resources | Cloud inventory or config history | Deleted resources are what make dangling DNS detectable |
| `CLOUD_RESOURCES.tag_app`, `tag_owner` | Strongest owner evidence | Resource tags | |
| `CMDB_ASSETS.hostname`, `ip`, `owner_team` | Accountable owner | CMDB | Matching uses hostname, then IP |
| `APP_INVENTORY.description`, `domains`, `owner_team` | Candidate owners | Application portfolio | Richer descriptions give better suggestions |

## 6. Validate

- **Reconcile the counts.** `SELECT status, COUNT(*) FROM EXPOSURE_INVENTORY GROUP BY status` against the KPIs above, then against a recent manual review of your own estate.
- **Check SQL and Python agree.** `python3 scripts/check_parity.py --live` compares `EXPOSURE_INVENTORY` with `app/exposure.py` row by row.
- **Spot-check matches.** For a sample of Managed assets, confirm the inventory match is right; matches by IP deserve a second look where IPs are shared.
- **Treat suggestions as suggestions.** Measure how often analysts accept them (`OWNERSHIP_DECISIONS.decision`) before relying on the confidence label.
- **Guardrails.** Confirm `EXPOSURE_ROLE` can't read anything outside its database, and that the model prompt contains only the evidence text.
