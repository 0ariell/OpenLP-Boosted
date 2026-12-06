OpenLP Boosted 4.0.0 · Preview 4 integra OBS Studio, renueva el control remoto web y suma el seguimiento de canciones por voz.

## Descargar e instalar (Linux)

Descargá **OpenLP-Boosted-v4.0.0-boosted.4-amd64.deb** (abajo, en *Assets*) y en una terminal:

```bash
sudo apt install ./OpenLP-Boosted-v4.0.0-boosted.4-amd64.deb
```

Después abrilo desde el menú de aplicaciones (**OpenLP Boosted**) o con `openlp-boosted`.

Funciona en **Ubuntu 24.04 o más nuevo, Linux Mint 22 o más nuevo y Debian 13** (64 bits). Para versiones más viejas usá el instalador por script (`scripts/install-boosted-linux.sh`, ver `BOOSTED.md`).

La suma SHA-256 del archivo está en `OpenLP-Boosted-v4.0.0-boosted.4-amd64.deb.sha256`.

## Novedades
- **OBS Studio integrado** (OBS 28 o más nuevo): según lo que pongas en vivo (canción, versículo, imagen, video, presentación, pantalla en negro) OBS cambia de escena, actualiza textos y vuelve sola a la escena anterior después del tiempo que elijas. Se configura en *Ajustes → OBS Studio*. Versículo o letra en grande con una fuente de Navegador: `http://<ip>:4316/obs/overlay`.
- **Control remoto web nuevo** en un solo puerto (4316), con cambios en tiempo real. `/` ya no da página en blanco, y *Ajustes → Interfaz remota → Probar el servidor* explica qué falla.
- **Seguimiento por voz** (sin internet ni IA generativa): botón **Voz** en la barra de estado, en modo asistido o automático. La primera vez ofrece descargar el modelo en español (40 MB).
- Todo en español, sin avisos para descargar el control web viejo ni para "actualizar" al OpenLP oficial.

## Pendiente
Probado con un OBS simulado y con voz sintética. Falta probarlo con un OBS real y con canto real. Para la voz conviene empezar en modo asistido.
