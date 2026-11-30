# Product Requirements Document (PRD) — Agentic Codebase Investigator

| Field | Value |
|---|---|
| **Project** | Agentic Codebase Investigator — Reverse Engineering, Debugging & Token-Efficient Agentic AI |
| **Version** | 1.04 |
| **Date** | 2026-11-30 |
| **Status** | Draft |

---

## Table of Contents

1. [Product Overview](#1-product-overview)
   1.1. [Background](#11-background)
   1.2. [Problem Statement](#12-problem-statement)
   1.3. [Technology Choices](#13-technology-choices)
2. [Goals & Success Criteria](#2-goals--success-criteria)
   2.1. [Primary Goals](#21-primary-goals-derived-from-spec-3)
   2.2. [Success Criteria KPIs](#22-success-criteria-kpis)
3. [Research Questions](#3-research-questions)
4. [Scope](#4-scope)
   4.1. [In Scope](#41-in-scope)
   4.2. [Out of Scope](#42-out-of-scope)
5. [Functional Requirements](#5-functional-requirements)
   5.1. [Grphify Integration](#51-grphify-integration)
   5.2. [Obsidian Vault](#52-obsidian-vault)
   5.3. [Reverse Engineering](#53-reverse-engineering)
   5.4. [LangGraph Agent Workflow](#54-langgraph-agent-workflow)
   5.5. [Bug Fix & Before/After](#55-bug-fix--beforeafter)
   5.6. [Token Savings Comparison](#56-token-savings-comparison)
   5.7. [Original Extensions](#57-original-extensions)
6. [Non-Functional Requirements](#6-non-functional-requirements)
7. [User Roles](#7-user-roles)
8. [Deliverables](#8-deliverables)
9. [Recommended Repository Structure](#9-recommended-repository-structure)
10. [Constraints & Assumptions](#10-constraints--assumptions)
    10.1. [Constraints](#101-constraints)
    10.2. [Assumptions](#102-assumptions)
11. [Glossary](#11-glossary)
12. [Revision History](#12-revision-history)

---

## 1. Product Overview

### 1.1 Background

This project investigates bugs in unfamiliar Python codebases with a graph-guided LangGraph agent.


The system demonstrates how **graph-based code representation**, **hierarchical documentation**, and **knowledge-based navigation** enable understanding of complex systems, performing reverse engineering, and saving tokens compared to naive raw code reading.

### 1.2 Problem Statement


When debugging an unfamiliar codebase, a naive agent that reads all source files blindly wastes tokens, context window, and API calls. By first constructing a **knowledge graph** (via Grphify) and navigating through an **Obsidian vault** (index.md → hot.md → component notes), an agent can pinpoint bugs with far fewer resources.

### 1.3 Technology Choices

| Dimension | Choice | Rationale |
|---|---|---|
| **Agent Framework** | **LangGraph** | Spec §6.1 recommends LangGraph for free/limited accounts. LangGraph provides explicit state machines with controllable step counts. |
| **Graph Extraction** | **Grphify** (`graphify` CLI, package: `graphifyy` ≥ 0.8.40) | Required by Spec §5.1. Produces `graphify-out/graph.json`, `GRAPH_REPORT.md`, community clusters, and interactive HTML. Obsidian vault export via `graphify export obsidian`. |
| **Knowledge Base** | **Obsidian Vault** | Required by Spec §5.1. Serves as the active knowledge space for navigation. |
| **Target Codebase** | **andela/buggy-python** | Chosen from Spec §2 base repositories. Contains buggy Python scripts designed to test bug identification and fixing capabilities. |
| **Package Manager** | **uv** | Per project rules — mandatory for all dependency management. |

---

## 2. Goals & Success Criteria

### 2.1 Primary Goals (derived from Spec §3)

| # | Goal | Spec Citation |
|---|---|---|
| G1 | Build a Grphify graph representation of an unfamiliar Python codebase | Spec §5.1 |
| G2 | Construct a structured Obsidian vault with `index.md`, `hot.md`, and component documentation | Spec §5.1 |
| G3 | Perform reverse engineering: extract architectural block diagram and OOP schema | Spec §5.2 |
| G4 | Build and execute a LangGraph agent for graph-guided bug investigation, identification, and explanation | Spec §5.3 |
| G5 | Fix the identified bug with before/after evidence at both code and knowledge levels | Spec §5.4 |
| G6 | Prove token savings: compare naive baseline vs. graph-guided approach | Spec §5.5 |
| G7 | Implement at least one original extension beyond minimum requirements | Spec §5.6 |

### 2.2 Success Criteria (KPIs)

| KPI | Target |
|---|---|
| Token savings (graph-guided vs. naive) | ≥ 30% reduction in input tokens |
| File reads (graph-guided vs. naive) | ≥ 50% reduction in files read |
| Iterations to root cause | ≤ 3 investigation rounds |
| Bug correctly identified and fixed | Yes — passing test after fix |
| Obsidian vault completeness | `index.md` + `hot.md` + ≥ 2 component notes |
| Reverse engineering deliverables | ≥ 1 architectural block diagram + ≥ 1 OOP schema |
| LangGraph workflow | ≥ 3 distinct nodes with clear state transitions |
| Test coverage | ≥ 85% (project standard) |
| Ruff violations | 0 (project standard) |
| Max file length | ≤ 150 lines (project standard) |

### 2.3 Evaluation Philosophy


The project is evaluated on the **investigation process**, not only the fix. Reviewers assess:

| Dimension | What is evaluated |
|---|---|
| **How you investigate** | Evidence of graph-guided reasoning — graph → vault → code snippets, not blind file reading |
| **How you document** | Obsidian vault evolution before/after investigation; README captures the journey, not just the outcome |
| **How you use the AI agent** | The agent is an engineering tool with controlled steps and measurable context reduction — not a black box |
| **How you prove efficiency** | Quantified comparison (tokens, file reads, iterations) showing graph-guided work outperforms naive reading |

A technically correct fix with no documented process does not meet the project goals. A well-documented investigation with a clear before/after at both the code and knowledge levels is the target.

---

## 3. Research Questions


The following research questions will be answered as part of the project deliverables (README, reports, Obsidian notes):

| # | Question | Spec Reference |
|---|---|---|
| RQ1 | What is the actual architecture of the project, and what was discovered that wasn't obvious at first glance? | Spec §4 |
| RQ2 | Which components, modules, classes, or functions are the most central in the system? | Spec §4 |
| RQ3 | Where are the complexity hotspots, shared responsibilities, or "God Nodes"? | Spec §4 |
| RQ4 | How can an architectural block schema and OOP schema be extracted when original documentation is sparse? | Spec §4 |
| RQ5 | How was the bug identified, what was the root cause, and which steps led to it? | Spec §4 |
| RQ6 | What was the advantage of the graph representation and Obsidian navigation vs. linear file reading? | Spec §4 |
| RQ7 | How did the graph-guided AI agent save tokens or reduce unnecessary code reads? | Spec §4 |
| RQ8 | What additional improvements, extensions, or agent mechanisms would be added next? | Spec §4 |

---

## 4. Scope

### 4.1 In Scope

The system will:

1. **Graphify the target codebase** — Run Grphify on `andela/buggy-python` to produce `graph.json`, community clusters, and initial Obsidian notes.

2. **Build an Obsidian vault** — Create a structured knowledge base with:
   - `index.md` — Central entry describing system structure and main navigation paths (Spec §5.1)
   - `hot.md` — Focused context page for the critical bug investigation area (Spec §5.1)
   - Additional Markdown pages documenting key components, tests, findings, suspects, and fix process (Spec §5.1)

3. **Reverse engineer the codebase** — Extract and document:
   - Architectural block diagram describing main system parts and data/control flow between them (Spec §5.2)
   - OOP schema describing classes, usage relationships, composition, inheritance, wrapping, or relevant object patterns (Spec §5.2)

4. **Build a LangGraph debugging agent** with the following workflow nodes:
   - **Knowledge Load** — Load Grphify graph + Obsidian vault into agent context
   - **Bug Analysis** — Analyze bug reports and failed tests using graph knowledge
   - **Suspect Ranking** — Identify candidate modules/functions using graph centrality and proximity
   - **Code Inspection** — Fetch and analyze only the relevant code snippets (not the entire codebase)
   - **Root Cause Identification** — Determine the exact cause of the bug
   - **Fix Generation** — Propose and apply the code fix
   - **Verification** — Run tests to confirm the fix

5. **Fix a real bug** in the target codebase with clear before/after evidence at both code and knowledge levels (Spec §5.4).

6. **Prove token savings** by running and comparing two scenarios:
   - **Naive baseline**: Agent reads raw source files without focus (Spec §5.5)
   - **Graph-guided**: Agent navigates through Grphify, `index.md`, `hot.md`, and Obsidian pages (Spec §5.5)
   - Comparison metrics: tokens consumed, files read, iterations, quality/speed of reaching root cause (Spec §5.5)

7. **Implement original extensions** beyond minimum requirements (Spec §5.6).

### 4.2 Out of Scope

| Item | Reason |
|---|---|
| Fixing multiple bugs | Spec §6.1 |
| Analyzing the entire andela/buggy-python repo exhaustively | Spec §6.2 |
| Sending all code to the LLM at once | Spec §6.2 |
| CrewAI implementation | Chose LangGraph; CrewAI is an alternative in Spec §5.3 but not selected. |

---

## 5. Functional Requirements

### 5.1 Grphify Integration

| ID | Requirement | Priority |
|---|---|---|
| FR-1.1 | The system shall run Grphify on the target codebase (`andela/buggy-python`) to produce `graph.json` | Must |
| FR-1.2 | The system shall produce `index.md` as a central navigation page describing the codebase structure | Must |
| FR-1.3 | The system shall produce `hot.md` as a focused context page for the bug investigation area | Must |
| FR-1.4 | The Grphify output shall include community clustering of code entities | Should |
| FR-1.5 | The Grphify output shall identify entity relationships (imports, calls, dependencies) | Must |

### 5.2 Obsidian Vault

| ID | Requirement | Priority |
|---|---|---|
| FR-2.1 | The Obsidian vault shall serve as an "active knowledge space" not just a file collection (Spec §5.1) | Must |
| FR-2.2 | `index.md` shall describe system structure and main navigation routes | Must |
| FR-2.3 | `hot.md` shall provide focused context for the critical bug area | Must |
| FR-2.4 | Additional notes shall document key components, tests, investigation findings, suspects, and fix process (Spec §5.1) | Must |
| FR-2.5 | Notes shall be interconnected with internal links | Should |

### 5.3 Reverse Engineering

| ID | Requirement | Priority |
|---|---|---|
| FR-3.1 | Produce an architectural block diagram showing main system parts and flow between them (Spec §5.2) | Must |
| FR-3.2 | Produce an OOP schema showing classes, usage, composition, inheritance, or relevant patterns (Spec §5.2) | Must |
| FR-3.3 | Diagrams must reflect engineering understanding, not just folder/file structure (Spec §5.2) | Must |

### 5.4 LangGraph Agent Workflow

| ID | Requirement | Priority |
|---|---|---|
| FR-4.1 | The agent shall be built using LangGraph with a state-machine workflow | Must |
| FR-4.2 | The agent MUST operate in a graph-guided approach: first rely on Grphify outputs and Obsidian pages, then request relevant code snippets (Spec §5.3) | Must |
| FR-4.3 | The workflow must define each step's/agent's role and context reduction mechanisms for efficiency (Spec §5.3) | Must |
| FR-4.4 | The agent shall investigate, identify, and explain the bug | Must |
| FR-4.5 | The agent shall propose and apply a fix | Must |
| FR-4.6 | The agent shall verify the fix through test execution | Must |
| FR-4.7 | **Explicit termination outcome** — Every investigation run shall end with one termination reason: `verified` (a verification command completed successfully), `exhausted` (verification failed and the attempt budget was consumed), `timeout` (verification exceeded its time limit and was stopped), `blocked` (the path policy of NFR-11 denied a model-requested read or write), or `error` (an expected execution or setup failure, such as a verify command that cannot be launched); `not_run` is the non-success default for results that did not execute the workflow. Reaching the end of the workflow, missing verification data, or an applied patch shall never be reported as success, and a passing check without an applied patch shall be reported as such. The reason shall be identical in the SDK result, its JSON serialization, the CLI summary and exit status, and the Markdown report. (Project-level engineering requirement supporting [PRD §5.4 FR-4.6] and [PRD §5.5 FR-5.2].) | Must |

### 5.5 Bug Fix & Before/After

| ID | Requirement | Priority |
|---|---|---|
| FR-5.1 | Perform a real code fix after bug identification (Spec §5.4) | Must |
| FR-5.2 | Clearly show: what was the problem, why it occurred, what change was made, how fix success was verified (Spec §5.4) | Must |
| FR-5.3 | Show before/after status at the knowledge level: which pages, nodes, links, or insights were added to Obsidian after investigation and fix (Spec §5.4) | Must |
| FR-5.4 | Show what changed in the understanding of the architecture (Spec §5.4) | Should |

### 5.6 Token Savings Comparison

| ID | Requirement | Priority |
|---|---|---|
| FR-6.1 | Implement a naive baseline where the agent works on many raw files without sufficient focus (Spec §5.5) | Must |
| FR-6.2 | Implement a graph-guided mode where the agent works through Grphify, `index.md`, `hot.md`, and Obsidian pages (Spec §5.5) | Must |
| FR-6.3 | Compare and report: tokens consumed, files/units read, iterations/rounds, and quality/speed of reaching root cause and fix (Spec §5.5) | Must |
| FR-6.4 | **Experimental Parity** — Naive and graph-guided modes shall use the same provider-call path, provider and model configuration, generation parameters, system instructions, canonical prompt envelope, response schema, retry behavior, telemetry conversion, tracing, budget accounting, correctness gate, and artifact schema. The controlled experimental treatment shall be the context-acquisition strategy and its resulting context payload. A deterministic parity fingerprint shall represent the shared configuration, and comparison execution shall reject mismatched shared configuration before provider calls. (Project-level engineering requirement supporting scientific validity of [PRD §5.5 FR-6.3] comparison.) | Must |

### 5.7 Original Extensions

| ID | Requirement | Priority |
|---|---|---|
| FR-7.1 | Implement at least one original extension beyond minimum requirements (Spec §5.6) | Must |
| FR-7.2 | Candidate extension: Rank suspect nodes by centrality and proximity to failed tests (Spec §5.6) | Should |
| FR-7.3 | Candidate extension: Architecture comparison before/after fix using graphs or schemas (Spec §5.6) | Could |
| FR-7.4 | Candidate extension: Dynamic diff — generate a typed pre/post structural comparison of graph entities, relationships, and communities from `graph.json` snapshots before and after the fix (Spec §5.6) | Could |
| FR-7.5 | **Partially Implemented** — Orphan detection: identify unreachable/weakly-connected graph entities. Core algorithm, SDK exposure (`InvestigatorSDK.detect_orphans()`), and unit tests are implemented (T7.07 Done). Run-scoped JSON and Markdown reporting and closure evidence remain pending (T6.05 In Progress). Selected as the T6.05 additional extension. (Spec §5.6) | Must |
| FR-7.6 | **Implemented** — Impact report: given changed symbols, traverse reverse-dependency edges and list all entities that would be affected by a change. (Spec §5.6) | Must |
| FR-7.7 | **Multi-Signal Weakness Detection** — The system shall implement a configurable weakness detector over graph and source evidence, producing typed findings with stable IDs, severity, confidence, evidence anchors, and deterministic ranking. Required signals: (1) high-degree entity, (2) isolated or weakly-connected component, (3) ambiguous/unknown/low-confidence relationship, (4) broken dependency path, (5) semantic duplicate. Python semantic duplicate analysis shall use AST-aware methods, not regex. Findings shall not overstate evidence: missing source anchors are source-validation failures not broken dependency paths; high-degree nodes are not automatically cross-community bridges; isolated components are not automatically defects; graph reachability does not prove runtime impact. (Project-level engineering requirement supporting [PRD §5.7 FR-7.1] original extension.) | Should |

### 5.8 Self-Review Service

These are project-level engineering requirements that enable reproducible, evidence-derived quality assessment. They support the expectation that each release demonstrates measurable quality and honest reporting.

| ID | Requirement | Priority |
|---|---|---|
| FR-8.1 | **Keyless repository and quality checks** — The self-review service shall execute all structural and linting checks (ruff, mypy, file-length, SDK boundary, gatekeeper boundary) without requiring provider API credentials. | Must |
| FR-8.2 | **Evidence-derived rubric scoring** — Earned rubric points shall be computed from actual check results and evidence discovered at run time. Configuration defines maximum points and policies only; pre-awarded earned scores are prohibited. | Must |
| FR-8.3 | **Mandatory-gate score caps** — When one or more mandatory gates fail, the final score shall be capped below the raw rubric score. Example: raw score 94, correctness gate FAIL → mandatory cap 59 → final score 59. This is illustrative policy documentation, not generated evidence. | Must |
| FR-8.4 | **Typed JSON and Markdown reports with provenance** — The service shall produce a canonical JSON report and a Markdown rendering derived from it. Both shall include: commit SHA, dirty-worktree state, rubric version, configuration hash, relevant tool versions, commands executed, durations, timestamps, and evidence paths. The Markdown shall be derived from the JSON, not authored independently. | Must |

---

## 6. Non-Functional Requirements

| ID | Requirement | Priority |
|---|---|---|
| NFR-1 | Test coverage ≥ 85% (project standard) | Must |
| NFR-2 | Zero Ruff lint violations (project standard) | Must |
| NFR-3 | No file exceeds 150 lines (project standard) | Must |
| NFR-4 | All configuration externalized to `config/*.json` or `.env` (project standard) | Must |
| NFR-5 | All business logic flows through SDK layer (project standard) | Must |
| NFR-6 | All external API calls flow through Gatekeeper (project standard) | Must |
| NFR-7 | Full docstrings on all modules, classes, functions (project standard) | Must |
| NFR-8 | Use `uv` for all dependency management (project standard) | Must |
| NFR-9 | DRY — no duplicated logic across 2+ files (project standard) | Must |
| NFR-10 | Measure and log files read, LLM call count, and tokens at each individual workflow step — not only in the final comparison report (Spec §6.1) | Should |
| NFR-11 | **Path confinement** — The agent's own source reads (suspect inspection, naive source context) and patch writes shall stay inside the canonical configured target directory. Model-provided paths are repository-relative; absolute paths, parent traversal and symlinks resolving outside the root are denied, and a denied direct read or write ends the run as `blocked` (FR-4.7). Caller-selected graph files and vault directories keep their own authorization; recursive vault reads stay inside the selected vault. This confines the agent's path-based operations; it is not a sandbox for executed code. (Project-level security requirement supporting [PRD §5.4 FR-4.5] and ISO/IEC 25010 Security.) | Must |
| NFR-12 | **Bounded verification** — Each verification command shall run under a finite, configurable time limit (`agent.verification_timeout_seconds`, default 300 s; positive and finite, invalid values rejected). On timeout the command's process group shall be terminated, then killed, and reaped, with bounded output collection, and the run shall end as `timeout` (FR-4.7). (Project-level reliability requirement supporting [PRD §5.4 FR-4.6] and ISO/IEC 25010 Reliability.) | Must |

---

## 7. User Roles

| Role | Description |
|---|---|
| **Developer** | Primary user — builds, runs, and demonstrates the system |

---

## 8. Deliverables


| # | Deliverable | Spec Reference |
|---|---|---|
| D1 | Complete Python solution code | Spec §7 |
| D2 | LangGraph agent workflow implementation | Spec §7 |
| D3 | Grphify outputs (`graph.json`, `GRAPH_REPORT.md`, etc.) | Spec §7 |
| D4 | Complete Obsidian vault with linked Markdown pages, including `index.md` and `hot.md` | Spec §7 |
| D5 | Bug analysis report: problem description, root cause, investigation process, and fix | Spec §7 |
| D6 | Token comparison report between baseline and graph-guided | Spec §7 |
| D7 | Architectural block diagram | Spec §7 |
| D8 | OOP schema | Spec §7 |
| D9 | Before/after proof for code fix and system understanding | Spec §7 |
| D10 | Documentation of extensions and original ideas | Spec §7 |
| D11 | README.md meeting all Spec §8 requirements, including visual elements: screenshots of Obsidian vault, rendered Mermaid diagrams, before/after code diff, and token comparison chart | Spec §8 |

---

## 9. Recommended Repository Structure


Adapted to project standards:

```
code/
├── pyproject.toml
├── uv.lock
├── README.md
├── config/
│   └── rate_limits.json          # API rate limit configuration
├── src/
│   └── codebase_investigator/
│       ├── __init__.py
│       ├── shared/
│       │   ├── __init__.py
│       │   ├── version.py        # Global version 1.00
│       │   └── gatekeeper.py     # API gatekeeper
│       └── sdk/
│           └── sdk.py            # Single SDK entry point
├── obsidian/                     # Obsidian vault
│   ├── index.md
│   ├── hot.md
│   └── ... (component notes)
├── graph-home/                   # Grphify workspace
│   ├── .graphify/
│   │   └── repos/
│   │       └── andela/
│   │           └── buggy-python/
│   └── graphify-out/             # Grphify output (graph.json, GRAPH_REPORT.md, etc.)
├── reports/                      # Analysis reports
│   ├── bug_analysis.md
│   └── token_comparison.md
├── tests/
│   └── ...
└── docs/
    ├── PRD.md                    # This document
    ├── PLAN.md                   # Architecture plan
    └── TODO.md                   # Task tracking
```

---

## 10. Constraints & Assumptions

### 10.1 Constraints

| # | Constraint | Source |
|---|---|---|
| C1 | Must use LangGraph or CrewAI | Spec §5.3 |
| C2 | Must use Grphify for graph extraction | Spec §5.1 |
| C3 | Must build Obsidian vault with `index.md` + `hot.md` | Spec §5.1 |
| C4 | Must choose a bug from one of the three specified base repositories | Spec §2 |
| C5 | Agent must be graph-guided (Grphify → Obsidian → code snippets), not naive | Spec §5.3 |
| C6 | Must demonstrate token savings with quantitative comparison | Spec §5.5 |
| C7 | The project must be a complete GitHub repository | Spec §7 |
| C8 | AI agent must be activated only after the graph and vault context are built — never on raw files directly (Spec §6.1) | Spec §6.1 |
| C9 | If BugsInPy is chosen as the target repository, the codebase must be cloned and run in an isolated environment (virtualenv or Docker) to avoid dependency conflicts (Spec §6.1) | Spec §6.1 |

### 10.2 Assumptions

| # | Assumption |
|---|---|
| A1 | The `andela/buggy-python` repository contains at least one identifiable, fixable bug |
| A2 | Grphify can successfully analyze the target codebase and produce `graph.json` |
| A3 | The available LLM API quota is sufficient for both baseline and graph-guided runs |
| A4 | The target codebase is small enough to analyze within project time constraints (Spec §6.1) |

---

## 11. Glossary

| Term | Definition |
|---|---|
| **Grphify** | Tool for extracting knowledge graphs from codebases, producing `graph.json`, community clusters, and Obsidian-compatible notes |
| **Obsidian Vault** | Collection of interconnected Markdown files serving as an active knowledge base |
| **`index.md`** | Central navigation page in the Obsidian vault describing the codebase structure |
| **`hot.md`** | Focused context page for the critical area under investigation (bug area) |
| **LangGraph** | Framework for building stateful, multi-actor applications with LLMs using explicit state machines |
| **Lost in the Middle** | Phenomenon where LLMs lose track of important information in the middle of long context windows |
| **Graph-Guided** | Approach where the agent first consults the knowledge graph and documentation before reading raw code |
| **Naive Baseline** | Approach where the agent reads raw source files without graph guidance |
| **God Node** | A code entity (class/function) with excessive responsibilities and connections |
| **Root Cause** | The fundamental origin of a bug, as opposed to its symptoms |

---

## 12. Revision History

| Version | Date | Change |
|---|---|---|
| 1.00 | 2026-06-19 | Initial PRD creation |
| 1.01 | 2026-06-19 | Add FR-7.4/7.5/7.6 (extension candidates), NFR-10 (per-step logging), C8/C9 (workflow and isolation constraints), slim D11, add §2.3 Evaluation Philosophy |
| 1.02 | 2026-06-21 | Add FR-6.4 Experimental Parity; refine FR-7.4 for typed pre/post structural comparison; update FR-7.5 and FR-7.6 as implemented; add FR-7.7 Multi-Signal Weakness Detection; add §5.8 FR-8.1–FR-8.4 Self-Review Service requirements. Traceability: [Spec §5.5–5.6], project engineering requirements supporting scientific validity. |
| 1.03 | 2026-06-21 | Correct FR-7.5 status from "Implemented" to "Partially Implemented" — core algorithm and SDK exposure exist (T7.07); run-scoped JSON/Markdown reporting remains pending (T6.05). Traceability: [TODO T6.05], [PRD-EXT §EXT-1].
| 1.04 | 2026-11-30 | Add FR-4.7 explicit termination outcomes, NFR-11 path confinement of agent reads and writes, NFR-12 bounded verification with process-group cleanup. Traceability: [PRD §5.4 FR-4.5, FR-4.6], [PRD §5.5 FR-5.2], ISO/IEC 25010 Security and Reliability. |
