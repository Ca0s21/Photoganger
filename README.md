# Photoganger

*Photoganger* = *photo* + *doppelgänger*: tu foto y su doble.

Herramienta gratuita y de código abierto para encontrar y limpiar fotos duplicadas
en tu computadora — tanto duplicados exactos (mismo archivo, distinto nombre) como
duplicados visuales (misma foto recomprimida, reescalada o editada).

## Funciones

- Detección de duplicados **exactos** (hash MD5) y **visuales/similares** (perceptual hashing).
- Detecta fotos reducidas, recomprimidas, con otro brillo, **giradas o en espejo**, y respeta la orientación de las fotos de celular.
- **Sensibilidad de 1 a 10** (con explicación al pasar el mouse): al moverla, los grupos se actualizan al instante sin volver a leer las fotos.
- Protecciones: nunca permite borrar todas las copias de un grupo, no sobrescribe archivos al mover y pregunta antes de borrar en forma permanente.
- Análisis en paralelo, con botón para cancelar, y aviso de las imágenes que no se pudieron leer.
- Interfaz moderna con panel lateral, estadísticas en vivo y vista previa de fotos.
- Selección inteligente: recomienda automáticamente cuál copia conservar (mejor resolución/tamaño).
- Borrado seguro a la papelera de reciclaje (recuperable).
- Renombrar, mover o abrir la ubicación de cualquier foto con clic derecho.
- Exportar un reporte en CSV de todo lo encontrado.
- Buscador para filtrar resultados por nombre de archivo.
- 7 idiomas: Español, English, Deutsch, 日本語, 中文, Français, Русский.
- 7 temas visuales.
- Soporta JPG, PNG, BMP, GIF, TIFF, WEBP y HEIC/HEIF.

## Descarga

La forma más fácil: ve a la pestaña [**Releases**](../../releases) de este repositorio
y descarga `Photoganger.exe`. No necesitas instalar Python ni nada más.

## Correr desde el código fuente

Requiere Python 3.10+.

```bash
git clone https://github.com/Ca0s21/Photoganger.git
cd Photoganger
pip install -r requirements.txt
python photoganger.py
```

## Compilar tu propio .exe

```bash
pip install pyinstaller
pyinstaller --onefile --windowed --name "Photoganger" --icon=photoganger_icon.ico --add-data "photoganger_icon.png;." --collect-all ttkbootstrap --collect-all pillow_heif --hidden-import PIL._tkinter_finder --exclude-module scipy photoganger.py
```

El ejecutable queda en la carpeta `dist/`.

> **Nota:** al abrir el `.exe` por primera vez, Windows puede mostrar una advertencia
> de SmartScreen porque no está firmado digitalmente. Es normal en software gratuito
> e independiente — dale clic en "Más información" → "Ejecutar de todas formas".

## Licencia

Este proyecto está bajo la licencia MIT — puedes usarlo, modificarlo y distribuirlo
libremente. Ver [LICENSE](LICENSE).

Consulta [THIRD_PARTY_LICENSES.md](THIRD_PARTY_LICENSES.md) para ver las licencias
de las librerías de terceros que usa este proyecto.

## Contribuciones

Los pull requests son bienvenidos. Para cambios grandes, abre primero un issue
para discutir qué te gustaría cambiar. (No pienso agregar una herramienta para convertir archivos, al menos no ahora......)

