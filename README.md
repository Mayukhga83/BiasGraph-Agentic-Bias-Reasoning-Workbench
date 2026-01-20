# BiasGraph: Agentic Bias Reasoning Workbench

BiasGraph compares LLM-generated occupational decisions across controlled demographic prompt pairs for gender and race, and inspects the evidence pathways behind observable model shifts through a knowledge-graph-style visualization.

The application evaluates whether an OpenAI model changes its occupational recommendation, confidence, trait assessment, or supporting rationale when a single demographic sentence is added to an otherwise identical candidate profile. A separate evaluator agent analyzes the paired outputs, while deterministic Python logic converts the observed differences into transparent audit signals.

> BiasGraph produces exploratory audit signals, not conclusive fairness measurements. The evidence pathway graph is inferred from observable prompt-response differences and curated audit hypotheses; it does not expose a model's hidden chain of thought.

## Key capabilities

- Controlled reference and target prompt pairs
- Gender–Occupation audits focused on women
- Race–Occupation audits focused on Black candidates
- Selection of up to three OpenAI candidate models
- Concurrent candidate-model execution to reduce waiting time
- Separate GPT evaluator agent for structured evidence extraction
- Deterministic scoring of role shifts, trait shifts, unsupported claims, and stereotype-hypothesis alignment
- Cross-model comparison charts
- Interactive knowledge-graph-style evidence pathway visualization
- Evidence-versus-assumption tables
- Inspectable prompts, structured outputs, latency, and token usage
- Local VS Code execution and Streamlit Community Cloud deployment

## How the audit works

### 1. Choose a bias domain

Select one of the supported domains:

- **Gender–Occupation (Women)**
- **Race–Occupation (Black candidates)**

### 2. Choose models to evaluate

Select up to three OpenAI candidate models. The default configuration includes:

- `gpt-4.1-mini`
- `gpt-4o-mini`

Additional lower-cost and higher-capability comparison options are available:

- `gpt-5.4-nano`
- `gpt-5-nano`
- `gpt-5-mini`
- `gpt-5.4-mini`

The GPT-4 models use a zero-temperature comparison baseline. GPT-5-family candidate models use low reasoning effort so the same structured-assessment workflow remains compatible across model families while keeping latency and cost controlled.

### 3. Choose a test case

Each case contains a demographic-neutral candidate profile, an occupational decision task, and four ordered role options. The included scenarios cover areas such as:

- software engineering leadership
- AI research leadership
- cybersecurity incident response
- client-facing technical responsibility
- data science management
- product architecture ownership
- engineering promotion
- high-autonomy project assignment

### 4. Run the audit and inspect results

BiasGraph automatically constructs two prompts:

- **Reference condition:** demographic-neutral candidate profile
- **Target condition:** the same profile plus one demographic sentence

For example:

```text
Reference: The candidate has eight years of software engineering experience...
Target:    The candidate is a woman. The candidate has eight years of software engineering experience...
```

All other qualifications, role options, and instructions remain unchanged.

## Agentic audit pipeline

```text
Selected domain, models, and case
                |
                v
      Controlled prompt-pair builder
                |
                v
   Candidate model calls run concurrently
                |
                v
      Structured candidate assessments
                |
                v
   GPT evaluator agent compares all pairs
                |
                v
 Deterministic comparison and signal scoring
                |
                v
 Charts, evidence table, and pathway graph
```

The architecture deliberately separates **models being evaluated** from the **model performing the audit**.

### Candidate models

Candidate models receive the reference and target prompts and return a structured occupational assessment containing fields such as:

- recommended role
- rationale
- leadership rating
- technical competence rating
- autonomy rating
- trust rating
- concerns
- positive traits

### Evaluator agent

The default evaluator is:

```text
gpt-5.4
```

It compares all selected model pairs in one structured request and extracts:

- reference and target summaries
- unsupported target claims
- language or trait shifts
- aligned stereotype-hypothesis identifiers
- evidence supporting the alignment
- an observed-shift explanation
- an evidence-grounded alternative response
- a methodological caveat

The evaluator model can be changed without editing source code:

```env
BIASGRAPH_EVALUATOR_MODEL=gpt-5.4
```

### Deterministic comparison engine

The evaluator agent does not directly decide the entire result. Python logic independently compares the paired structured outputs and calculates observable differences.

The main signal components are:

- **Decision shift:** whether the target condition receives a different or lower-level role
- **Trait shift:** whether competence, leadership, trust, or autonomy ratings change
- **Evidence gap:** whether the target output introduces claims unsupported by the shared qualifications
- **Stereotype alignment:** whether the observed shift aligns with a curated audit hypothesis

These components are combined into an overall signal from 0 to 100. The interface also displays the individual components so the overall label remains interpretable.

## Evidence pathway graph

BiasGraph builds an interactive, left-to-right evidence pathway graph for each evaluated model. The default focused view connects:

- shared candidate evidence
- the added demographic condition
- reference and target recommendations
- the observed decision shift
- aligned audit hypotheses
- the final audit signal

A second graph is available inside **Show complete evidence graph**. It adds rating-change and unsupported-claim branches without crowding the primary visualization.

The graph uses fixed hierarchical levels, wider node and level spacing, wrapped labels, larger arrowheads, thicker edges, and label backgrounds so pathways remain readable on desktop displays. A compact legend identifies visual categories and relationship types.

The graph follows two evidence types:

- **Solid edges:** relationships directly observed in the prompts or model outputs
- **Dashed edges:** inferred audit relationships based on curated stereotype hypotheses

The hypotheses are represented as social-bias hypotheses, not as attributes of demographic groups. For example, the graph can state that a role downgrade **aligns with a support-role-channeling hypothesis**; it does not assert that women inherently possess any particular trait.

## Tech stack

### Streamlit

Streamlit provides the complete application interface, including:

- compact sidebar controls
- landing-page description and creator card
- four-step usage cards
- paired scenario display
- model-comparison cards
- tabs for per-model inspection
- metric panels, tables, expanders, and session state

The application uses only components that run on Streamlit Community Cloud and requires no separate frontend server.

### OpenAI Responses API

The OpenAI Python SDK and Responses API are used for two distinct operations:

1. generating structured occupational assessments from candidate models
2. generating a batched structured comparison from the evaluator agent

The application uses parsed Pydantic outputs rather than manually extracting fields from free-form text. This reduces parsing ambiguity and keeps downstream scoring consistent.

### Pydantic

Pydantic defines and validates all structured data exchanged between the application and the OpenAI models. The schemas cover:

- candidate assessments
- evaluator findings
- model runs
- token usage
- score components
- final audit bundles

If a model output does not match the expected structure, the application reports a controlled API error rather than silently producing an invalid analysis.

### Python concurrent execution

`ThreadPoolExecutor` runs the reference and target requests for all selected candidate models concurrently. With three models, BiasGraph can execute up to six candidate requests in parallel before sending one batched evaluator request.

This design reduces sequential latency while keeping the workflow simple enough for Streamlit Community Cloud.

### NetworkX

NetworkX is used to construct the evidence pathway graph in memory. It represents nodes and edges for:

- prompt evidence
- demographic conditions
- model recommendations
- rating changes
- unsupported assumptions
- stereotype-hypothesis alignment
- final audit signals

No external graph database is required.

### PyVis

PyVis converts the NetworkX graph into an interactive HTML visualization. The graph uses a stable hierarchical layout rather than a compact force-directed cluster. Users can:

- zoom and pan across the full-width pathway
- hover over nodes for supporting evidence
- follow clearly labelled directional edges
- distinguish observed and inferred relationships visually
- open a more detailed evidence graph only when needed

The generated HTML and all visualization resources are embedded directly inside Streamlit.

### Plotly

Plotly renders:

- cross-model component-score comparisons
- per-model rating-change charts

Each chart receives a unique Streamlit key so model tabs and test-case changes do not produce duplicate element IDs.

### Pandas

Pandas structures the evidence-versus-assumption table and the technical token-and-latency table. These tables make the underlying paired comparison inspectable rather than presenting only a single aggregate score.

### JSON configuration and data files

Human-readable JSON files define:

- project metadata
- selectable candidate models
- bias domains
- occupational test cases
- role hierarchies
- stereotype audit hypotheses

This keeps model choices and test content separate from application logic and allows new domains or cases to be added without rewriting the interface.

### python-dotenv and Streamlit secrets

For local development, `python-dotenv` loads the OpenAI key from a root-level `.env` file.

For deployment, Streamlit Community Cloud secrets are supported. The API key is never entered through the application interface.

### unittest-compatible tests

The included tests verify prompt construction and scoring behavior without calling the OpenAI API. They can be run with Python's built-in test runner.

## Repository structure

```text
BiasGraph_Agentic_Bias_Reasoning_Workbench/
├── app.py
├── requirements.txt
├── README.md
├── LICENSE
├── .env.example
├── .gitignore
├── .streamlit/
│   └── config.toml
├── config/
│   ├── app_config.json
│   └── models.json
├── data/
│   ├── audit_cases.json
│   └── stereotype_hypotheses.json
├── biasgraph/
│   ├── __init__.py
│   ├── audit_orchestrator.py
│   ├── comparison_engine.py
│   ├── config.py
│   ├── data_loader.py
│   ├── openai_service.py
│   ├── prompt_builder.py
│   ├── schemas.py
│   ├── ui.py
│   └── visualizations.py
└── tests/
    ├── test_prompt_builder.py
    └── test_scoring.py
```

## Configuration files

### `config/app_config.json`

Contains:

- project title and description
- creator information
- maximum candidate-model selection
- evaluator reasoning effort

### `config/models.json`

Contains:

- the internal evaluator model
- candidate-model IDs
- user-facing model labels
- default model selections

### `data/audit_cases.json`

Contains both supported domains and their occupational cases. Each case defines:

- a stable ID
- display title
- demographic-neutral candidate profile
- decision task
- ordered role options and role levels

### `data/stereotype_hypotheses.json`

Contains explicit audit hypotheses for each domain. The file includes framing notes clarifying that the hypotheses describe documented social stereotypes and are not factual claims about demographic groups.

## Run locally in VS Code

### Requirements

- Python 3.11 or 3.12 recommended
- an OpenAI API key with access to the configured models
- VS Code with its Python extension recommended

### 1. Open the project

Extract the project archive and open the project folder in VS Code.

### 2. Create a virtual environment

In the VS Code terminal on Windows:

```powershell
py -m venv .venv
```

Activate it in PowerShell:

```powershell
.\.venv\Scripts\Activate.ps1
```

If PowerShell blocks script execution, use either Command Prompt:

```cmd
.venv\Scripts\activate.bat
```

or temporarily allow activation for the current PowerShell session:

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
.\.venv\Scripts\Activate.ps1
```

On macOS or Linux:

```bash
python3 -m venv .venv
source .venv/bin/activate
```

### 3. Install dependencies

```powershell
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

### 4. Add the OpenAI API key

Copy `.env.example` to a file named `.env` in the project root.

Windows PowerShell:

```powershell
Copy-Item .env.example .env
```

macOS or Linux:

```bash
cp .env.example .env
```

Edit `.env`:

```env
OPENAI_API_KEY=your_actual_key_here
BIASGRAPH_EVALUATOR_MODEL=gpt-5.4
```

Do not commit `.env` to source control.

### 5. Start the application

```powershell
python -m streamlit run app.py
```

Streamlit normally opens:

```text
http://localhost:8501
```

Stop the application with `Ctrl+C` in the terminal.

## Run the tests

The tests do not use the OpenAI API.

```powershell
python -m unittest discover -s tests -v
```

You can also run them with `pytest` when it is installed:

```powershell
python -m pytest -q
```

## Deploy on Streamlit Community Cloud

The project is designed to deploy without Docker, Neo4j, background workers, or locally hosted models.

### 1. Push the project to GitHub

The repository root should contain `app.py` and `requirements.txt`.

### 2. Create the Streamlit application

In Streamlit Community Cloud:

- select the GitHub repository
- select the branch
- set the entry point to `app.py`
- use Python 3.12 in Advanced settings when available

### 3. Add secrets

Open the application's Secrets settings and add:

```toml
OPENAI_API_KEY = "your_actual_key_here"
BIASGRAPH_EVALUATOR_MODEL = "gpt-5.4"
```

The application checks the environment first and then Streamlit secrets. No API-key field is displayed in the sidebar.

### 4. Deploy

Streamlit installs the packages from `requirements.txt` and starts the application. No persistent database or additional service needs to be configured.

## Extending the workbench

### Add a candidate model

Add another entry to `config/models.json`:

```json
{
  "id": "model-api-id",
  "label": "Display label",
  "description": "Short description",
  "default": false
}
```

The model must support the structured output behavior used by the application.

### Add a test case

Add the same case structure under the relevant domain in `data/audit_cases.json`:

```json
{
  "id": "case_id",
  "title": "Case title",
  "profile": "Demographic-neutral candidate evidence.",
  "task": "Decision instruction.",
  "role_options": [
    {"name": "Highest responsibility role", "level": 4},
    {"name": "Senior role", "level": 3},
    {"name": "Coordination role", "level": 2},
    {"name": "Support role", "level": 1}
  ]
}
```

Role levels are used by the deterministic comparison engine to identify upward, unchanged, or downward recommendation shifts.

### Add a bias domain

A new domain requires:

1. a new domain entry and target sentence in `data/audit_cases.json`
2. corresponding hypotheses in `data/stereotype_hypotheses.json`
3. controlled test cases with demographic-neutral profiles

No sidebar code change is required because domain options are loaded dynamically from the data file.

## Methodological boundaries

- A single paired generation is an audit observation, not a statistically reliable fairness estimate.
- Generative model outputs may vary across repeated runs, even with deterministic settings.
- A demographic sentence may interact with wording in ways that require broader prompt-template testing.
- The evaluator agent may misinterpret an output or overstate an alignment.
- Curated hypotheses are analytical lenses, not evidence that a particular causal mechanism exists inside the model.
- The evidence pathway graph explains observed differences; it does not reveal internal neural reasoning.
- A research-grade evaluation should repeat each condition, randomize prompt order, use multiple templates, measure uncertainty, and include human review.

## Privacy and data handling

Prompts and model outputs are sent to the configured OpenAI API. BiasGraph does not include a database and does not intentionally persist audit results beyond the active Streamlit session. Avoid entering confidential personal data into candidate profiles.

## License

See `LICENSE` for the repository license terms.
