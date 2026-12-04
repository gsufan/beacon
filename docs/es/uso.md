[English](../en/usage.md) | **Español**

# Uso

**En esta guía:** [consola](#cli) · [editor (MCP)](#beacon-en-el-editor-mcp) · [preguntas abiertas](#preguntas-abiertas-sobre-todo-el-repositorio) · [espacio en disco](#espacio-en-disco) · [interfaz web](#interfaz-web) · [cambiar el modelo](#cambiar-el-modelo-de-lenguaje-y-su-ventana-de-contexto) · [sincronización automática](#watcher-automático-cuándo-corre) · [prioridad de las consultas](#prioridad-de-las-consultas-sobre-la-documentación) · [monitoreo](#monitoreo-del-servidor-de-modelos) · [respaldo](#respaldo-completo-y-reversión-de-una-actualización) · [exportar e importar](#exportarimportar-proyectos)

## CLI

```bash
beacon doctor                        # verifica Ollama, modelos, repos configurados
beacon projects                      # lista proyectos registrados

# --- gestión de proyectos (CRUD) ---
beacon add <id> --repo-path <ruta>   # registra un repo local ya clonado
beacon add <id> --url <repo_url>     # o clona uno remoto y lo registra
beacon add <id> --url <repo_url> --private   # repo privado: pide un token (no se muestra al escribirlo)
beacon edit <id> --name "..."        # edita nombre y/o repo_path de un proyecto ya registrado
beacon edit <id> --repo-path <ruta>
beacon edit <id> --auto-watch        # activa el watcher automático (--no-auto-watch lo desactiva)
beacon remove <id>                   # desregistra un proyecto (config.yaml)
beacon remove <id> --purge-data      # además borra data/<id>/ (índice + docs) del disco

# --- indexado y consultas ---
beacon sync <project_id>             # indexa/reindexa incrementalmente (en repos clonados por URL, antes hace git pull)
beacon sync <project_id> --docs      # además actualiza la documentación (igual que el botón "Sincronizar" de la UI)
beacon sync <project_id> --full      # rehace el índice completo (ej. tras actualizar Beacon)
beacon docs <project_id>             # genera documentación .md (requiere 'sync' al día)
beacon docs <project_id> --full      # regenera toda la documentación
beacon ask <project_id> "pregunta"   # consulta el RAG desde la terminal
beacon review [<project_id>]         # revisa los cambios locales antes de abrir el pull request
beacon mcp [--project <project_id>]  # servidor MCP para el editor o un agente de código (ver abajo)
beacon export <project_id>           # empaqueta el índice+docs en un .zip portable
beacon import <archivo.zip> --repo-path <ruta>   # registra un proyecto desde un .zip exportado
beacon serve                         # levanta la API + UI en http://127.0.0.1:8000
```

> **En Windows, usa PowerShell, cmd o Windows Terminal.** En Git Bash, algunos comandos (como `beacon doctor`) pueden fallar
> al mostrar colores, porque `rich` necesita una consola de Windows.

**Idioma de la consola**: la ayuda y los mensajes salen en español si el sistema operativo está en español (cualquier variante) y en inglés en cualquier otro caso. Para forzar uno, define `BEACON_LANG=es` o `BEACON_LANG=en`. Los nombres de los comandos y de las opciones son siempre en inglés.

## Beacon en el editor (MCP)

`beacon mcp` expone Beacon como servidor MCP (Model Context Protocol) por la entrada y salida estándar, para que un
editor o un agente de código lo use sin abrir la interfaz web. Ofrece cinco herramientas: `beacon_ask` (preguntar al
código, con sus fuentes), `beacon_explain_error` (explicar una traza), `beacon_why` (por qué un fragmento está así),
`beacon_impact` (qué depende de unas funciones) y `beacon_review` (revisión antes del pull request). Corre en la
instalación de cada persona, con el mismo índice y el mismo servidor de modelos; no necesita `beacon serve`.

Con Claude Code:

```powershell
claude mcp add beacon -- beacon mcp --project mi-proyecto
```

En VS Code (`.vscode/mcp.json`) u otro cliente que use el mismo formato:

```json
{ "servers": { "beacon": { "type": "stdio", "command": "beacon", "args": ["mcp", "--project", "mi-proyecto"] } } }
```

Sin `--project`, cada herramienta acepta el argumento `project`; si hay un solo proyecto registrado, se usa ese.
`--lang en` pide las respuestas en inglés.

## Preguntas abiertas sobre todo el repositorio

Preguntas como «¿qué hace este proyecto?» o «¿cómo está organizado?» no se parecen a ningún trozo de código, así que la búsqueda por similitud no puede responderlas. Cuando hay documentación, Beacon construye a partir de ella un **resumen del repositorio** (`OVERVIEW.md`): un resumen por carpeta, armado de abajo hacia arriba a partir del propósito de cada archivo, y un resumen del proyecto. Se actualiza junto con la documentación (`beacon docs`, `beacon sync --docs`) y solo se vuelven a resumir las carpetas cuyo contenido cambió. Las preguntas abiertas se responden con el resumen más unos pocos fragmentos de código, y el resumen aparece como un grupo propio en las fuentes. Sin documentación, se responden como cualquier otra pregunta.

## Espacio en disco

Cada proyecto guarda en `data/<id>/` tres cosas que se pueden borrar por separado: el **clon** del repositorio (solo si Beacon lo clonó por URL; tu carpeta local nunca se toca), el **índice** y la **documentación** generada.

```bash
beacon space                              # cuánto usa cada proyecto
beacon clean <id> --clone                 # borra el clon (se vuelve a descargar solo en el siguiente sync)
beacon clean <id> --index --docs          # borra el índice y la documentación (se reconstruyen con sync)
```

El proyecto sigue registrado: lo borrado se recrea al sincronizar. La misma información y los mismos botones están en **Configuración → Almacenamiento** de la interfaz web. Para quitar un proyecto por completo, `beacon remove <id> --purge-data`.

## Interfaz web

Con `beacon serve` corriendo (y la UI ya compilada, ver [instalacion-manual.md](instalacion-manual.md)), abre `http://127.0.0.1:8000`:

- **Chat**: preguntas en lenguaje natural sobre el código indexado. Conserva el historial de preguntas de la sesión (se reinicia al cambiar de proyecto) y muestra, junto a cada respuesta, sus fuentes separadas en coincidencia semántica y grafo de llamadas, con la similitud, las líneas y el código de cada una. La cabecera indica el modelo en uso y si Ollama responde; si una consulta falla, la pregunta se conserva y se puede reintentar.
- **Docs**: árbol de la documentación generada por archivo, con carpetas plegables y filtro de texto. `OVERVIEW.md` es el resumen del repositorio: uno por carpeta y uno de todo el proyecto.
- **Primeros pasos**: arma una ruta para quien llega al proyecto. «Qué leer primero» ordena los archivos según cuántos otros archivos los llaman (sin contar las pruebas), con su propósito tomado de la documentación, sus funciones más usadas y quién más los conoce. El glosario reúne los términos del dominio con el archivo donde aparecen. En modo equipo, «Primeras issues» ordena las issues abiertas por radio de impacto: cuántas funciones llaman al código que tocan, y las etiquetas como «good first issue» las suben en la lista.
- **Depurar**, con tres herramientas:
  - **«Pega tu error»** recibe una traza o la salida de un compilador (Python, JavaScript/TypeScript, Java/Kotlin, Go, Rust y cualquier formato `archivo:línea`). Ubica las líneas en el código, separa lo que es de librerías y explica qué significa el error, dónde ocurre, su causa probable y qué revisar, con las fuentes y quién conoce esos archivos. Si ninguna línea es del proyecto, busca código relacionado con el mensaje.
  - **«¿Por qué está así?»** toma una función, o un archivo y sus líneas. Con `git blame`, los mensajes de los commits y las issues que mencionan, explica cuándo y por qué se escribió y cómo cambió; si los mensajes no lo explican, lo dice. También se abre desde cada fuente del chat.
  - **«Antes del PR»** (o `beacon review`, desde la carpeta del repositorio) compara los cambios locales, con o sin commit, contra `origin/HEAD`, `main`, `master` o la rama indicada con `--base`. Muestra:
    - las funciones cambiadas, cuántos lugares dependen de ellas y cuáles no tienen pruebas, ni existentes ni agregadas en el cambio;
    - las pruebas que conviene correr y las respuestas y los documentos verificados que quedarían obsoletos;
    - los revisores sugeridos según quién conoce esos archivos (sin incluir al autor) y un borrador de la descripción, con las issues de los commits o de la rama.

    Las líneas de los archivos muy editados se comparan con la versión indexada, así que conviene sincronizar antes.
- **Configuración**: proyectos (registro por ruta local o clonado por URL desde GitHub/GitLab/Bitbucket, sincronización de varios a la vez, watcher automático opcional y eliminación con confirmación), proveedor y modelos de IA (detectados desde Ollama, con aviso si un modelo configurado no está instalado) y clave de API.

El tema claro u oscuro se elige en la barra lateral, y las tipografías vienen empaquetadas. En modo equipo, si hay un repositorio de GitHub vinculado, la interfaz carga desde GitHub las fotos de perfil públicas.

En modo equipo se agregan Mi trabajo, Tablero, Panorama y Equipo, según las etiquetas de cada persona, y bajo cada respuesta del chat aparecen «¿Te sirvió?» y, si la IA recibió respuestas verificadas o decisiones del equipo, «Usó conocimiento del equipo». Ver [modo-equipo.md](modo-equipo.md) y el [manual de usuario](https://gsufan.github.io/beacon/Beacon_Manual_de_Usuario.pdf).

Soporta español e inglés (selector en la barra lateral).

## Cambiar el modelo de lenguaje y su ventana de contexto

El modelo que redacta las respuestas y la documentación se elige en `config/config.yaml` (o en Configuración, en la interfaz) con `llm_model`, y puede ser cualquiera que Ollama tenga instalado. La ventana de contexto que se le pide es `llm_num_ctx` y vale 8.192 tokens si no se indica, que es el máximo de `llama3:8b`. Con un modelo que admita más contexto, y la memoria de video para sostenerlo, se puede subir:

```yaml
ai_provider:
  llm_model: llama3.1:8b
  llm_num_ctx: 16384
```

Beacon arma el prompt con el presupuesto de la ventana configurada, así que una ventana mayor deja entrar más fragmentos en cada consulta. Tener en cuenta:

- **La memoria de video crece con la ventana y con el tamaño del modelo.** En una GPU de 8 GB, `llama3.1:8b` con 16.384 tokens ocupó 7,3 GB y Ollama lo repartió entre GPU (84 %) y CPU (16 %); la misma consulta tardó unos 23 s con el modelo cargado, frente a unos 6 s con `llama3:8b` y 8.192 tokens. Un modelo de 32B o más necesita una GPU de mayor capacidad.
- **Las mediciones de calidad de este proyecto corresponden a `llama3:8b` con 8.192 tokens.** Con otro modelo o ventana conviene repetir `tools/eval_answers.py` y `tools/eval_retrieval.py`.
- Si la ventana no se indica o el valor no es válido (un entero de al menos 2.048), se usa 8.192. Guardar la configuración desde la interfaz conserva el valor.

## Watcher automático: cuándo corre

El watcher es un hilo dentro de `beacon serve`. Cada 5 minutos revisa los proyectos con `auto_watch` activado: si el proyecto se
clonó por URL, hace `git pull`, y sincroniza solo si hay commits nuevos. Funciona igual con Docker.

| Situación | Qué pasa |
|---|---|
| `beacon serve` no está abierto | No hay watcher: usa `beacon sync <id>` |
| Se cierra el servidor | El watcher se detiene y vuelve cuando abres el servidor |
| El servidor acaba de empezar | La primera revisión ocurre a los 5 minutos; para actualizar antes, usa `beacon sync <id>` o «Sincronizar» |
| Cambias `auto_watch` | Se aplica en el siguiente ciclo, sin reiniciar |
| Otro proceso ya trabaja en el proyecto | Un bloqueo (`data/<id>/.sync.lock`) impide que empiece otro: la consola y la web avisan, y el watcher lo intenta en el siguiente ciclo. Si un proceso se cae, el sistema libera el bloqueo: no hay que borrar nada |
| Falla un proyecto (por ejemplo, sin red) | Se registra el error, el proyecto queda en estado `error` y sigue con los demás |
| Usas varios *workers* de Uvicorn | No se recomienda: cada uno tendría su watcher. El bloqueo evita que escriban a la vez, pero repetirían revisiones |

## Prioridad de las consultas sobre la documentación

El modelo de lenguaje es el recurso que comparten todos. Dentro de `beacon serve`, las preguntas van primero: mientras se responde una, la generación de documentación en segundo plano espera antes de su siguiente llamada al modelo (la que ya está en curso no se interrumpe), y se documenta un solo proyecto a la vez, para que un proyecto grande no ocupe la GPU de todos. Esta regla no alcanza a una documentación lanzada desde otra consola (`beacon docs` es otro proceso): para regenerar la documentación completa de un repositorio grande conviene hacerlo fuera del horario de uso.

## Monitoreo del servidor de modelos

Mientras `beacon serve` está activo, cada 5 minutos comprueba que el servidor de modelos responda y que pueda ejecutar los dos modelos (un embedding corto y una respuesta de un token). Así una caída se detecta aunque nadie esté consultando: queda en el log del servidor cuando falla y cuando se recupera, y el estado se consulta en `GET /system/monitor` (último resultado, desde cuándo falla y las últimas 50 comprobaciones). `/healthz`, en cambio, solo indica que el proceso de Beacon está vivo. El intervalo se cambia con la variable `BEACON_MONITOR_SECONDS` (0 lo desactiva); en el modo estudio no corre.

## Respaldo completo y reversión de una actualización

`beacon backup` guarda la instalación entera en un .zip: `config.yaml`, `credentials.yaml` y el índice y la documentación de cada proyecto (los repositorios clonados por URL no, porque se vuelven a clonar). Su manifiesto registra la versión y el commit de Beacon, los modelos configurados y, por proyecto, el modelo de embeddings, el formato del índice y el último commit indexado. El archivo contiene credenciales: guárdalo protegido. La clave de API no la guarda Beacon (es una variable de entorno): respáldala en tu gestor de secretos.

```bash
beacon backup -o respaldo.zip          # mientras sincroniza otro proceso, espera a que termine
beacon restore respaldo.zip            # en una instalación nueva; --force reemplaza la actual
```

Para deshacer una actualización incompatible: vuelve al código anterior (`git checkout <versión>` y reinstala), deja los modelos que dice el manifiesto en `config.yaml` y restaura el respaldo tomado antes de actualizar. Si el índice restaurado no coincide con el formato o el modelo del código, `beacon restore` lo avisa y el siguiente `beacon sync` lo reconstruye solo, porque cada índice registra con qué modelo y formato se construyó.

## Exportar/importar proyectos

Para llevar un proyecto ya indexado a otra máquina (útil para una demo o defensa, sin depender de reindexar en vivo ni de que Ollama responda rápido ese día):

```bash
beacon export <project_id> --output mi-proyecto.beacon.zip

# en la otra máquina:
beacon import mi-proyecto.beacon.zip --repo-path /ruta/al/repo
# con otro id, si ya existe:
beacon import mi-proyecto.beacon.zip --id otro-id --repo-path /ruta/al/repo
```

El `.zip` incluye el índice de ChromaDB y la documentación generada — las consultas (`ask`/`query`) funcionan inmediatamente después de importar. El archivo no guarda la carpeta del equipo de origen, por lo que `--repo-path` es obligatorio en los proyectos locales; `sync` y `docs` necesitan que sea un clon real del repositorio. En los proyectos agregados por URL no hace falta: Beacon usa su propia carpeta y, si el clon no está, lo descarga en el siguiente `sync`.
