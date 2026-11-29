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

### Pendientes de la hoja inicial

- [ ] Traducir al español los textos nuevos de escritorio y web.
- [ ] Revisar el arrastre de ítems y agregar una duración estimada del servicio.
- [ ] Revisar la longitud del asistente de primer uso.
- [ ] Unificar los controles de medios e incorporar fundidos y cola de reproducción.
- [ ] Verificar y corregir la migración de ajustes con PySide6 en la versión de Linux usada para distribuir el fork.

## Desarrollo

```bash
uv venv && source .venv/bin/activate
uv pip install -e . pytest pytest-qt flake8
python run_openlp.py
QT_QPA_PLATFORM=offscreen pytest tests --ignore=tests/js
```
