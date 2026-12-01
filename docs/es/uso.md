[English](../en/usage.md) | **Español**

# Uso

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

> **Nota sobre terminales en Windows**: los comandos de la CLI usan `rich` para
> la salida con colores/checkmarks, lo que requiere una consola Win32 real.
> En **Git Bash / MinTTY** eso puede hacer que comandos como `beacon doctor`
> fallen con un traceback al intentar escribir un carácter con color (la
> terminal no expone el handle de consola que `rich` necesita). No es un bug
> de Beacon — ejecuta la CLI desde **PowerShell**, **cmd.exe** o **Windows
> Terminal**, donde funciona sin problemas.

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
- **Depurar**: «Pega tu error» recibe un traceback, un stack trace o la salida de un compilador (Python, JavaScript/TypeScript, Java/Kotlin, Go, Rust y cualquier formato `archivo:línea`), ubica cada línea en el código indexado, separa lo que está fuera del proyecto (librerías) y explica qué significa el error, dónde ocurre, su causa probable y qué revisar, con las funciones como fuentes y quién conoce esos archivos. Si ninguna línea apunta al proyecto, busca el código relacionado con el mensaje. «¿Por qué está así?» toma una función (o un archivo y sus líneas), lee con `git blame` qué commits escribieron cada línea, junta sus mensajes y las issues que mencionan, y explica cuándo y por qué se introdujo y cómo cambió; si los mensajes no lo explican, lo dice. Cada fuente del chat tiene un enlace a esta vista. «Antes del PR» (también `beacon review` en la terminal, desde la carpeta del repositorio) compara los cambios locales, con y sin commit, contra la rama base (`origin/HEAD`, `main` o `master`, o la que se indique con `--base`): lista las funciones cambiadas con cuántos lugares dependen de ellas, marca las que no tienen pruebas (ni existentes ni agregadas en el cambio), indica las pruebas que conviene correr, avisa qué respuestas y documentos verificados quedarían obsoletos, sugiere revisores entre quienes más conocen esos archivos (sin incluir al autor) y redacta un borrador de la descripción del pull request con las issues del commit o de la rama. Las líneas de los archivos muy editados se comparan con la versión indexada, así que conviene sincronizar antes.
- **Configuración**: proyectos (registro por ruta local o clonado por URL desde GitHub/GitLab/Bitbucket, sincronización de varios a la vez, watcher automático opcional y eliminación con confirmación), proveedor y modelos de IA (detectados desde Ollama, con aviso si un modelo configurado no está instalado) y clave de API.

El tema claro u oscuro se elige en la barra lateral, y las tipografías vienen empaquetadas: la interfaz no hace peticiones a servicios externos.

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

El watcher no es un proceso aparte ni un cron job: es un **hilo en segundo
plano dentro del proceso de `beacon serve`** (`_auto_watch_loop` en
`src/core/api.py`). Cada 5 minutos revisa los proyectos con `auto_watch`
activado; si el proyecto es remoto hace `git pull`, y luego sincroniza solo si
hay commits nuevos. Funciona igual con o sin Docker: lo único que necesita es
que el servidor esté levantado.

Casos límite a tener en cuenta:

- **Sin `beacon serve` no hay watcher.** Los comandos de la CLI (`beacon sync`,
  `beacon ask`, etc.) no levantan el hilo; si solo usas la CLI, sincroniza a
  mano con `beacon sync <id>`.
- **Se apaga con el servidor.** El hilo es *daemon*: al cerrar `beacon serve`
  (o detener el contenedor `beacon`) el watcher se detiene con él y retoma al
  volver a levantarlo.
- **La primera revisión ocurre 5 minutos después de arrancar**, no al inicio
  (el ciclo duerme antes de revisar). Si necesitas el índice al día de
  inmediato, usa `beacon sync <id>` o el botón "Sincronizar" de la UI.
- **Los cambios en `auto_watch` no requieren reiniciar.** Cada ciclo relee
  `config.yaml`, así que `beacon edit <id> --auto-watch` / `--no-auto-watch`
  (o el toggle de la UI) se aplica en el siguiente ciclo.
- **No se pisa con otros syncs, ni siquiera desde otra consola.** Cada
  proyecto tiene un bloqueo a nivel de sistema operativo
  (`data/<id>/.sync.lock`). Si el watcher, la UI o un `beacon sync`/`beacon
  docs` en otra consola ya está trabajando sobre un proyecto, el segundo no
  empieza: la CLI termina con un aviso, la UI muestra el mensaje en el estado
  del sync y el watcher reintenta en el siguiente ciclo. Si un proceso se cae
  a mitad (Ctrl+C, se cierra la consola), el sistema operativo libera el
  bloqueo solo; no hay que borrar nada a mano.
- **Un error no detiene el watcher.** Si falla un proyecto (por ejemplo, un
  `git pull` sin red), se registra en el log, el proyecto queda con estado
  `error` en la UI y el ciclo sigue con los demás.
- **Un solo proceso de servidor.** `beacon serve` levanta Uvicorn con un único
  proceso, así que hay un único watcher. Con varios *workers* (`uvicorn
  --workers N`) habría un watcher por worker; el bloqueo por proyecto evita que
  escriban a la vez, pero se harían revisiones redundantes, así que esa
  configuración no se recomienda.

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
