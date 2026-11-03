# Process Safety Management (PSM) Knowledge Graph

![NLP](https://img.shields.io/badge/NLP-203858?style=flat-square)
![Sentence Transformers](https://img.shields.io/badge/Sentence%20Transformers-203858?style=flat-square)
![TF-IDF](https://img.shields.io/badge/TF--IDF-203858?style=flat-square)
![NetworkX](https://img.shields.io/badge/NetworkX-203858?style=flat-square)
![GraphRAG](https://img.shields.io/badge/GraphRAG-203858?style=flat-square)
![Ollama](https://img.shields.io/badge/Ollama-203858?style=flat-square)

**Live Cloud Demo:** [https://psm-knowlege-graph-db.streamlit.app/](https://psm-knowlege-graph-db.streamlit.app/) 
*(Note: Due to cloud container constraints, the Local AI Copilot tab requires running the repository locally with Ollama).*

This project links process-safety documents so engineers can trace equipment, hazards, safeguards and alarm-register gaps. It combines Python data pipelines, Natural Language Processing (NLP) and Graph Retrieval-Augmented Generation (GraphRAG). 

The pipeline structures Process Hazard Analyses, Alarm Registers and P&ID-related equipment references into a queryable process graph. Regex, fuzzy matching and text embeddings help map document text to tags and relationships. A local LLM answers questions using retrieved subgraphs; its responses still require checking against the underlying engineering records.

## System Previews

![Knowledge Graph Interface](assets/screenshot_2.png)

![Traversal Engine Analysis](assets/screenshot_3.png)

![Risk Analytics Dashboard](assets/screenshot_1.png)

## Dataset Metrics
The bundled synthetic demonstration datasets produce the following graph counts and audit coverage:

### Topological Process Graph (`PSM_Master_Inputs.graphml`)
- **Total Topological Entities (Nodes):** 3,584
- **Causal & Physical Relationships (Edges):** 5,537
- **Unique Process Equipment Mapped:** 219
- **Unique Hazard Scenarios (Causes/Consequences):** 2,685
- **Safety Instrumented Functions (SIFs) & Safeguards:** 481

### Automated Gap Analysis (`PSM_Master_Inputs.db`)
- **Total Safeguards Audited Against Alarm Register:** 104
- **Deterministic Loop & Intent Matching:** Audited across functional instrument loops and alarm priorities.

## Technical Architecture

### 1. Data Ingestion & NLP Extraction Pipeline (`pipeline/`)
The Python pipeline uses Pandas and NLP libraries to turn engineering text into relational tables:
- **`pha_study_flattener.py`:** Extracts core process node specifications using compiled Regular Expressions (Regex) over tabular subsets.
- **`hazop_flattener.py`:** Parses unstructured HAZOP matrices. Employs `rapidfuzz` (Fuzzy String Matching) via Levenshtein distance metrics to map human-written causal text to definitive equipment tags.
- **`sif_parser.py` & `alarms_parser.py`:** Utilizes `sentence-transformers` (`all-MiniLM-L6-v2`) to generate dense vector embeddings of safety text. It applies cosine similarity thresholds to isolate definitive Safety Instrumented Functions (SIFs) and process alarms from generic instrumentation.
- **`gap_analyzer.py`:** Computes cross-document integrity. Uses TF-IDF and cosine similarity to compare cause and consequence text. Separate loop, intent and severity rules flag mismatches between PHA requirements and alarm-register configuration.

### 2. Graph Construction & RDB Output
- **Relational Backend:** `rdb_builder.py` persists normalized data into a lightweight `SQLite` database (`PSM_Master_Inputs.db`).
- **Knowledge Graph Backend:** `graphdb_builder.py` utilizes `NetworkX` to construct a directed multigraph (`PSM_Master_Inputs.graphml`). Assets (Valves, Transmitters) and abstract concepts (Deviations, Causes, Safeguards) are mapped as nodes, with causal propagations represented as directed edges conforming to a strict Bowtie methodology constraint.

### 3. Frontend Visualization & GraphRAG Copilot
The presentation layer is deployed via `Streamlit`, interfacing directly with the `.db` and `.graphml` local instances:
- **Topological Traversal:** Implements `PyVis` for interactive force-directed graph rendering. Exposes shortest-path routing algorithms (`nx.all_shortest_paths`) to trace unmitigated failure propagations downstream or backtrack causal chains upstream.
- **GraphRAG Subsystem:** Integrates a local Large Language Model via `Ollama` (`llama3.2`). User queries trigger deterministic subgraph extraction based on entity mentions (Regex/Fuzzy matches). The retrieved subgraph is supplied as context for the answer. Retrieval limits the context available to the model; it does not guarantee a correct response.

## Deployment & Execution

Run the pipeline and Ollama copilot locally when working with engineering records that should stay on your machine. The hosted demo uses the bundled demonstration data.

### Prerequisites
- Python 3.9+
- Ollama runtime environment (`llama3.2` model instance active)

### Installation
```bash
git clone https://github.com/yuvipaloozie/PSM-Knowledge-Graph.git
cd PSM-Knowledge-Graph
pip install -r requirements.txt
ollama run llama3.2
```

### Execution
The repository has two Streamlit interfaces:

**Graph Visualization & AI Copilot:**
```bash
streamlit run appGraph.py
```

**Relational Explorer & Gap Analysis:**
```bash
streamlit run app.py
```

---
*Disclaimer: The datasets provided herein have been strictly anonymized and sanitized. All facility names, equipment numbers, drawing tags, and proprietary engineering parameters have been replaced with synthetic identifiers.*

