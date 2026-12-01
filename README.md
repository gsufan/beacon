**English** | [Español](README.es.md)

# Beacon

[![Tests](https://github.com/gsufan/beacon/actions/workflows/tests.yml/badge.svg)](https://github.com/gsufan/beacon/actions/workflows/tests.yml)

A **developer support center**: it helps each member of a team understand, document and work on code they do not fully know, using RAG (retrieval-augmented generation) on language models that run on the organization's own machine or server, so the code is never sent to external services. Answers cite the file and lines they come from, so they can be verified. In team mode, each person signs in with a role per project, works on their GitHub or Jira issues and asks Beacon where to start, what to test and whom to ask.

Degree project — INACAP, 2026. Demo site, with plans and the user manual (in Spanish): https://gsufan.github.io/beacon/

## What it does

**Understanding the code**

1. Indexes a repository with a **polyglot, AST-based chunker** (tree-sitter) that understands the real structure of functions, classes and methods in 10 languages: Python (`.py`), JavaScript (`.js`, `.jsx`), TypeScript (`.ts`, `.tsx`), Java (`.java`), Go (`.go`), C# (`.cs`), C (`.c`, `.h`), C++ (`.cpp`, `.cc`, `.hpp`), Rust (`.rs`) and PHP (`.php`). Files in other languages are not indexed.
2. Generates local embeddings (Ollama + `qwen3-embedding:0.6b`, multilingual) and stores them in **ChromaDB**.
3. Answers questions through a RAG engine with **call-graph expansion** (if the cited code calls another indexed function, it is added to the context) and explicit rules against made-up answers: if the code does not hold the answer, it says so.
4. Generates one `.md` documentation file per source file, incrementally, plus a summary per folder and for the project. The tech lead can verify or correct each document and each answer.

**Working on the team's tasks**

5. **My work**: each person's GitHub or Jira issues, with "Where do I start?" (files and functions worth reading), an implementation plan and "What to test?" (regression tests, new cases and gaps).
6. **Debug**: "Paste your error" explains a traceback against the indexed code; "Why is it like this?" rebuilds a function's history from `git blame` and its issues; "Before the PR" (also `beacon review`) lists changed functions, dependents, missing tests, suggested reviewers and a draft description.
7. **First steps** and **Overview**: what to read first when joining a project, a glossary, and who knows each module and its bus factor from the git history.
8. **Plain-language** answers for support, product and management, and notices and shared answers in **Slack**.
9. Available through the **web interface**, the **CLI**, the **REST API** and as an **MCP** server (`beacon mcp`) to use Beacon from VS Code, Claude Code or any compatible client.

## Two parts: Beacon Local and Beacon Hub

| | Beacon Local | Beacon Hub |
|---|---|---|
| Where it runs | On a server of the organization (Docker Compose, ideally with an 8 GB GPU) | In the cloud, operated by the company that sells Beacon |
| What it does | Indexing, answers, documentation and all the tools above | Accounts, roles per project, license with a 30-day trial, installations, audit trail, tech-lead signatures, GitHub, Jira and Slack, public site and customer portal |
| What it stores | The code, the index, the documentation and the questions | Metadata only: people, roles, licenses and a log of actions with no text or code |

Without a Hub, Beacon Local works on its own (standalone mode). With a Hub, the Hub serves at its own address the public site (sign-up with a trial or a plan, simulated payment) and the **customer portal** (`/portal.html`), where the administrator sees the license, the plan, the installations with their last contact and the activity Beacon Local reports. See [team mode](docs/en/team-mode.md).

## Ways to use it

- **One person:** local installation from the repository. Run `python tools/install.py` for a one-step setup, then use the `beacon` launcher; the [manual installation guide](docs/en/manual-installation.md) has the step-by-step process.
- **A team, without accounts:** one server running Docker Compose with a shared index, accessed from the browser, the console or the REST API; described below.
- **A team with roles (team mode):** Beacon Local connected to Beacon Hub, with `docker compose -f docker-compose.yml -f docker-compose.equipo.yml up -d --build`. Beacon is at http://localhost:8000 and the Hub's site and portal at http://localhost:8100.
- **Commercial edition:** the one customers receive, with the code compiled (Nuitka), which only serves when registered with the Hub and with a valid license: `docker compose -f docker-compose.yml -f docker-compose.comercial.yml up -d --build`. See [license and terms](docs/en/license-and-terms.md).

## Quick start with Docker (recommended)

Starts Beacon **and** Ollama in containers, with no need to install Python or Node on your machine.

```bash
git clone https://github.com/gsufan/beacon.git
cd beacon
cp config/config.example.yaml config/config.yaml
```

Edit `config/config.yaml`: keep `host: http://ollama:11434` (the name `ollama` is resolved by the internal Docker Compose network — do not use `localhost` there) and add the repository or repositories you want to index.

```bash
docker compose up -d --build

# first time only: download the models inside the Ollama container
docker compose exec ollama ollama pull qwen3-embedding:0.6b
docker compose exec ollama ollama pull llama3:8b

# index a project
docker compose exec beacon beacon sync <project_id>
docker compose exec beacon beacon docs <project_id>
```

The UI is served at `http://localhost:8000`. `./config` and `./data` are
mounted from your machine, so settings and indexes persist across container
restarts.

More details (GPU on Windows, local paths, healthcheck) in [docs/en/docker.md](docs/en/docker.md).

## Take part in the study (study mode)

If you were invited to try Beacon for the evaluation study, you need Python 3.10, 3.11 or 3.12 (3.10 or 3.11 on Windows; 3.13 or later does not work yet), Git, Node 20+ and [Ollama](https://ollama.com) with the models installed. If your system only has Python 3.13 or later (for example Debian 13), see the [manual installation](docs/en/manual-installation.md) for a one-command fix with `uv`.

**Windows (PowerShell):**

```powershell
git clone https://github.com/gsufan/beacon.git
cd beacon
python tools/install.py
.\beacon
```

```powershell
beacon study
```

**macOS and Linux:**

```bash
git clone https://github.com/gsufan/beacon.git
cd beacon
python3 tools/install.py
./beacon
```

```bash
beacon study
```

The installer sets up the environment, the dependencies, the web interface and the models. The launcher opens a console with the environment active: run the last command there.

The assistant opens in the browser and guides you: you accept participation, choose whether or not to share your machine's details, paste the address of a public repository, ask at least 3 questions rating each answer, and review the result. When you finish, `beacon-estudio-resultados-<id>.json` is left in the project folder (without code, paths or your name); send it with the "Send my results" button (when available) or through the channel given in the invitation. Details in [docs/en/study-mode.md](docs/en/study-mode.md).

## Documentation

| Document | Contents |
|---|---|
| [Manual installation](docs/en/manual-installation.md) | Without Docker, on Windows and Linux/macOS (on macOS, automated tests and one session on an M4 Mac); how to share it with a team |
| [Team mode](docs/en/team-mode.md) | Beacon Hub: accounts, roles per project, license and trial, installations, audit trail, GitHub, Jira and Slack, site and customer portal |
| [Usage](docs/en/usage.md) | CLI, web interface, automatic sync, exporting and importing projects |
| [Docker](docs/en/docker.md) | Details and special cases of the container deployment |
| [Measured quality](docs/en/measured-quality.md) | Results for search, answers and load tests |
| [License and terms](docs/en/license-and-terms.md) | License, how the product is protected and the subscription terms |
| [Security](docs/en/security.md) | Known limitations and the API key |
| [Study mode](docs/en/study-mode.md) | Taking part in the study and analysing the results received |
| [Model servers](docs/en/model-servers.md) | Ollama (default, recommended) and optional alternatives: LM Studio, llama.cpp, vLLM |
| [Development](docs/en/development.md) | Code structure, frontend and tests |

The documentation is also available in Spanish under [docs/es/](docs/es/).

## Results at a glance

On `psf/requests` (30 questions), the fragment that answers the question appears among the top five results in 93 % of cases. With 2,000 files, a full index takes 5.2 minutes and search has a p95 of 32 ms (not counting the language model). The question sets are small: they are useful for comparing configurations, not as a general guarantee. Details in [Measured quality](docs/en/measured-quality.md).

## License

Source-available, noncommercial — see [LICENSE](LICENSE). Beacon may be downloaded, used, studied and modified free of charge for academic, educational, research or personal purposes. Commercial use requires a subscription or written permission from the authors. Versions published before November 27, 2026 remain under the MIT License.
