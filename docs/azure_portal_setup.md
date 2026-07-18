# Creating the Azure services manually (Portal UI)

Do these once, by hand, before you start building the Docker stack. They
create the exact same resources the Terraform code in `infra/terraform`
describes — the Terraform is there for later, when you want to reproduce or
tear down this environment reliably. Names below match the Terraform
defaults so you can switch to `terraform import` or a clean `terraform apply`
later without renaming anything.

Only two Azure services are required by the architecture: **Storage
(ADLS Gen2)** and **Azure Databricks**. Key Vault and Container Registry are
recommended but optional — included below, skip them if you want the bare
minimum. Kafka, dltHub, Kestra, dbt, and Streamlit all run in Docker, not as
Azure PaaS resources.

---

## 0. Prerequisites

- An Azure subscription (portal.azure.com), with permissions to create
  resource groups and role assignments (Owner or Contributor + User Access
  Administrator).
- Decide your region up front — use the **same region** for every resource
  below to avoid cross-region latency/egress costs. This guide uses `Central India`.

---

## 1. Resource Group

1. Portal search bar → **Resource groups** → **+ Create**.
2. Subscription: your subscription.
3. Resource group name: `rg-airq-dev`
4. Region: `Central India`
5. **Review + create** → **Create**.

Everything else below is created *inside* this resource group.

---

## 2. Storage Account (Azure Data Lake Storage Gen2)

This is the Data Lake in the diagram, and it holds **raw ingested data
only** — one container, `raw`. Bronze/Silver/Gold are NOT containers
here: they're managed Delta tables that Databricks owns and stores itself
(step 3), so the data lake doesn't need to know about them.

1. Portal search bar → **Storage accounts** → **+ Create**.
2. **Basics** tab:
   - Resource group: `rg-airq-dev`
   - Storage account name: `sgairqdatalake` (must be globally unique,
     lowercase letters/numbers only — append random digits if taken)
   - Region: `Central India`
   - Performance: **Standard**
   - Redundancy: **LRS** (locally-redundant is enough for dev)
3. **Advanced** tab:
   - Under **Data Lake Storage Gen2**, check **Enable hierarchical
     namespace**. This is the setting that turns a plain storage account into
     ADLS Gen2 — don't skip it.
4. **Review + create** → **Create**.
5. Once deployed, go to the resource → left menu **Data storage → Containers**
   → **+ Container**, and create one container:
   - `raw`
6. Grab credentials for `.env`: left menu **Security + networking → Access
   keys** → copy **key1** → this is `AZURE_STORAGE_ACCOUNT_KEY`.

---

## 3. Azure Databricks Workspace

This is the **warehouse**: it reads raw data from `raw`, then owns
Bronze/Silver/Gold itself as managed Delta tables in its built-in Hive
metastore (`CREATE SCHEMA` + `saveAsTable`, no `LOCATION`) — Databricks
manages that storage internally; it isn't anything you create in the data
lake. dbt and the dashboard query Gold by `schema.table`
(`gold.air_quality_weather`), never by path.

1. Portal search bar → **Azure Databricks** → **+ Create**.
2. **Basics** tab:
   - Resource group: `rg-airq-dev`
   - Workspace name: `dbw-airq-dev`
   - Region: `Central India` (must match the storage account)
   - Pricing tier: **Standard** (Premium is only needed for Unity Catalog /
     credential passthrough / notebook RBAC — none of which this setup uses)
3. **Review + create** → **Create**. This takes a few minutes.
4. Once deployed, go to the resource in the Azure Portal → on the
   **Overview** page click **Launch Workspace**. This opens a new browser
   tab, signs you in via Azure AD SSO, and drops you into the Databricks
   workspace UI (`https://adb-xxxxxxxxxxxxxxxx.xx.azuredatabricks.net`).
   Copy that URL now — it's `DATABRICKS_HOST` in `.env`.

5. **Create the cluster.**
   - In the left sidebar, click **Compute**.
   - Click **Create compute**.
   - **Cluster name**: `airq-cluster` (or leave the default).
   - **Policy**: `Unrestricted` (default is fine for dev).
   - **Node type**: under **Multi node** vs **Single node**, pick
     **Single node** (cheapest — no worker nodes, everything runs on the
     driver, plenty for this data volume).
   - **Databricks Runtime Version**: pick the default LTS option with
     Spark ≥ 3.5 (e.g. `15.4 LTS`).
   - **Node type** (VM size): open the dropdown and pick whichever smallest
     **General Purpose** size it lets you select — don't chase a specific
     SKU name. Azure free-trial subscriptions get a small default vCPU
     quota, and older families like `DSv2` (e.g. `Standard_DS3_v2`) are
     often excluded entirely; which families are actually available varies
     by subscription and region. The dropdown itself only lists sizes your
     quota permits, so whatever you can select there will work.
     - If **every** size errors out on create (a "quota exceeded" message
       naming a specific vCPU family), go to Azure Portal → your
       subscription → **Usage + quotas**, search for the family named in
       the error, and either request an increase or pick a different
       family/region. Free-trial subscriptions frequently can't get quota
       increases approved until upgraded to Pay-As-You-Go — in that case,
       trying a different region than `Central India` sometimes has looser
       default trial quota.
   - Expand **Advanced options** → **Automatic termination**: set to
     `30` minutes (keeps dev costs down — the cluster shuts itself off
     when idle).
   - Click **Create compute** (bottom of the page). It takes a few minutes
     to spin up — you can move on to the next step while it starts.

6. **Grant the cluster read access to `raw`.** Notebooks only ever read
   from the `raw` container (everything past Bronze lives in the
   Hive metastore, not ADLS), so this is the one credential Databricks
   needs — and it's a plain cluster setting, no CLI or secret scope
   required:
   - Go back to **Compute** → click your cluster (`airq-cluster`) →
     **Edit** (top right).
   - Expand **Advanced options** → open the **Spark** tab.
   - In the **Spark config** text box, paste one line, using the storage
     key you copied in step 2.6:
     ```
     fs.azure.account.key.sgairqdatalake.dfs.core.windows.net <paste-your-storage-key-here>
     ```
   - Click **Confirm** / **Save**, then **Confirm and restart** if the
     cluster is already running.
   - This is a dev-only shortcut — the key is visible in plain text to
     anyone with cluster-edit permission. For anything beyond a personal
     project, move it into a Databricks secret scope instead (create one
     via `<your-workspace-url>/#secrets/createScope` in the browser, then
     reference it in the Spark config as
     `{{secrets/airq/storage-account-key}}` — but populating the actual
     secret *value* has no UI, it requires the Databricks CLI or REST API,
     which is why this guide skips it for now).

7. **Import the notebooks.** In the left sidebar, click **Workspace** →
   expand **Users** → click your own email (your home folder — the `Users`
   folder itself is protected and won't let you create anything directly
   inside it, only inside your personal folder underneath it) →
   **Create → Folder**, name it `airq` → inside it, **Import** (or
   drag-and-drop) the three files from `databricks/notebooks/` in this
   repo: `01_bronze_ingest.py`,
   `02_silver_transform.py`, `03_gold_aggregate.py`. (If you'd rather sync
   from Git directly: left sidebar → **Repos** → **Add Repo**, point it at
   this project's remote, and the notebooks live under
   `databricks/notebooks/` in the checked-out repo instead — skip the
   manual import in that case.)

8. **Generate an access token** for Kestra/dbt/Streamlit to call the
   workspace API from outside Databricks:
   - Top-right user icon → **Settings**.
   - Left sidebar → **Developer**.
   - Next to **Access tokens**, click **Manage**.
   - Click **Generate new token**, give it a description (`airq-pipeline`),
     leave lifetime at 90 days or set `0` for no expiry (dev only).
   - Click **Generate**, then copy the token immediately — Databricks only
     shows it once. Paste it into `.env` as `DATABRICKS_TOKEN`.

9. **Create a SQL Warehouse** (needed for dbt and the Streamlit dashboard
   to query Gold over SQL):
   - Left sidebar → **SQL Warehouses**.
   - Click **Create SQL Warehouse**.
   - Name: `airq-warehouse`.
   - Cluster size: `2X-Small` (smallest, cheapest).
   - Auto stop: `10` minutes.
   - Click **Create**.
   - Once it's listed, click into it → **Connection details** tab → copy
     the **HTTP Path** (looks like `/sql/1.0/warehouses/xxxxxxxxxxxxxxxx`)
     into `.env` as `DATABRICKS_HTTP_PATH`.

10. **Create the Job** that chains the three notebooks (this is what
    Kestra's `RunNow` task in `orchestration/kestra/flows/air_quality_pipeline.yml`
    triggers):
    - Left sidebar → **Workflows** → **Jobs** tab → **Create Job**.
    - Top left, rename the job from "New Job" to `airq-bronze-silver-gold`.
    - **Task 1**: Task name `bronze` → Type `Notebook` → Source `Workspace`
      → browse to `.../airq/01_bronze_ingest` → Cluster: pick
      `airq-cluster` (existing, not a new job cluster — keeps costs
      predictable) → **Create task**.
    - Click **+ Add task** → Task name `silver` → same notebook path
      pattern (`.../airq/02_silver_transform`) → same cluster → under
      **Depends on**, select `bronze` → **Create task**.
    - Click **+ Add task** again → Task name `gold` → notebook
      `.../airq/03_gold_aggregate` → same cluster → **Depends on**: `silver`
      → **Create task**.
    - You should now see three boxes in a line: `bronze → silver → gold`.
      This matches the task graph in `databricks/jobs/job_config.json`.
    - Click **Run now** once to sanity-check it end to end.
    - Copy the numeric **Job ID**, shown next to the job name at the top of
      the page (or in the URL, `.../jobs/<job-id>`), into `.env` as
      `DATABRICKS_JOB_ID`.

---

## 4. Key Vault (recommended, not required)

Central place for the OpenWeather API key, OpenAQ API key, storage key, and
Databricks token instead of leaving them only in `.env`.

1. Portal search bar → **Key vaults** → **+ Create**.
2. Resource group: `rg-airq-dev`, Name: `kv-airq-dev`, Region: `Central India`,
   Pricing tier: **Standard**.
3. **Review + create** → **Create**.
4. Go to the resource → **Access configuration** → confirm **Azure
   role-based access control** (or use classic access policies) → if RBAC,
   go to **Access control (IAM)** → **Add role assignment** → role **Key
   Vault Secrets Officer** → assign to yourself.
5. **Objects → Secrets → + Generate/Import**, create:
   - `openweather-api-key` = your OpenWeather API key (streaming source)
   - `openaq-api-key` = your OpenAQ API key (batch source — register at
     https://explore.openaq.org/register; every v3 endpoint requires this)
   - `datalake-primary-access-key` = the storage key from step 2.6

---

## 5. Container Registry (optional — only if deploying images off your laptop)

Skip this entirely if everything runs on your local Docker engine. Needed
only if you later deploy the Streamlit dashboard or Kestra to Azure
Container Apps / App Service.

1. Portal search bar → **Container registries** → **+ Create**.
2. Resource group: `rg-airq-dev`, Registry name: `acrairqdev` (globally
   unique), Region: `Central India`, SKU: **Basic**.
3. **Review + create** → **Create**.
4. **Access keys** blade → enable **Admin user** → note username/password
   for `docker login`.

---

## 6. What you now have vs. what's still local

| Component (from diagram)        | Where it runs                          |
|----------------------------------|-----------------------------------------|
| OpenWeather API / OpenAQ         | External APIs, no setup needed          |
| Apache Kafka                     | Docker (`docker-compose.yml`)           |
| dltHub                           | Docker (`docker-compose.yml`)           |
| Kestra                           | Docker (`docker-compose.yml`)           |
| **Azure Data Lake Gen2**         | **Azure — created above (step 2)**      |
| **Azure Databricks**             | **Azure — created above (step 3)**      |
| dbt                               | Docker (`docker-compose.yml`)           |
| Streamlit                        | Docker (`docker-compose.yml`)           |

Once steps 2–4 are done, fill in `.env` (copy from `.env.example`) with the
real storage account name/key, Databricks host/token, and OpenWeather key,
then move to `docker compose up` for the rest of the stack.

---

## 7. Later: switching to Terraform

When you're ready to stop clicking through the portal (e.g. for a second
environment, or to version-control the infra), `infra/terraform` reproduces
everything above. Two options:

- **Fresh environment**: change `environment`/`resource_group_name` in
  `terraform.tfvars` and `terraform apply` — leaves what you built by hand
  untouched.
- **Adopt the existing resources**: `terraform import` each resource
  (resource group, storage account, Databricks workspace, Key Vault) into
  the Terraform state so future changes go through `terraform apply` instead
  of the portal. Do this only once you're comfortable reading a `terraform
  plan` diff, since a mismatched import can otherwise cause Terraform to want
  to "fix" resources it thinks drifted.
