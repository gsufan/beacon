[Español](../es/docker.md) | **English**

# Docker: details and special cases

Complements the quick start in the [README](../../README.md).

| Case | What to do |
|---|---|
| **Project in a local folder** | Mount that folder as a volume in `docker-compose.yml`. With **"Clone from URL"** this is not needed |
| **No GPU** | Ollama uses the CPU: it works, but more slowly |
| **NVIDIA GPU** | Enable the configuration that is commented out in `docker-compose.yml` |
| **Startup** | Beacon waits for Ollama to be ready (`depends_on: condition: service_healthy`), so the first query does not fail |

**Docker Desktop on a Windows laptop with an 8 GB GPU** (tested on
1 Oct 2026 with an RTX 5070 Laptop): everything works —containers, GPU inside
the container, cloning, indexing and queries—, but inside Docker Ollama sees
only about 6.4 GB of free VRAM (Windows uses the rest). llama3:8b and
qwen3-embedding do not fit together, Ollama swaps them and each reload takes
about a minute and a half: a query made while the documentation was being
generated took 571 s. In that case it is better to use the Ollama installed on
Windows from the container, which sees the whole GPU: with that setup the same
query took 13.6 s (the first one, including the model load) and the next one
6.2 s. It is enough to change in `config/config.yaml`:

```yaml
ai_provider:
  host: http://host.docker.internal:11434
```

and start only the Beacon service, without the Ollama container
(`docker compose up -d --build --no-deps beacon`), or use the installation
without Docker. On a dedicated Linux server, where the GPU is not also used by
the desktop, the full compose file works without this adjustment.

Repeated on 26 Nov 2026 with the final version, in this second setup (Beacon in Docker and Ollama on
Windows): image built from a clean clone in 1.5 minutes, `beacon doctor` all green, psf/requests cloned by
URL and indexed in 26 s (738 fragments), and answers with sources in about 4 s, including the refusal of a
question with no answer in the code.
