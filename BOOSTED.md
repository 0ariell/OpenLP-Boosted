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

### Paquete `.deb` (Debian 13)

`./scripts/build-boosted-linux.sh v4.0.0-boosted.N` arma `dist/OpenLP-Boosted-…-Debian13-amd64.deb` (hace falta
`pyinstaller` y `pyside6-lrelease`). Los releases de GitHub todavía no incluyen archivos adjuntos.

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
