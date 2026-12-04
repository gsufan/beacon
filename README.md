<div align="center">

<img src="site/icon.svg" alt="" width="112">

# Beacon

### The developer support center

**Understand, document and work on code you don't know, with local AI models.**

[![Tests](https://github.com/gsufan/beacon/actions/workflows/tests.yml/badge.svg)](https://github.com/gsufan/beacon/actions/workflows/tests.yml)
[![Package](https://github.com/gsufan/beacon/actions/workflows/package.yml/badge.svg)](https://github.com/gsufan/beacon/actions/workflows/package.yml)
[![Release](https://img.shields.io/github/v/release/gsufan/beacon?label=release&color=6d3bea)](https://github.com/gsufan/beacon/releases/latest)
![Python](https://img.shields.io/badge/Python-3.10%20to%203.12-3776ab?logo=python&logoColor=white)
[![License](https://img.shields.io/badge/license-noncommercial-d6336c)](LICENSE)

**English** · [Español](README.es.md)

[🌐 Website (Spanish)](https://gsufan.github.io/beacon/) · [🚀 Installation](#-installation) · [📚 Documentation](#-documentation) · [📖 Manual (PDF, Spanish)](https://gsufan.github.io/beacon/Beacon_Manual_de_Usuario.pdf)

<img src="site/img/chat.jpg" alt="Beacon chat: an answer about the code, with the files and lines used as sources" width="850">

<sub>The interface is available in English and Spanish.</sub>

</div>

---

## ✨ What you can do

| | |
|---|---|
| 💬 **Ask the code** | Answers with the file and lines they come from. If the answer is not in the code, the rules tell Beacon to say so instead of making it up |
| 📝 **Document it** | One document per file, updated when the code changes, plus a project overview. The tech lead can correct and verify them |
| 🎯 **Start a task** | Your GitHub or Jira issues, with "Where do I start?", an implementation plan and "What to test?" |
| 🐞 **Debug** | "Paste your error" explains a stack trace, and "Why is it like this?" tells the history of a piece of code |
| 🔍 **Review before the PR** | What depends on your change, which tests are missing, who can review it and a draft description |
| 🧭 **Get to know a project** | What to read first, a glossary, who knows each module and its bus factor |
| 🧠 **Keep what the team knows** | Verified answers and team decisions are offered to whoever asks something similar and the AI receives them as context; if the cited code changes, they go back to review |
| 👥 **Work as a team** | Role tags per project, a sprint board from Jira or GitHub, plain-language answers for people who do not program and Slack notices |

Use it from the **web**, the **console**, the **REST API** or your **editor** (MCP: VS Code, Claude Code and others).

**Languages it indexes:** Python · JavaScript · TypeScript · Java · Go · C# · C · C++ · Rust · PHP

<details>
<summary>📸 <b>See more screenshots (in Spanish)</b></summary>
<br>

| My work: where to start an issue | Before the PR: impact and draft |
|---|---|
| <img src="site/img/mi-trabajo.jpg" alt="My work, with an issue and the files worth reading" width="420"> | <img src="site/img/antes-del-pr.jpg" alt="Before the PR, with the changed functions, tests and reviewers" width="420"> |

</details>

---

## 🚀 Installation

| I want to… | Option |
|---|---|
| 👤 Use it on my machine | [📦 Package](#-package) |
| 🖥️ Share it on a server, without accounts | [🐳 Docker](#-docker) |
| 👥 Use it with accounts and roles | [🤝 Team mode](docs/en/team-mode.md#getting-started) |
| 🛠️ Modify the code | [💻 From the repository](docs/en/manual-installation.md#quick-way-with-the-repository) |

> [!TIP]
> A GPU with **8 GB** of video memory is recommended. It also works without a GPU, but more slowly. The models take about 5.3 GB.

### 📦 Package

You need [Git](https://git-scm.com/downloads), [Ollama](https://ollama.com) running and [uv](https://docs.astral.sh/uv/getting-started/installation/), which uses Python 3.11 and downloads it if needed. You do not need to clone this repository or install Node. The commands are the same on Windows, macOS and Linux.

**1.** Install Beacon and download the models:

```text
uv tool install --python 3.11 https://github.com/gsufan/beacon/releases/download/v0.3.9/beacon-0.3.9-py3-none-any.whl
ollama pull qwen3-embedding:0.6b
ollama pull llama3:8b
beacon doctor
```

**2.** Add a project and start Beacon:

```text
beacon add my-project --url https://github.com/user/repository.git
beacon sync my-project --docs
beacon serve
```

**3.** Open **http://127.0.0.1:8000** and ask. 🎉

If the terminal does not find `beacon`, run `uv tool update-shell` and open another one. To use a folder on your machine, replace `--url …` with `--repo-path PATH`. [More options and troubleshooting →](docs/en/manual-installation.md)

### 🐳 Docker

Starts Beacon and Ollama on a server, without installing Python or Node.

```bash
git clone https://github.com/gsufan/beacon.git
cd beacon
cp config/config.example.yaml config/config.yaml
```

In `config/config.yaml`, **change** `host` to `http://ollama:11434` and run:

```bash
docker compose up -d --build
docker compose exec ollama ollama pull qwen3-embedding:0.6b
docker compose exec ollama ollama pull llama3:8b
docker compose exec beacon beacon add my-project --url https://github.com/user/repository.git
docker compose exec beacon beacon sync my-project --docs
```

Open **http://localhost:8000**. Settings and data are kept in `config/` and `data/`.

> [!IMPORTANT]
> If other people on your network can reach the server, [enable the API key](docs/en/security.md). On a Windows laptop with 8 GB of video memory, it is better to [use the Ollama installed on Windows](docs/en/docker.md).

---

## 🏗️ How it works

```mermaid
flowchart LR
    R[📁 Repository] --> C[🌳 tree-sitter<br/>functions, classes and methods]
    C --> E[🔢 Local embeddings<br/>qwen3-embedding]
    E --> V[(🗄️ ChromaDB)]
    Q([💬 Question]) --> B[🔎 Hybrid search<br/>and call graph]
    V --> B
    B --> L[🧠 Local model<br/>llama3:8b]
    L --> A([✅ Answer<br/>with sources])
```

Beacon has two parts. **Beacon Local works on its own**; the Hub is added to work as a team.

| | 🏠 Beacon Local | ☁️ Beacon Hub |
|---|---|---|
| **Where** | On your machine or on a server of the organization | In the cloud, run by whoever sells Beacon |
| **What it does** | Indexes, answers questions about and documents the code | Accounts, roles, licenses, audit trail, GitHub, Jira, Slack and customer portal |
| **What it stores** | The code, the index and the documentation | Metadata: people, roles, licenses and actions, without the code or the questions; also the integration tokens |

> [!NOTE]
> 🔒 **The code is analyzed with local models**, without an external AI. Metadata, issue data and the text someone chooses to share in Slack or in an issue, which could include code, go through the Hub. An editor connected through MCP can send the answers to its own model. [More details →](docs/en/team-mode.md)

---

## 📊 Results

| Measurement | Result |
|---|---|
| 🔎 The right fragment is among the top 5 | **93%** on psf/requests · **95%** on Online Boutique |
| ⏱️ Response time on a held-out repository (p90) | **5.2 s** and **5.1 s** in two runs |
| ✍️ Correct content on that repository | **50%**, compared with 83% on psf/requests, used to tune Beacon (37.5% had both correct content and a correct citation) |
| 📦 Indexing 2,000 files | **5.2 min** |

These are small question sets, measured with an 8 GB GPU: they are useful for comparing configurations, not as a guarantee. **Answers can contain errors, so check their sources.** [Method and all results →](docs/en/measured-quality.md)

---

## 📚 Documentation

| Getting started | For the team | Going deeper |
|---|---|---|
| 💻 [Installation](docs/en/manual-installation.md) | 👥 [Team mode](docs/en/team-mode.md) | 📊 [Measured quality](docs/en/measured-quality.md) |
| 📘 [Usage](docs/en/usage.md) | 🔐 [Security](docs/en/security.md) | 🧠 [Model servers](docs/en/model-servers.md) |
| 🐳 [Docker](docs/en/docker.md) | ⚖️ [License and terms](docs/en/license-and-terms.md) | 🛠️ [Development](docs/en/development.md) |

🧪 **Were you invited to the study?** Follow the [study mode guide](docs/en/study-mode.md).

---

## ⚖️ License

Source-available for **noncommercial use**: you can download, use, study and modify it free of charge for academic, educational, research, personal or evaluation purposes. Commercial use requires a subscription or written permission from the authors. Versions published before November 27, 2026 remain under the MIT License. [Read the license →](LICENSE)

<div align="center">

---

Made with 💜 in Chile by **Gabriel Sufán** and **Tomás Villablanca**

🎓 Degree project · INACAP · 2026

</div>
