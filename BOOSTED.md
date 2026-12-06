# OpenLP Boosted

Fork de [OpenLP](https://gitlab.com/openlp/openlp) enfocado en una interfaz moderna y en un flujo en vivo más simple
para quien opera la proyección.

## Qué cambió (fase 1)

### Tema visual "Boosted" (predeterminado)
- Tema nuevo en `openlp/core/ui/boosted.py`: tokens de color, paleta Qt y hoja de estilos completa (menús, docks,
  listas, inputs, pestañas, scrollbars, diálogos…).
- Variantes **Oscuro**, **Claro** y **Automático**. En Linux, Automático usa el oscuro por defecto, porque suele
  proyectarse en salas oscuras.
- Los temas clásicos siguen disponibles en *Ajustes → General → Tema de la interfaz*.
- Se aplica a toda la app (también a diálogos y asistentes), no solo a la ventana principal.

### Paneles Vista previa / En vivo más claros
- Cabecera con indicador: **PREVIEW** (azul), **LIVE** (rojo) y **HIDDEN** (ámbar) cuando la pantalla está en negro,
  en el tema o en el escritorio, con el motivo a la derecha ("Screen is black", etc.).
- El monitor en vivo tiene borde rojo; si la pantalla está oculta, el borde pasa a ámbar punteado.
- Botones con texto: *Go Live* (destacado), *Add to Service*, *Show Presentation / Theme / Black / Desktop*.

### Búsqueda rápida global (Ctrl+K)
- `openlp/core/ui/quicksearch.py`: una ventana emergente que busca a la vez en canciones, referencias bíblicas
  ("Juan 3:16"), diapositivas personalizadas, imágenes, medios y presentaciones.
- `Enter`: vista previa · `Ctrl+Enter`: en vivo · `Shift+Enter`: agregar al servicio · `Esc`: cerrar.
- También se abre desde el botón **Quick Search** de la barra de menú y desde *Herramientas*.

### Menos ruido
- El panel de proyectores queda oculto por defecto (se activa desde *Ver*).

| Antes | Después |
|---|---|
| ![antes](documentation/boosted/antes.png) | ![después](documentation/boosted/despues-oscuro.png) |

![búsqueda rápida](documentation/boosted/busqueda-rapida.png)
![pantalla oculta](documentation/boosted/pantalla-oculta.png)

## Continuidad del proyecto

La rama incluye la base visual de la fase 1 y los cambios posteriores en operación en vivo, interfaz, ajustes,
rendimiento y reproducción. El botón para quitar alertas cierra el tramo documentado de la fase 6.

### Fase 7 · Control móvil y escenario

Con OpenLP abierto, buscá **OpenLP Boosted** en **Ajustes → API**. Abrí el enlace correspondiente desde un
dispositivo conectado a la misma red que el equipo de proyección.

- **Control móvil** (`/boosted`). Avanzá o retrocedé entre diapositivas, poné un ítem del servicio en vivo
  y controlá la salida (mostrar, negro, tema o escritorio). Si la autenticación de la API está activada,
  iniciá sesión para habilitar los controles.
- **Escenario** (`/boosted/stage`). Muestra la diapositiva actual, qué sigue, las notas y la hora local del
  dispositivo. Si se corta la conexión, la vista avisa que el contenido puede estar desactualizado.

Las dos vistas vienen incluidas con OpenLP y usan su servidor y su API existentes. La vista de escenario y las
lecturas de estado siguen el acceso de lectura de la API en la red local.

### Fase 8 · OBS, servidor web nuevo y seguimiento por voz

**OBS integrado** (plugin *OBS Studio*, reescrito). Se conecta a OBS (28 o más, obs-websocket v5) en segundo plano:
la interfaz nunca espera a OBS y reconecta sola. En **Ajustes → OBS Studio** configurás la conexión y las **reglas**:
según lo que se pone en vivo (canción, versículo, diapositiva, imagen, medio, presentación, pantalla completa,
pantalla en negro) OBS cambia de escena, actualiza un texto, muestra u oculta un elemento, graba o transmite, con
retraso y **vuelta automática a la escena anterior** pasados N segundos. Funciona con modo estudio. La barra de estado
muestra la escena actual y avisa si se pierde la conexión.
Para mostrar el versículo o la letra grande agregá en OBS una fuente de **Navegador** con la dirección
`http://<ip-del-equipo>:4316/obs/overlay` (opciones por URL: `mode`, `size`, `color`, `align`, `fade`, `hide_after`,
`types`…).

**Servidor web** (`openlp/core/web/`, aiohttp, un solo puerto 4316): sirve el control móvil `/boosted`, el escenario,
`/health`, push por SSE (`/events`) y WebSocket (`/ws`), y mantiene las rutas `/api/v2/*`. Si la web clásica no se
descargó, `/` redirige a la web incluida (antes daba 404). Los errores de puerto se muestran en pantalla y
**Ajustes → Interfaz remota → Probar servidor** diagnostica el problema.

**Seguimiento por voz** (sin nube ni IA generativa): reconocedor offline Vosk limitado a las palabras de la canción en
vivo y un seguidor de letra que alinea lo escuchado con las estrofas. Botón **Voz** en la barra de estado: apagado,
asistido (avisa la próxima diapositiva) o automático. El instalador de Linux deja todo listo (Vosk y el modelo español
`vosk-model-small-es-0.42`, ~40 MB, en `~/.local/share/openlp/speech`); con `NO_VOICE=1` se omite.
Probado con el reconocedor real sobre voz sintética: cambia de estrofa entre 0,5 y 2 s después de que empieza, también
con ruido moderado, y no mueve nada mientras alguien habla (oración o prédica). Con ruido muy fuerte llega tarde o no
cambia: conviene un micrófono cerca o una línea de la mesa de sonido, y empezar en modo asistido.

Pendiente: probar con OBS real y con grabaciones reales de canto, panel de depuración de voz, PWA y paneles de OBS/voz
en la web remota.

### Cambios para la primera publicación

- Traducciones de escritorio en el catálogo **Español** y vistas web en español según el idioma del navegador.
- La lista del servicio marca dónde se insertará el elemento al arrastrarlo y suma la duración conocida de medios
  recortados y diapositivas con avance automático. También cuenta los ítems cuya duración decide el operador.
- **Usar configuración recomendada** abre OpenLP desde la primera página del asistente sin descargar ejemplos.
- En la barra de medios de **En vivo**, el fundido baja el volumen y detiene la reproducción. La cola opcional
  reproduce los medios consecutivos del servicio y se corta al llegar a otro tipo de ítem.
- Los ajustes heredados en archivos INI se migran antes de que Qt cargue los valores antiguos.

## Biblioteca y operación

**Preparar** pone la biblioteca, la vista previa y el servicio a mano. Abrí la biblioteca con Ctrl+K y
hacé clic en un resultado para verlo. **Agregar al servicio** lo deja listo para usar. En **Biblias** podés
elegir la versión, hacer clic en un libro y un capítulo, o escribir una cita como `Juan 3:16-18`.
Las Biblias descargadas también permiten buscar palabras. Si falta una Biblia, elegí **Importar Biblia**.

**En vivo** muestra el servicio y el control de la proyección. Seleccioná un elemento y pulsá **Proyectar**.
También podés proyectar desde la vista previa. Las acciones de pantalla, incluida **Poner en negro**, están
siempre en la barra superior. **Ver → Mostrar todo** permite abrir todos los paneles.

Las herramientas de edición e importación están en **Más acciones** y **Gestionar**. Escribí `>` en la
biblioteca para encontrar comandos.

## Instalación

### Linux (cualquier distribución)

Necesitás Python 3.10 o más nuevo y `git`. En una terminal:

```bash
git clone --branch ccr-8e5d36c9-au3y7l https://github.com/0ariell/OpenLP-Boosted.git
cd OpenLP-Boosted
./scripts/install-boosted-linux.sh
```

El script crea un entorno privado en `~/.local/share/openlp-boosted`, agrega el comando `openlp-boosted` y la
entrada **OpenLP Boosted** del menú de aplicaciones. No hace falta ser administrador. Para actualizar, hacé
`git pull` y volvé a ejecutarlo; para quitarlo, `./scripts/install-boosted-linux.sh --uninstall` (tus canciones
y ajustes no se tocan).

Si la ventana no abre, instalá las bibliotecas de Qt (Debian/Ubuntu):

```bash
sudo apt install python3-venv libegl1 libgl1 libxkbcommon-x11-0 libxcb-cursor0 libxcb-icccm4 libxcb-keysyms1 \
    libxcb-image0 libxcb-render-util0 libxcb-shape0 libxcb-xinerama0 libnss3 libasound2t64
```

Para presentaciones de LibreOffice (`.pptx`, `.odp`) instalá además `libreoffice-impress python3-uno`; los PDF
funcionan siempre.

### Paquete `.deb` (Ubuntu 24.04+, Linux Mint 22+, Debian 13)

Descargá `OpenLP-Boosted-…-amd64.deb` de la última versión en
[Releases](https://github.com/0ariell/OpenLP-Boosted/releases) e instalalo con:

```bash
sudo apt install ./OpenLP-Boosted-v4.0.0-boosted.4-amd64.deb
```

Al subir una etiqueta `v*-boosted.N`, GitHub Actions arma el `.deb` y lo publica en esa versión. Para armarlo a mano:
`./scripts/build-boosted-linux.sh v4.0.0-boosted.N` (hace falta `pyinstaller` y `pyside6-lrelease`).

### Windows

`scripts/build-boosted-windows.ps1` arma el instalador; el flujo de GitHub Actions que lo publica todavía falla y
hay que revisarlo.

## Desarrollo

```bash
uv venv && source .venv/bin/activate
uv pip install -e . pytest pytest-qt flake8
python run_openlp.py
QT_QPA_PLATFORM=offscreen pytest tests --ignore=tests/js
```
