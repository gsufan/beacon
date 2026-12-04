<div align="center">

<img src="site/icon.svg" alt="" width="112">

# Beacon

### El centro de apoyo del desarrollador

**Entiende, documenta y trabaja sobre código que no conoces, con modelos de IA locales.**

[![Tests](https://github.com/gsufan/beacon/actions/workflows/tests.yml/badge.svg)](https://github.com/gsufan/beacon/actions/workflows/tests.yml)
[![Paquete](https://github.com/gsufan/beacon/actions/workflows/package.yml/badge.svg)](https://github.com/gsufan/beacon/actions/workflows/package.yml)
[![Versión](https://img.shields.io/github/v/release/gsufan/beacon?label=versi%C3%B3n&color=6d3bea)](https://github.com/gsufan/beacon/releases/latest)
![Python](https://img.shields.io/badge/Python-3.10%20a%203.12-3776ab?logo=python&logoColor=white)
[![Licencia](https://img.shields.io/badge/licencia-no%20comercial-d6336c)](LICENSE)

[English](README.md) · **Español**

[🌐 Sitio](https://gsufan.github.io/beacon/) · [🚀 Instalación](#-instalación) · [📚 Documentación](#-documentación) · [📖 Manual (PDF)](https://gsufan.github.io/beacon/Beacon_Manual_de_Usuario.pdf)

<img src="site/img/chat.jpg" alt="Chat de Beacon: una respuesta sobre el código, con los archivos y las líneas que usó como fuente" width="850">

</div>

---

## ✨ Qué puedes hacer

| | |
|---|---|
| 💬 **Preguntar al código** | Respuestas con el archivo y las líneas de donde salen. Si la respuesta no está en el código, las reglas le piden a Beacon decirlo en vez de inventarla |
| 📝 **Documentarlo** | Un documento por archivo, que se actualiza cuando cambia el código, y un resumen del proyecto. El líder técnico puede corregirlos y verificarlos |
| 🎯 **Empezar una tarea** | Tus issues de GitHub o Jira, con «¿Por dónde empiezo?», un plan de implementación y «¿Qué probar?» |
| 🐞 **Depurar** | «Pega tu error» explica una traza, y «¿Por qué está así?» cuenta la historia de un fragmento |
| 🔍 **Revisar antes del PR** | Qué depende de tu cambio, qué pruebas faltan, quién puede revisarlo y un borrador de la descripción |
| 🧭 **Conocer un proyecto** | Qué leer primero, un glosario, quién conoce cada módulo y su factor bus |
| 🧠 **Guardar lo que el equipo sabe** | Las respuestas verificadas y las decisiones del equipo se ofrecen a quien pregunta algo parecido y la IA las recibe como contexto; si cambia el código citado, vuelven a revisión |
| 👥 **Trabajar en equipo** | Etiquetas de rol por proyecto, tablero del sprint desde Jira o GitHub, respuestas en lenguaje simple para quienes no programan y avisos en Slack |

Puedes usarlo desde la **web**, la **consola**, la **API REST** o tu **editor** (MCP: VS Code, Claude Code y otros).

**Lenguajes que indexa:** Python · JavaScript · TypeScript · Java · Go · C# · C · C++ · Rust · PHP

<details>
<summary>📸 <b>Ver más capturas</b></summary>
<br>

| Mi trabajo: por dónde empezar una issue | Antes del PR: impacto y borrador |
|---|---|
| <img src="site/img/mi-trabajo.jpg" alt="Mi trabajo, con una issue y los archivos que conviene leer" width="420"> | <img src="site/img/antes-del-pr.jpg" alt="Antes del PR, con las funciones cambiadas, las pruebas y los revisores" width="420"> |

</details>

---

## 🚀 Instalación

| Quiero… | Opción |
|---|---|
| 👤 Usarlo en mi equipo | [📦 Paquete](#-paquete) |
| 🖥️ Compartirlo en un servidor, sin cuentas | [🐳 Docker](#-docker) |
| 👥 Usarlo con cuentas y roles | [🤝 Modo equipo](docs/es/modo-equipo.md#puesta-en-marcha) |
| 🛠️ Modificar el código | [💻 Desde el repositorio](docs/es/instalacion-manual.md#forma-rápida-con-el-repositorio) |

> [!TIP]
> Se recomienda una GPU con **8 GB** de memoria de video. Sin GPU también funciona, pero más lento. Los modelos ocupan unos 5,3 GB.

### 📦 Paquete

Necesitas [Git](https://git-scm.com/downloads), [Ollama](https://ollama.com) abierto y [uv](https://docs.astral.sh/uv/getting-started/installation/), que usa Python 3.11 y lo descarga si hace falta. No necesitas clonar este repositorio ni instalar Node. Los comandos son iguales en Windows, macOS y Linux.

**1.** Instala Beacon y descarga los modelos:

```text
uv tool install --python 3.11 https://github.com/gsufan/beacon/releases/download/v0.3.8/beacon-0.3.8-py3-none-any.whl
ollama pull qwen3-embedding:0.6b
ollama pull llama3:8b
beacon doctor
```

**2.** Agrega un proyecto y abre Beacon:

```text
beacon add mi-proyecto --url https://github.com/usuario/repositorio.git
beacon sync mi-proyecto --docs
beacon serve
```

**3.** Abre **http://127.0.0.1:8000** y pregunta. 🎉

Si la terminal no encuentra `beacon`, ejecuta `uv tool update-shell` y abre otra. Para usar una carpeta de tu equipo, cambia `--url …` por `--repo-path RUTA`. [Más opciones y solución de problemas →](docs/es/instalacion-manual.md)

### 🐳 Docker

Levanta Beacon y Ollama en un servidor, sin instalar Python ni Node.

```bash
git clone https://github.com/gsufan/beacon.git
cd beacon
cp config/config.example.yaml config/config.yaml
```

En `config/config.yaml`, **cambia** `host` por `http://ollama:11434` y ejecuta:

```bash
docker compose up -d --build
docker compose exec ollama ollama pull qwen3-embedding:0.6b
docker compose exec ollama ollama pull llama3:8b
docker compose exec beacon beacon add mi-proyecto --url https://github.com/usuario/repositorio.git
docker compose exec beacon beacon sync mi-proyecto --docs
```

Abre **http://localhost:8000**. La configuración y los datos se conservan en `config/` y `data/`.

> [!IMPORTANT]
> Si otras personas de tu red pueden acceder al servidor, [activa la clave de API](docs/es/seguridad.md). En un notebook con Windows y 8 GB de memoria de video, conviene [usar el Ollama de Windows](docs/es/docker.md).

---

## 🏗️ Cómo funciona

```mermaid
flowchart LR
    R[📁 Repositorio] --> C[🌳 tree-sitter<br/>funciones, clases y métodos]
    C --> E[🔢 Embeddings locales<br/>qwen3-embedding]
    E --> V[(🗄️ ChromaDB)]
    Q([💬 Pregunta]) --> B[🔎 Búsqueda híbrida<br/>y grafo de llamadas]
    V --> B
    B --> L[🧠 Modelo local<br/>llama3:8b]
    L --> A([✅ Respuesta<br/>con fuentes])
```

Beacon tiene dos partes. **Beacon Local funciona por sí solo**; el Hub se agrega para trabajar en equipo.

| | 🏠 Beacon Local | ☁️ Beacon Hub |
|---|---|---|
| **Dónde** | En tu equipo o en un servidor de la organización | En la nube, a cargo de quien comercializa Beacon |
| **Qué hace** | Indexa, responde y documenta el código | Cuentas, roles, licencias, auditoría, GitHub, Jira, Slack y portal de clientes |
| **Qué guarda** | El código, el índice y la documentación | Metadatos: personas, roles, licencias y acciones, sin el código ni las preguntas; también los tokens de las integraciones |

> [!NOTE]
> 🔒 **El código se analiza con modelos locales**, sin una IA externa. Por el Hub pasan metadatos, datos de las issues y el texto que alguien decide compartir en Slack o en una issue, que podría incluir código. Un editor conectado por MCP puede enviar las respuestas a su propio modelo. [Más detalles →](docs/es/modo-equipo.md)

---

## 📊 Resultados

| Medición | Resultado |
|---|---|
| 🔎 El fragmento correcto está entre los 5 primeros | **93 %** en psf/requests · **95 %** en Online Boutique |
| ⏱️ Tiempo de respuesta en un repositorio reservado (p90) | **5,2 s** y **5,1 s** en dos corridas |
| ✍️ Contenido correcto en ese repositorio | **50 %**, frente a 83 % en psf/requests, usado para ajustar Beacon (el 37,5 % tuvo el contenido y la cita correctos) |
| 📦 Indexar 2.000 archivos | **5,2 min** |

Son conjuntos de preguntas pequeños, medidos con una GPU de 8 GB: sirven para comparar configuraciones, no como garantía. **Las respuestas pueden tener errores, así que conviene revisar sus fuentes.** [Método y todos los resultados →](docs/es/calidad-medida.md)

---

## 📚 Documentación

| Para empezar | Para el equipo | Para profundizar |
|---|---|---|
| 💻 [Instalación](docs/es/instalacion-manual.md) | 👥 [Modo equipo](docs/es/modo-equipo.md) | 📊 [Calidad medida](docs/es/calidad-medida.md) |
| 📘 [Uso](docs/es/uso.md) | 🔐 [Seguridad](docs/es/seguridad.md) | 🧠 [Servidores de modelos](docs/es/servidores-de-modelos.md) |
| 🐳 [Docker](docs/es/docker.md) | ⚖️ [Licencia y términos](docs/es/licencia-y-terminos.md) | 🛠️ [Desarrollo](docs/es/desarrollo.md) |

🧪 **¿Te invitaron al estudio?** Sigue la [guía del modo estudio](docs/es/estudio.md).

---

## ⚖️ Licencia

Código disponible para **uso no comercial**: puedes descargarlo, usarlo, estudiarlo y modificarlo gratis con fines académicos, educativos, de investigación, personales o de evaluación. El uso comercial requiere una suscripción o un permiso escrito de los autores. Las versiones anteriores al 27 de noviembre de 2026 conservan la licencia MIT. [Ver la licencia →](LICENSE)

<div align="center">

---

Hecho con 💜 en Chile por **Gabriel Sufán** y **Tomás Villablanca**

🎓 Proyecto de título · INACAP · 2026

</div>
