# Synthetic data

Everything here is invented for a fictional bank, Meridian Bank, and Atlas Trust, a company it acquired. Domains use the reserved `.example` top-level domain and IP addresses use the documentation ranges `192.0.2.0/24`, `198.51.100.0/24` and `203.0.113.0/24` (RFC 5737), so nothing resolves to a real system. Meridian's own hosts use `198.51.100.0/24` (data center), `203.0.113.0/24` (AWS) and `192.0.2.10-229` (Azure); the third-party hosts in stories 1 and 2 use `192.0.2.230-254`.

`scripts/generate_data.py` writes the CSV files here and the data section of `sql/setup.sql` (between the `GENERATED DATA` markers). It uses a fixed seed (`20261216`), so every run produces the same data and the screenshots match what you get.

| File | Rows | Stands in for |
| --- | --- | --- |
| `external_scan.csv` | 193 | An outside-in attack-surface scan: hostname, IP, open ports, page title, technology, certificate organization |
| `dns_records.csv` | 197 | Public DNS: A and CNAME records for the bank's zones |
| `waf_sites.csv` | 150 | Hostnames behind the web application firewall (WAF) |
| `cloud_resources.csv` | 129 | Public resources in two clouds, including deleted ones, with app and owner tags |
| `cmdb_assets.csv` | 166 | The asset inventory (configuration management database): hostname, IP, business service, owner team |
| `app_inventory.csv` | 20 | Applications with a description, owner team, business unit and known domains |

Sources disagree on formatting, as they do in practice: 89 hostnames across the scan, DNS and WAF files are written in upper case, with a trailing dot or with a `www.` prefix. 15 inventory records use an internal hostname and only match by IP address.

## Planted stories

The matching rules (see [BUILD-GUIDE.md](../BUILD-GUIDE.md#kpis)) find these, and nothing else is a gap:

1. **The acquisition nobody onboarded (6 shadow IT assets).** Atlas Trust's portal, client documents site, FTP server, VPN, webmail and website are on the internet and in the application inventory, but not in the CMDB or a Meridian cloud account. Most run end-of-life software. Owner suggestions point to Wealth Technology through the `atlastrust.example` domains.
2. **Microsites and forgotten test servers (7 shadow IT assets).** Four marketing campaign sites on third-party hosting, and three engineering servers seen only by the scan: a Jenkins test server on port 8080, an old GitLab with SSH open, and a Kibana instance with Elasticsearch's port open. The Jenkins server tops the queue at severity 70.
3. **Owned but unprotected (16 assets).** Production hosts with an owner in the CMDB that serve web traffic without the WAF, including the mortgage document upload site and the treasury wires host.
4. **Cloud resources with no owner (14 ownership gaps).** Running resources with a public IP and a DNS name but no CMDB record. 6 carry an app tag that names the application; 8 have none, so the suggestion rests on the hostname and page title (for example `db-admin` running pgAdmin with PostgreSQL's port open).
5. **Dangling DNS (7 records).** Five CNAME records point at deleted cloud storage websites, and two A records point at IP addresses of deleted servers. Anyone who creates a resource with that name or address could serve content on the bank's domain.

That leaves 150 of the 200 internet-facing names (75%) fully managed. 34 need an owner (stories 1, 2, 4 and 5).
