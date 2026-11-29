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

**Buscar contenido** (Ctrl+K) abre el buscador de la biblioteca. Elegí **Biblias** para ver la versión y
seleccionar primero un libro y luego un capítulo en la lista de resultados. También podés escribir una
referencia completa, como `Juan 3:16-18`, o palabras que aparezcan en una Biblia descargada. Si no tenés
una Biblia disponible, **Importar Biblia** abre el asistente.

En **Canciones**, buscá por título o letra. Seleccioná un resultado para **Vista previa**, **Agregar al
servicio**, **Enviar en vivo** o **Editar**, según el tipo. **Gestionar** abre las herramientas de importación
y organización. La misma búsqueda acepta `>` para encontrar comandos.

La barra principal agrupa archivos y plantillas en **Servicio**, y los modos de trabajo en **Diseño**.
**Mostrar** y **Negro** están disponibles junto a **Proyección**, que reúne las otras salidas. Las herramientas
del ítem seleccionado se abren desde **Opciones del ítem** en el panel del servicio.

## Instalación

Buscá la versión más reciente en [GitHub Releases](https://github.com/0ariell/OpenLp-boosted/releases).
Para Debian 13 de 64 bits, abrí el archivo `.deb` con el instalador de paquetes o ejecutá
`sudo apt install ./OpenLP-Boosted-*-Debian13-amd64.deb`. Luego buscá **OpenLP Boosted** en el menú.
Si la publicación incluye el archivo `Windows-x64-Setup.exe`, abrilo en Windows para instalar la aplicación.

## Desarrollo

```bash
uv venv && source .venv/bin/activate
uv pip install -e . pytest pytest-qt flake8
python run_openlp.py
QT_QPA_PLATFORM=offscreen pytest tests --ignore=tests/js
```
