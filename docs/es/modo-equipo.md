[English](../en/team-mode.md) | **Español**

# Modo equipo: Beacon Hub y Beacon Local

Beacon tiene dos partes:

| | Beacon Hub (nube) | Beacon Local (equipo o servidor de la organización) |
|---|---|---|
| Qué hace | Cuentas, organización, roles Scrum por proyecto, licencia y prueba gratuita, instalaciones, auditoría, conexión con GitHub, Jira y Slack, sitio público y portal de clientes | Indexa el código, responde preguntas con fuentes y genera la documentación con modelos locales |
| Qué guarda | Solo metadatos: personas, roles, nombres de proyectos, eventos de auditoría y los tokens de GitHub, Jira y Slack de la organización | El código, el índice y la documentación |

El código se analiza y las preguntas se responden en Beacon Local. Además de los metadatos, por el Hub solo pasa el
texto que una persona comparte en Slack o en una issue, que podría incluir partes del código. Además, un editor
conectado por MCP recibe las respuestas y las referencias al código, y puede enviarlas a su propio modelo. Beacon
Local verifica la sesión y la licencia con la clave pública del Hub en cada solicitud, sin consultarlo. Sin un Hub
configurado, Beacon funciona solo (modo independiente), como antes.

## Roles

Los roles funcionan como etiquetas, igual que en Discord: una persona puede tener varios en el mismo proyecto y sus permisos se suman. Por ejemplo, un líder técnico que también programa tiene las etiquetas Líder técnico y Desarrollador. Las asigna el administrador de la organización, que es quien contrata los cupos. Hay roles de Scrum y roles del resto de la empresa, que usan Beacon sin cambiar sus herramientas.

| Rol | Puede |
|---|---|
| Desarrollador | Preguntar al código, leer la documentación, ver sus issues y la actividad del equipo, usar «¿Por dónde empiezo?», el plan de implementación, «¿Qué probar?» y el radio de impacto |
| QA | Lo mismo que el desarrollador; su herramienta principal es «¿Qué probar?» |
| Soporte, Producto y Observador | Preguntar y leer la documentación; las respuestas llegan en lenguaje simple, sin código (si el modelo escribe código, el servidor lo quita), con los archivos de referencia al final |
| Seguridad | Preguntar, ver la auditoría del proyecto y el Panorama |
| Líder técnico | Lo del desarrollador, corregir y verificar la documentación y las respuestas, y ver el Panorama |
| Scrum Master | Lo del desarrollador, sincronizar el proyecto, ver su auditoría y el Panorama |
| Product Owner | Lo del Scrum Master y vincular el repositorio de GitHub y el proyecto de Jira |
| Administrador de la organización | Todo: personas, etiquetas de rol, proyectos, plan, servidor de modelos, espacio en disco, y borrar proyectos |

## Licencia y prueba

Al crear la organización empieza una prueba de 30 días con todas las funciones. Después se contratan
cupos pagados por mes, y su número determina el plan. Cada cupo paga el precio de su tramo: $15.000 los primeros 10,
$12.000 del 11 al 40 y $9.000 del 41 al 200 (más IVA), de modo que el total nunca baja al sumar personas. Ocupan un
cupo los administradores y quienes tienen al menos un rol que trabaja con código. Quienes solo son Soporte, Producto
u Observador no tienen costo y no pueden usar las herramientas de código, regla que aplica el servidor. La licencia viaja firmada por el Hub; si vence, Beacon Local bloquea las consultas y la documentación
hasta renovarla (el portal de clientes sigue disponible para el administrador). En el prototipo, el pago es simulado y
queda registrado en la auditoría.

### Sesiones y caídas del Hub

Cada sesión dura 15 minutos y la interfaz la renueva con el Hub mientras está abierta. Si Beacon Local no logra
contactar al Hub, acepta las sesiones que este ya firmó hasta 8 horas más y la interfaz avisa «Sin conexión con Beacon
Hub»: el equipo sigue preguntando y leyendo la documentación. Iniciar sesión, cambiar etiquetas, las issues, Slack y
la verificación necesitan al Hub y vuelven cuando responde; en ese momento, quien fue dado de baja deja de entrar.
Tras 5 intentos fallidos de inicio de sesión con el mismo correo, el Hub lo bloquea 5 minutos y lo registra en la
auditoría.

## Tablero: Kanban, sprint backlog y product backlog

La página Tablero muestra el trabajo del equipo leído desde Jira o GitHub, sin moverlo de ahí: Beacon no cambia el
estado de las issues ni edita el backlog, y el equipo sigue trabajando en su herramienta.

- **Jira:** con un tablero Scrum, el sprint activo (nombre, objetivo y días restantes), sus issues en tres columnas
  (Por hacer, En curso y Hecho, según la categoría del estado) y el backlog del tablero como product backlog. Con un
  tablero Kanban, las tarjetas sin terminar y las terminadas en las últimas dos semanas.
- **GitHub:** el hito abierto que termina primero es el sprint, y las issues abiertas sin hito, el product backlog. Una
  issue cerrada está hecha; una etiqueta como «en curso», «in progress» o «review» la pone en curso. Sin hitos, el
  tablero muestra las issues abiertas.
- **Slack:** el Product Owner, el Scrum Master o el líder técnico pueden enviar el avance del sprint al canal del
  equipo (columnas, porcentaje hecho, días restantes e issues en curso). El envío queda en la auditoría.

## «Mi trabajo» y «¿Por dónde empiezo?»

Con el repositorio de GitHub vinculado al proyecto, la página Mi trabajo muestra las issues asignadas a la persona (o
todas las abiertas) y los últimos commits del equipo, con su autor y las issues que mencionan. El botón «¿Por dónde
empiezo?» toma el título y la descripción de una issue y pregunta al código qué archivos y funciones revisar
primero; la respuesta cita sus fuentes como cualquier otra.

El botón «Borrador del daily» arma el daily de la persona en tres secciones (ayer, hoy y bloqueos) con sus commits desde
el último día hábil (el viernes, si es lunes), locales y en GitHub, y sus issues abiertas; no agrega trabajo que no
aparezca en esos datos y se puede copiar o compartir en Slack.

Para ver «mis issues», cada persona anota su usuario de GitHub (en Mi trabajo o en Equipo › Tus cuentas en GitHub y Jira). Sin token de
GitHub en la organización, el Hub solo lee repositorios públicos, con el límite de consultas de GitHub.

## Código que sigues

Cada fuente del chat tiene el botón «Seguir archivo». Al verificar una respuesta o un documento, el líder técnico
sigue automáticamente sus archivos. Cuando alguien cambia un archivo que sigues, Mi trabajo muestra los commits que lo
cambiaron desde la última vez que lo miraste, con su autor y fecha; «Visto» los da por revisados y «Dejar de seguir»
lo quita. Los cambios se calculan desde el último commit visto de cada archivo, así que también aparecen los commits
que llegan con una sincronización aunque se hayan escrito antes. En una instalación personal, el aviso aparece en el
chat.

## Valoraciones de las respuestas

Debajo de cada respuesta del chat, cualquier persona puede marcar si le sirvió. Un pulgar abajo pide, opcionalmente, qué
está mal o qué falta. Las valoraciones se guardan en Beacon Local sin el nombre de quién votó y llegan al líder técnico
en Panorama > Valoraciones: «Para corregir» (pulgar abajo, con los comentarios) y «Útiles: candidatas a verificar»
(pulgar arriba), ordenadas por cantidad de votos. Al corregir y verificar una respuesta, o verificarla tal como está,
Beacon la ofrece primero a quien pregunte algo parecido y cierra las valoraciones abiertas de esa pregunta; también
se puede descartar una valoración. Cada Beacon Local guarda las suyas, así que la cola reúne las de quienes usan el
mismo servidor.

## Conocimiento del equipo

Lo que el equipo verifica o decide se acumula y Beacon lo usa al responder:

- **Contexto para la IA.** Además del código, el modelo recibe las respuestas verificadas parecidas a la pregunta, la
  documentación verificada de los archivos encontrados y las decisiones del equipo sobre esos archivos. Debajo de la
  respuesta, «Usó conocimiento del equipo» dice qué recibió. Si el código lo contradice, manda el código. No se usa
  para respuestas en lenguaje simple.
- **Vigencia.** Al sincronizar un commit, cada respuesta verificada cuyo código citado cambió deja de ofrecerse y vuelve
  a Panorama > Valoraciones con el motivo; un documento verificado queda pendiente cuando la IA escribe un borrador
  nuevo. Si el líder técnico la descarta, no se le vuelve a pedir.
- **Decisiones.** En Panorama > Decisiones, quien trabaja con código registra qué se decidió, por qué, el enlace a la
  issue o al pull request y los archivos o carpetas que afecta. Solo quien verifica puede quitarlas.
- **Cómo crece.** Panorama > Respuestas verificadas muestra respuestas vigentes, veces que se reutilizaron, documentos
  verificados, decisiones, lo pendiente por cambios de código, la cola del líder técnico y la mediana de revisión.
- **Conocimiento en una sola persona.** Panorama > Conocimiento marca los módulos que conoce una sola persona y no tienen
  nada verificado.

## Integraciones del equipo

Se configuran en el portal de clientes del Hub, en Integraciones (solo el administrador); las credenciales quedan en
el Hub y nunca llegan a Beacon Local ni a los navegadores. El administrador puede enviar un mensaje de prueba a Slack.

| Herramienta | Qué hace en Beacon | Qué se necesita |
|---|---|---|
| GitHub | Backlog del proyecto (issues abiertas, asignadas a cada persona) y actividad de commits; comentar en una issue | Repositorio vinculado al proyecto; token de la organización (lectura, y escritura en issues para comentar) |
| Jira Cloud | Backlog del proyecto desde Jira (si el proyecto tiene una clave de Jira, se usa en lugar de GitHub); comentar en una issue | Sitio `https://<sitio>.atlassian.net`, correo y token de API; clave del proyecto (por ejemplo, `BEAC`); cada persona anota su correo o accountId de Jira |
| Slack | Avisos del equipo (alguien se unió, cambió un rol, se agregó o sincronizó un proyecto, se contrató el plan) y «Compartir en Slack» de una respuesta | Un webhook entrante (`https://hooks.slack.com/services/...`), que elige el canal |

Desde una respuesta de «¿Por dónde empiezo?» se puede **comentar en la issue** (GitHub o Jira) o **compartir en
Slack**; ambas piden confirmación, porque envían a esa herramienta la respuesta, que podría incluir código, y los archivos de referencia; además,
quedan en la auditoría. El resumen del Panorama se comparte en Slack con un clic, sin otra confirmación. Por su cuenta,
Beacon solo envía a Slack los avisos del equipo, que no incluyen preguntas ni código.

**Quién conoce estos archivos.** Junto a cada respuesta, Beacon Local muestra quiénes cambiaron más los archivos
citados, leído del historial de git del repositorio (nombres y número de commits, sin correos). Requiere un clon con
historial; una copia sin historial muestra solo quien la importó.

**Ver el trabajo de otra persona.** En Mi trabajo, «Ver el trabajo de…» muestra las issues asignadas a un integrante
del proyecto y sus commits recientes: sirve para retomar su trabajo, por ejemplo, si salió de vacaciones.

## Puesta en marcha

### Con Docker Compose (Hub y Beacon en el mismo equipo)

```bash
docker compose -f docker-compose.yml -f docker-compose.equipo.yml up -d --build
```

Abre http://localhost:8000 y elige «Crear organización». Después, en el portal de clientes (http://localhost:8100/portal.html),
agrega los proyectos con sus repositorios en Proyectos y roles.

### Sin Docker

```bash
beacon-hub --port 8100 --data hub-data      # el Hub
```

En `config/config.yaml` de cada Beacon Local:

```yaml
hub:
  url: http://servidor-del-hub:8100
```

La primera vez que Beacon se conecta, guarda en esa misma sección la clave pública del Hub (`public_key`); desde ahí
no acepta otra sin que se cambie a mano. También se puede fijar con las variables `BEACON_HUB_URL` y
`BEACON_HUB_PUBLIC_KEY`.

### Sitio y portal de clientes

El Hub también sirve, en su misma dirección, el sitio público (http://localhost:8100) y el portal de clientes
(http://localhost:8100/portal.html). En el sitio, el formulario crea la organización con la prueba de 30 días o contrata
un plan (pago simulado). En el portal, cada persona entra con su cuenta de Beacon. Ahí el administrador administra
toda la cuenta, porque el Hub es donde se valida: plan y cupos, personas e invitaciones (y su baja), proyectos con su
repositorio de GitHub o proyecto de Jira, etiquetas de rol, integraciones, computadoras registradas (y su revocación) y
la actividad que reporta Beacon Local. También indica la dirección de Beacon Local en su red para el botón «Abrir
Beacon». Un Product Owner vincula ahí el repositorio y el proyecto de Jira de sus proyectos.

La página Equipo de Beacon Local es de solo lectura: muestra el plan, los proyectos con las etiquetas de cada persona y
la auditoría, y permite que cada persona anote sus propias cuentas de GitHub y Jira. Para el administrador tiene el
botón «Administrar en el portal»; dentro de Docker, la dirección del portal para el navegador se fija con
`BEACON_HUB_PORTAL_URL`. Los archivos del sitio salen de la carpeta `site/` (o de `BEACON_HUB_WEB`).

### Registrar la computadora

Las personas se enlazan con el Hub al iniciar sesión. Además, la computadora donde corre Beacon Local se registra una
vez: el administrador usa «Registrar esta computadora» en el aviso de Beacon Local (cada persona puede registrar la suya
como personal). Así esa computadora recibe su propia licencia aunque nadie tenga la sesión abierta, aparece en el portal
con su último contacto y versión, y el administrador puede revocarla: en su siguiente contacto borra sus índices, la
documentación, los clones y sus credenciales, y deja de atender.

El nombre de la computadora tiene entre 2 y 60 caracteres y no puede repetir el de otra computadora activa de la
organización, sin distinguir mayúsculas ni espacios extra: el Hub responde «Ya hay una computadora activa llamada…» y
sugiere agregar el lugar o la persona. Una computadora revocada libera su nombre. La comprobación y el registro van en
una sola transacción, así que dos registros simultáneos con el mismo nombre no pasan los dos.

### Límites de lo que se escribe

El Hub y Beacon Local validan cada campo y responden con una frase en español que nombra el campo y su límite (por
ejemplo, «La pregunta debe tener al menos 3 caracteres»). La interfaz muestra esos límites junto a cada campo y, cerca
del máximo, un contador de caracteres.

| Campo | Límite |
|---|---|
| Nombre de la organización, de una persona o de un proyecto | 2 a 80 caracteres |
| Nombre de la computadora | 2 a 60 caracteres, único entre las activas |
| Correo | hasta 254 caracteres; una sola invitación pendiente por correo |
| Contraseña | 8 a 128 caracteres |
| Identificador de proyecto | hasta 64: letras, números, «.», «_» o «-», empezando con letra o número |
| Nombre de proyecto | único en la organización (Hub) y en Beacon Local, que tampoco repite la carpeta ni la URL del repositorio |
| Usuario de GitHub | hasta 39 caracteres: letras, números y guiones |
| Pregunta | 3 a 4.000 caracteres |
| Comentario de una valoración | hasta 500 caracteres |
| Decisión técnica | título de 3 a 200, motivo de 3 a 4.000, hasta 20 archivos o carpetas |
| Cupos | 1 a 200; para más, se cotiza |

### Panel de Almenara (el proveedor)

En `/operador.html`, el Hub muestra a la empresa que vende Beacon sus clientes: cuántos pagan y cuántos están en
prueba, el ingreso mensual, el resultado del mes contra los costos fijos, el punto de equilibrio y, por cliente, su
plan, cupos, vencimiento, computadoras en línea y versión, y cuántas acciones reportó Beacon Local en la semana. Nunca
muestra código, preguntas ni los correos del equipo del cliente. Las cuentas de operador son aparte de las de los
clientes y se crean con `beacon-hub operador --email <correo> --name <nombre>`.

## Auditoría

El Hub registra quién hizo qué y cuándo: inicios de sesión, invitaciones, roles, proyectos, plan, y desde Beacon
Local las consultas, sincronizaciones, borrados y cambios del servidor de modelos. No se guarda el texto de las
preguntas ni el código. El administrador ve toda la organización; el Product Owner y el Scrum Master, sus proyectos.
