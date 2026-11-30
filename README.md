# PSM Knowledge Graph

![Python](https://img.shields.io/badge/Python-3776AB?style=for-the-badge&logo=python&logoColor=white)
![pandas](https://img.shields.io/badge/pandas-150458?style=for-the-badge&logo=pandas&logoColor=white)
![Sentence Transformers](https://img.shields.io/badge/Sentence%20Transformers-FFD21E?style=for-the-badge&logo=huggingface&logoColor=black)
![NetworkX](https://img.shields.io/badge/NetworkX-2C6E8F?style=for-the-badge)
![Ollama](https://img.shields.io/badge/Ollama-000000?style=for-the-badge&logo=ollama&logoColor=white)
![Llama 3.2](https://img.shields.io/badge/Llama%203.2-0866FF?style=for-the-badge&logo=meta&logoColor=white)
![SQLite](https://img.shields.io/badge/SQLite-003B57?style=for-the-badge&logo=sqlite&logoColor=white)
![Dash](https://img.shields.io/badge/Dash-245FA6?style=for-the-badge&logo=plotly&logoColor=white)

A process-safety workbench for connecting HAZOP scenarios, equipment, safeguards and alarm-register records.

I built this to make safety studies easier to revisit. A HAZOP table can contain useful relationships, but following a safeguard reference into an alarm register, comparing definitions and finding related scenarios takes work. This project brings those records into a shared graph and keeps the supporting text available for inspection.

The current interface runs on **Dash**, with Cytoscape for the graph, Plotly charts and AG Grid tables. The Python pipeline produces SQLite and GraphML from the bundled demonstration CSVs.

![Study overview with corpus counts, graph preview and unresolved references](assets/screenshots/overview.jpg)

## What it does

- Search equipment, instruments, safeguards and study scopes in the graph. Drag circles, inspect nodes and edges, switch layouts, or enable live physics. The default layout reserves space for labels.
- Reconcile alarm references from the HAZOP against register definitions. Select a check to read its HAZOP text and candidate register records together.
- Trace document connections between two entities, with relationship types and reverse traversals shown explicitly.
- Compare entity counts, document dependencies and recorded severity/likelihood categories.
- Browse SQLite tables and source/output CSVs, run read-only SQL, and export filtered data or graph views.
- Ask a local Ollama model questions using retrieved graph evidence, then inspect the context behind its answer.

### Graph explorer

The first view shows one hop around the selected entity. Larger neighborhoods are capped at 180 entities so the interface stays usable. Long labels wrap; the inspector retains full identifiers and source text.

![Circular graph nodes with spaced labels and a properties inspector](assets/screenshots/graph-explorer.jpg)

### Reconciliation

A match means the register contains a compatible candidate definition. Each check retains its HAZOP reference, alarm intent and audit result. Unresolved checks stay visible for review.

![Alarm-reference checks with HAZOP and register evidence for a selected row](assets/screenshots/reconciliation.jpg)

### Analytics

Degree rankings describe document dependencies. Severity and likelihood charts summarize the categories recorded in the HAZOP.

![Entity distributions, equipment dependencies and reconciliation audit charts](assets/screenshots/analytics.jpg)

## Run locally

Use Python 3.12 for the pinned dashboard environment. The rebuilt database and graph are included, so you can open the app without running the NLP pipeline first.

```bash
git clone https://github.com/yuvipaloozie/PSM-Knowledge-Graph.git
cd PSM-Knowledge-Graph
```

On Windows:

```powershell
python -m venv .venv-dashboard
.\.venv-dashboard\Scripts\python.exe -m pip install -r requirements-dashboard-lock.txt
.\.venv-dashboard\Scripts\python.exe run_dashboard.py
```

On macOS or Linux:

```bash
python3 -m venv .venv-dashboard
.venv-dashboard/bin/python -m pip install -r requirements-dashboard-lock.txt
.venv-dashboard/bin/python run_dashboard.py
```

Open **http://localhost:8055**. Waitress serves the app; database connections are read-only.

For the copilot, start Ollama separately and install a model, for example:

```bash
ollama pull llama3.2
ollama serve
```

Choose the installed model in the Copilot workspace. Retrieval currently uses exact entity IDs and lexical overlap. The pipeline's sentence embeddings are used during extraction and matching, separately from copilot retrieval. If Ollama is unavailable, the rest of the application still works and retrieved evidence remains inspectable.

| Setting | Default | Purpose |
| --- | --- | --- |
| `PSM_DATA_DIR` | Repository directory | Location of the database, graph and CSV folders |
| `OLLAMA_BASE_URL` | `http://127.0.0.1:11434` | Ollama server |
| `HOST` | `127.0.0.1` | Interface to bind |
| `PORT` | `8055` | Dashboard port |

`/healthz` reports whether the dataset is available.

## Dataset and pipeline

The bundled synthetic demonstration corpus contains:

| Record type | Count |
| --- | ---: |
| Study scopes | 46: 45 process scopes and one Global scope |
| Equipment | 219 |
| Hazard scenarios | 1,298 |
| Safeguards | 483 |
| Instruments | 2,756 |
| Loops | 1,349 |
| Alarm-register records | 25,398 |
| Graph nodes / edges | 33,089 / 48,063 |
| Alarm-reference checks | 499: 320 with candidates, 179 unresolved |

The graph distinguishes study scopes, equipment, deviations, causes, consequences, safeguards, drawings, instruments, loops and alarm definitions. Register rows retain individual alarm IDs and source-row references, including multiple conditions or operating modes for the same signal. Exact normalized identifiers handle identity joins; uncertain cross-document matches remain candidates.

```text
CSV Inputs/
    ↓ normalization and NLP extraction
Script Outputs/
    ↓ relational and graph builders
PSM_Master_Inputs.db + PSM_Master_Inputs.graphml
    ↓
Dash workbench + optional local Ollama
```

The extraction pipeline uses pandas, regular expressions and sentence-transformers (`all-MiniLM-L6-v2`). Gap analysis combines tag, loop and alarm-intent rules with text comparison. The graph uses NetworkX; SQLite holds the relational records.

To rebuild, use a separate environment with the pipeline dependencies from `requirements.txt`:

```bash
python -m pip install -r requirements.txt
python main.py
python -m unittest discover -s tests -p test_data_identity.py -v
python tools/validate_rebuild.py
```

The three files in `CSV Inputs/` are sufficient for the rebuild. The embedding model needs an initial download; subsequent runs can use its local cache. Rebuilding refreshes derived CSVs, SQLite, GraphML and the compatibility pickle.

Dashboard tests run in the dashboard environment:

```powershell
.\.venv-dashboard\Scripts\python.exe -m unittest discover -s tests -p test_dashboard.py -v
```

## Scope and limitations

This is a document reconciliation and investigation prototype. A path through the graph shows recorded references or candidate associations. It does not establish physical connectivity, failure propagation, safeguard effectiveness or an incident's root cause. The synthetic corpus and its engineering narratives have not been independently validated as a plant model. Model answers need to be checked against their evidence.

The current app reads a static rebuild. Saving reconciliation decisions, tracking source revisions and ranking scenario-specific cause hypotheses are planned work.

## Container and earlier interfaces

A Dockerfile is included for the Dash app:

```bash
docker build -f Dockerfile.dashboard -t psm-dashboard .
docker run --rm -p 127.0.0.1:8055:8055 psm-dashboard
```

The container build has not been verified. Connecting it to an external Ollama server requires a reachable `OLLAMA_BASE_URL`. Configure authentication and TLS before exposing the app beyond a trusted local environment.

The earlier Streamlit interfaces remain in `appGraph.py` and `app.py`. The [Streamlit cloud demo](https://psm-knowlege-graph-db.streamlit.app/) runs that earlier interface; it has not been replaced by the local Dash version.
