# Yagih Daz Manager

Gestor de contenido para librerías de **DAZ Studio** en Windows.

La interfaz vigente utiliza **PySide6**, el tema **Catppuccin Mocha** y los iconos **Lucide Outline**. La aplicación organiza su trabajo en seis secciones: instalación ZIP, detección manual, productos, cuarentena, texturas y personalización (de solo lectura).

## Estado de la interfaz

- **Instalar ZIP:** análisis de uno o varios ZIP, comparación con archivos existentes, sobrescritura segura y registro de productos.
- **Detección manual:** crear una base de la librería, detectar archivos añadidos manualmente y conservarlos o enviarlos a cuarentena.
- **Productos:** conservar o desinstalar productos, consultar su ubicación en Daz Studio, verificar restos, buscar archivos, limpiar carpetas pendientes y reducir/restaurar texturas.
- **Cuarentena:** restaurar archivos, eliminar carpetas definitivamente o vaciar elementos antiguos.
- **Texturas:** escanear imágenes grandes, estimar el ahorro y reducirlas con opción de cancelar.
- **Personalizar:** explorar en modo de solo lectura los archivos DUF/DSF registrados de cada producto, conservando su jerarquía de subcarpetas (producto → carpeta → subcarpeta → archivo). Muestra la ficha DSON y la miniatura lateral disponible. Se carga automáticamente al abrir la pestaña y al cambiar los productos registrados; el botón «Recargar» fuerza una lectura nueva. Las operaciones de edición (renombrar, mover, categorías, eliminar) todavía no están habilitadas y aparecen en una sección reservada «próximamente».

Las pestañas se pueden reorganizar y el orden elegido queda guardado. La restauración del orden mantiene cada etiqueta unida a su página. En Productos, los nombres comerciales tienen prioridad y los elementos se ordenan primero por estado (En prueba antes que Conservado). Los árboles permanecen contraídos hasta que se expanden manualmente.

La barra superior muestra «Yagih Daz Manager» y el icono Lucide `settings`, que despliega el panel de **Configuración** con margen exterior de 50 px respecto a la ventana. El panel se expande desde el icono; el engranaje gira 60° en sentido horario y vuelve a su posición al cerrar. Los controles internos no cierran el panel; se cierra con la X, Escape o un clic exterior. Los cambios se guardan con «Guardar».

Dentro de Configuración:

- **Biblioteca:** muestra la ruta de la biblioteca actual y el botón «Cambiar…». El cambio se aplica al momento y cada biblioteca conserva sus propios registros.
- **Interfaz:** bloqueo de pestañas y restauración del orden predeterminado.
- **Vistas previas:** imagen flotante asignable manualmente desde Productos, retardo configurable (0,5–5 s; 2 s por defecto), tamaño, resolución de la copia JPEG, calidad y caché. El original nunca se modifica.
- **Instalación, Cuarentena y Datos y mantenimiento:** resumen de instalación, avisos de antigüedad y rutas de datos locales.

Todos los botones de texto miden 34 px de alto; el engranaje mide 42 × 40 px. La tecla **F5** (Actualizar) refresca la pestaña activa en las seis secciones. La lógica de negocio está en `core/manager.py`; el lector DSON de solo lectura está en `core/dson.py`. PySide6 es la única interfaz; el código Tkinter antiguo solo se conserva en `archive/` para emergencias.

## Estructura

```text
core/
  manager.py             Motor de lógica y operaciones
  dson.py                Lector DSON de solo lectura (.duf/.dsf)
ui/
  qt_main_window.py      GUI PySide6 con Catppuccin Mocha y Lucide Outline
  asset_customization.py Pestaña Personalizar y escaneo de archivos DSON
  widgets.py             Botones interactivos compartidos
  LUCIDE_ICONS_LICENSE.txt
tests/                   Pruebas del motor y la GUI Qt
docs/                    Documento maestro, diseño de GUI y entorno de desarrollo
tools/dev/               Utilidades de desarrollo (pruebas, CI, empaquetado, iconos)
archive/                 Respaldo de emergencia de la versión Tkinter (no usar a diario)
daz_manager_qt.py        Punto de entrada de la GUI PySide6
iniciar_ventana.bat      Lanzador principal PySide6
requirements-gui.txt     Dependencia Qt Essentials
requirements-dev.txt     Dependencias para ejecutar las pruebas
LICENSE                  Licencia MIT
daz_manager_datos/
  config.json             Configuración global
  libraries/<id>/         Datos aislados por biblioteca DAZ
    base.json
    productos/
    instalaciones/
    AssetDatabase/
    cuarentena/
```

La carpeta local `daz_manager_datos/` se crea automáticamente al iniciar el programa. La configuración global permanece en la raíz; BASE, productos, diarios, respaldos, AssetDatabase y cuarentena se guardan dentro de `libraries/<id>/`, con un espacio independiente para cada ruta de biblioteca. La primera ejecución persistente de esta versión migra una sola vez los datos locales antiguos a la biblioteca que esté configurada. Las ventanas o pruebas con selección temporal no activan esa migración. La carpeta completa está excluida de Git y nunca debe reemplazarse por contenido incluido en un ZIP de código.

## Requisitos

- Windows 10/11 de 64 bits.
- Python 3.12 recomendado.
- PySide6 Essentials para la interfaz.
- Pillow es opcional y habilita el análisis y la reducción/restauración de texturas.

Para desarrollar o probar el código, consulta `docs/ENTORNO_DE_DESARROLLO.md` (herramientas en `tools/dev/`; no son necesarias para usar el programa).

## Ejecutar Yagih Daz Manager

Puedes iniciar la aplicación haciendo doble clic en:

```text
iniciar_ventana.bat
```

El lanzador comprueba si PySide6 está disponible y, si hace falta, instala `requirements-gui.txt` antes de abrir la aplicación.

También puedes iniciarla manualmente:

```powershell
python -m pip install -r requirements-gui.txt
python daz_manager_qt.py
```

Para habilitar la reducción y restauración de texturas:

```powershell
python -m pip install Pillow
```

## Pruebas

```powershell
python -m compileall -q core ui daz_manager_qt.py
python -m unittest discover -s tests -v
```

Las pruebas de Qt pueden ejecutarse sin mostrar ventanas configurando:

```powershell
$env:QT_QPA_PLATFORM = "offscreen"
python -m unittest discover -s tests -v
```

## Descargar y actualizar sin instalar Git

No necesitas Git para utilizar Yagih Daz Manager.

1. Abre la [página del proyecto](https://github.com/YagiSenpai/Yagih-Daz-Manager).
2. Pulsa el botón verde **Code**.
3. Selecciona **Download ZIP** de la rama indicada para esta actualización.
4. Extrae el ZIP en una carpeta normal de Windows, fuera de tu biblioteca DAZ.
5. Ejecuta `iniciar_ventana.bat`.

`main` es la rama principal; no uses una rama de desarrollo como versión definitiva hasta que se integre.

Para actualizar, descarga el ZIP de la rama o Release que se indique. Extrae el código en la carpeta de la aplicación y conserva intacta tu carpeta local `daz_manager_datos`: nunca la reemplaces por una carpeta incluida en un ZIP de código.

## Archivo de emergencia (`archive/`)

`archive/original-tkinter/` conserva la primera versión Tkinter como **último recurso** para recuperar la biblioteca o los datos si la versión actual no arranca o algo se rompe. **No es la versión normal del programa**, no recibe mantenimiento ni correcciones y no debe usarse para el día a día. Antes de recurrir a ella, haz una copia de seguridad de `daz_manager_datos/` y de la biblioteca. Solo contiene código fuente: no incluye configuraciones personales, bases, registros ni assets de terceros.

## Historial

- **Historial de cambios:** consulta [`CHANGELOG.md`](CHANGELOG.md) para ver problemas detectados, correcciones y decisiones.
- **Repositorio anterior:** `YagiSenpai/Daz-Manager` queda archivado en GitHub solo como referencia histórica. El desarrollo continúa en este repositorio limpio.

## Seguridad

Yagih Daz Manager debe ejecutarse fuera de la librería de contenido. No muevas ni renombres manualmente `data/` ni `Runtime/Textures/`; las rutas de esos recursos pueden estar referenciadas por archivos DAZ. La aplicación conserva la protección de archivos compartidos y las operaciones reversibles mediante cuarentena.

## Licencia

Yagih Daz Manager se distribuye bajo licencia **MIT**. Consulta [`LICENSE`](LICENSE).

## Pruebas y contenido de terceros

Las pruebas generan ZIP sintéticos de forma temporal. El repositorio no distribuye bibliotecas DAZ, inventarios personales ni paquetes de productos de terceros. Los iconos Lucide incluidos en el código conservan su licencia ISC (ver `ui/LUCIDE_ICONS_LICENSE.txt`).
