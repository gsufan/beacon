[English](../en/manual-installation.md) | **Español**

# Instalación manual (sin Docker)

Todo se hace desde una consola; no hace falta Docker.

## Requisitos

- **Python 3.10, 3.11 o 3.12**; en Windows, 3.10 o 3.11 (recomendado 3.11, que es la versión que usan
  Docker y la CI). Python 3.13 o superior **no funciona todavía**: la
  dependencia `tree-sitter-languages` no publica paquetes para esas versiones y
  `pip install` falla con *"No matching distribution found"*. En Windows puedes
  tener varias versiones instaladas y elegir con `py -3.11`.
- [Node.js](https://nodejs.org/) 20+ (para compilar la UI web y correr sus tests)
- [Ollama](https://ollama.com/) instalado y corriendo (la app de escritorio lo
  deja corriendo en segundo plano; si no, `ollama serve` en otra consola)
- Git

## Con el paquete (sin clonar el repositorio)

Cada versión publicada en [Releases](https://github.com/gsufan/beacon/releases) incluye un paquete `.whl` con Beacon, la interfaz web y Beacon Hub: no hace falta clonar el repositorio ni tener Node. Si todavía no hay una versión publicada, usa la forma rápida de más abajo.

Necesitas Git, [Ollama](https://ollama.com) y [uv](https://docs.astral.sh/uv/getting-started/installation/), que usa Python 3.11 y lo descarga si hace falta. Copia el enlace del `.whl` desde Releases y reemplázalo en el primer comando:

```text
uv tool install --python 3.11 ENLACE_DEL_WHL
```

Los comandos siguientes son iguales en Windows, macOS y Linux. Si la terminal no encuentra `beacon`, ejecuta `uv tool update-shell` y abre otra.

```text
ollama pull qwen3-embedding:0.6b
ollama pull llama3:8b
beacon doctor
beacon serve
```

Si ya tienes Python 3.11, también puedes instalarlo con `pipx install --python 3.11 ENLACE_DEL_WHL`.

La configuración, los índices y la documentación quedan en la carpeta `.beacon` de tu usuario, fuera del entorno de Python; para usar otra carpeta, define `BEACON_HOME`. El paquete no usa los datos de una copia clonada del repositorio. Para llevarlos, usa `beacon backup` en la copia y `beacon restore` con el paquete recién instalado, antes de cualquier otro comando de Beacon (los proyectos que agregaste desde una carpeta deben seguir en la misma ruta). Al desinstalar con `uv tool uninstall beacon`, los datos se conservan.

El paquete es la edición de desarrollo, con la licencia no comercial.

## Forma rápida con el repositorio

Un solo script hace toda la preparación: entorno virtual, dependencias, `config/config.yaml` (copiado del ejemplo), interfaz web (si hay Node) y los dos modelos de Ollama (si hay Ollama).

**Windows (PowerShell):**

```powershell
git clone https://github.com/gsufan/beacon.git
cd beacon
python tools/install.py
.\beacon
```

```powershell
beacon doctor
```

**macOS y Linux:**

```bash
git clone https://github.com/gsufan/beacon.git
cd beacon
python3 tools/install.py
./beacon
```

```bash
beacon doctor
```

El instalador prepara el entorno, las dependencias, la interfaz web y los modelos. El lanzador abre una consola con el entorno activo: ejecuta ahí el último comando. Si tu Python predeterminado no es 3.10, 3.11 o 3.12, ejecuta el instalador con una de esas versiones (por ejemplo, `py -3.11` en Windows o `python3.11` en macOS y Linux). En Windows usa 3.10 o 3.11: con 3.12, una dependencia (`chroma-hnswlib`) necesita un compilador de C++.

El lanzador (`beacon.cmd` en Windows, `beacon` en Linux/macOS) está en la raíz del proyecto. Sin argumentos abre una consola con el entorno virtual ya activo, para usar `beacon ...` directamente; con argumentos ejecuta ese comando (por ejemplo `.\beacon doctor`). Nunca hace falta activar el entorno a mano.

En Debian y Ubuntu puede hacer falta antes `sudo apt install python3-venv`.

**Si tu Python es 3.13 o superior** (es el predeterminado en Debian 13 y en las versiones recientes de Ubuntu y Fedora, y los paquetes del sistema no ofrecen 3.12), instala [uv](https://docs.astral.sh/uv/) y deja que descargue un Python 3.12 sin tocar el sistema:

```bash
curl -LsSf https://astral.sh/uv/install.sh | sh    # luego abre una terminal nueva
uv run --no-project --python 3.12 tools/install.py
```

Si `npm` muestra un aviso `EBADENGINE` sobre `@testing-library/jest-dom`, es inofensivo: esa librería solo se usa en las pruebas y la interfaz se compila igual con Node 20. Si prefieres hacer cada paso tú, o el script falla, sigue el proceso largo de abajo.

## Paso a paso (Windows, PowerShell)

```powershell
# 1. Clonar y entrar al proyecto
git clone https://github.com/gsufan/beacon.git
cd beacon

# 2. Entorno virtual con Python 3.11 + dependencias del backend
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
pip install -e .

# 3. Modelos de Ollama (una sola vez, ~5,3 GB en total)
ollama pull qwen3-embedding:0.6b
ollama pull llama3:8b

# 4. Configuración base
Copy-Item config\config.example.yaml config\config.yaml
# (Opcional) tokens para repos privados clonados por URL
Copy-Item config\credentials.example.yaml config\credentials.yaml

# 5. Comprobar que todo está bien
beacon doctor

# 6. Registrar e indexar un repositorio
beacon add mi-proyecto --repo-path C:\ruta\al\repo    # o: --url https://github.com/usuario/repo.git
beacon sync mi-proyecto
beacon ask mi-proyecto "¿Qué hace este proyecto?"

# 7. (Opcional) Compilar y levantar la UI web
cd frontend
npm install
npm run build
cd ..
beacon serve        # http://127.0.0.1:8000 — dejar esta consola abierta
```

Notas para Windows:

- Si `Activate.ps1` da un error de *"la ejecución de scripts está
  deshabilitada"*, usa `cmd.exe` y activa con `.venv\Scripts\activate.bat`, o
  no actives el entorno y llama directamente a `.venv\Scripts\beacon.exe`.
- En `cmd.exe` se copia con `copy` en vez de `Copy-Item`.
- Ejecuta la CLI desde PowerShell, cmd o Windows Terminal, no desde Git Bash
  (ver la nota sobre terminales en [uso.md](uso.md)).

## Pasos (Linux / macOS)

> **Estado por plataforma.** Probado a mano en Windows 11 y en un Debian 13 limpio. En macOS (Apple Silicon) la integración continua ejecuta en cada cambio las pruebas del backend, las pruebas y la compilación de la interfaz, el instalador y el lanzador; los modelos no se pueden ejecutar allí (el CI no tiene GPU). Además, una persona externa lo instaló en un Mac con chip M4 y 24 GB de memoria, importó un proyecto ya indexado, lo consultó con los modelos locales y lo sincronizó. En ese equipo no se evaluaron Docker, Beacon Hub ni la edición comercial.

```bash
git clone https://github.com/gsufan/beacon.git && cd beacon
python3.11 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
pip install -e .
ollama pull qwen3-embedding:0.6b && ollama pull llama3:8b
cp config/config.example.yaml config/config.yaml
beacon doctor
beacon add mi-proyecto --repo-path ../mi-proyecto
beacon sync mi-proyecto
cd frontend && npm install && npm run build && cd ..   # opcional: UI web
beacon serve
```

Si levantas `beacon serve` sin haber compilado la UI, la API funciona igual y
la raíz (`http://127.0.0.1:8000`) muestra cómo compilarla.

**Usarlo solo o compartirlo con un equipo, sin Docker.** Por defecto
`beacon serve` escucha solo en `127.0.0.1`, es decir, para quien lo corre. Para
que otras personas de la red local lo usen desde su navegador, levántalo con
`beacon serve --host 0.0.0.0` (y activa `BEACON_API_KEY`, ver [seguridad.md](seguridad.md), porque
con la API abierta cualquiera en la red puede usarla). Los comandos de la CLI
(`beacon ask`, `sync`, `docs`) no necesitan el servidor y funcionan en un solo
equipo; el watcher automático sí requiere `beacon serve`.

## Usar `beacon` desde cualquier carpeta

El comando `beacon` es un ejecutable que se crea dentro del entorno virtual (`.venv\Scripts\beacon.exe` en Windows, `.venv/bin/beacon` en Linux y macOS) al hacer `pip install -e .`. Para usarlo desde cualquier carpeta sin activar el entorno, hay que agregar **esa carpeta del entorno** al `PATH`, no la raíz del proyecto (que no contiene ningún ejecutable).

```powershell
# Windows, solo para la consola actual
$env:Path = "C:\ruta\a\beacon\.venv\Scripts;" + $env:Path

# Para dejarlo permanente: Configuración de Windows > Variables de entorno > Path > Nuevo
```

```bash
# Linux / macOS (agregar a ~/.bashrc o ~/.zshrc para dejarlo permanente)
export PATH="/ruta/a/beacon/.venv/bin:$PATH"
```

Después, `beacon projects` o `beacon ask <id> "pregunta"` funcionan desde cualquier carpeta. Hay que tener presente:

- **La configuración y los datos siguen siendo los del proyecto.** `beacon` busca `config/config.yaml` y `data/` junto al código, no en la carpeta donde se ejecuta, así que siempre usa los mismos proyectos registrados e índices. Los dos archivos de configuración se pueden cambiar con las variables de entorno `DEUDA_TECNICA_CONFIG` y `DEUDA_TECNICA_CREDENTIALS`; la carpeta `data/` no tiene variable equivalente.
- **Las rutas relativas de `repo_path` se interpretan desde la carpeta donde se ejecuta el comando**, no desde la del proyecto. Un proyecto registrado con `../requests-main` solo se encuentra si el comando se ejecuta desde la carpeta del proyecto (o desde una equivalente). Para usar `beacon` desde cualquier carpeta hay que registrar los repositorios con rutas absolutas (`beacon add <id> --repo-path C:
utal
epo`, o editando `repo_path` con `beacon edit <id> --repo-path ...`).
- **`pipx install .` no está soportado por ahora.** `pyproject.toml` no declara las dependencias (están en `requirements.txt`), así que una instalación no editable queda sin ellas y `beacon` falla al arrancar con `ModuleNotFoundError`.
