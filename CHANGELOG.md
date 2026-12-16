## Versión 17.01 — Auditoría y pulido de Personalizar y Cuarentena — 16 de diciembre de 2026

- El contador de **Restaurar… (N)** en **Personalizar** ahora refleja el número real de **productos agrupados** y se actualiza también cuando se borra una cuarentena desde la pestaña **Cuarentena**.
- El estado visual **`DAZ · Activo / Aplicado`** se reinicia al cambiar de biblioteca y al enviar archivos a cuarentena.
- Limpieza automática de scripts temporales `DazManager_*.dsa` antiguos en `%TEMP%`.
- El aviso de recargar la figura/escena para cambios en `data/` solo aparece cuando **DAZ Studio** está abierto.
- Si un mismo archivo aparece en más de una tanda de cuarentena del mismo producto dentro de **Restaurar…**, se muestra la fecha de cada tanda para distinguirlos.
- Retirados imports y atributos obsoletos (`sys` en `core/manager.py`, `QPlainTextEdit` en `ui/qt_main_window.py`, `_filter_active` en `ui/asset_customization.py`).

## Personalizar: Opción A — limpieza de scripts de Shaping y refresco nativo de Content Library — 16 de diciembre de 2026

- Retirado por completo todo código y script destinado a modificar o refrescar **Shaping** en caliente (`RemoveMorphs`, `RestoreMorphs`, `DzMorphDeltas` y `dson_morph_payload`), evitando filas fantasma y cierres en **DAZ Studio 6**.
- Conservado el refresco selectivo instantáneo de carpetas en **Content Library** para archivos `.duf` y el botón **`DAZ · Inactivo / Activo`** con autoselección de figura.
- Al eliminar o restaurar morphs/datos en `data/`, se muestra un aviso claro indicando recargar la figura o escena en DAZ Studio cuando se desee ver el cambio en **Shaping**.

## Personalizar: método directo seguro (16.46) para eliminar y restaurar morphs en vivo — 15 de diciembre de 2026

- Retirado el botón **Recargar en DAZ** (evita avisos de *Missing Files* al reabrir escenas con morphs eliminados).
- Al eliminar morphs `.dsf`, vuelve el método seguro de la versión 16.46 (`setValue(0.0)` + `oObj.removeModifier(oMod)`, sin `deleteLater()` ni `removeProperty()`, evitando el crash en `dzcore.dll`).
- Al restaurar morphs `.dsf` (desde **Personalizar** o **Cuarentena**), se vuelve a añadir el morph en vivo con `DzMorph` / `DzMorphDeltas` y presentación `Modifier/Shape` para **Shaping**.

## Personalizar: solución segura para DAZ Studio 6 con «Recargar en DAZ» — 15 de diciembre de 2026

- Retirados los scripts que modificaban morphs en caliente (`removeModifier` / `deleteLater` / `DzMorphDeltas`) para eliminar por completo el crash en `dzcore.dll` y las filas fantasma en **DAZ Studio 6**.
- Nuevo botón **`Recargar en DAZ`** en Personalizar: guarda la escena actual en un archivo `.duf` temporal silencioso y la reabre en DAZ Studio para actualizar **Shaping** de forma nativa (desaparecen morphs eliminados y cargan los restaurados con sus fórmulas ERC y Property Cards) conservando pose, ropa, luces y materiales.

## Personalizar: eliminación limpia sin filas fantasma e inyección en vivo de morphs restaurados — 15 de diciembre de 2026

- Al eliminar morphs `.dsf`, el DAZ Script oculta y retira el canal del grupo, limpia propiedades/alias del nodo, destruye el modificador (`deleteLater()`) y reconstruye **Shaping** para evitar filas fantasma.
- Al restaurar morphs `.dsf`, Yagih Daz Manager lee sus metadatos y deltas DSON y los inyecta en vivo en la figura compatible mediante `DzMorph` + `DzMorphDeltas` + `addModifier`, apareciendo de nuevo en **Shaping** al instante y listos para probar.

## Personalizar: reconstrucción limpia de Shaping y textos pulidos del botón DAZ — 15 de diciembre de 2026

- Al eliminar o restaurar morphs `.dsf`, DAZ Studio reconstruye limpiamente los paneles **Shaping** y **Parameters** (deselección + `processEvents()` + reselección + refresco de paneles) para evitar huecos o filas fantasma y mostrar los morphs restaurados al instante.
- Etiquetas más limpias y concisas en el botón de prueba: **`DAZ · Inactivo`** (rojo) / **`DAZ · Activo`** (verde) para morphs y **`DAZ · Sin aplicar`** (rojo) / **`DAZ · Aplicado`** (verde) para poses/presets.

## Personalizar: Shaping en vivo al restaurar, autoselección de figura, botón verde/rojo y Restaurar agrupado — 15 de diciembre de 2026

- Al restaurar morphs `.dsf` (desde **Personalizar** o **Cuarentena**), DAZ Studio recarga el morph en vivo sobre la figura compatible para actualizar **Shaping** al instante.
- **Probar en DAZ** selecciona automáticamente la figura raíz compatible (por ejemplo *Genesis 8 Female*, evitando seleccionar pestañas/accesorios) y muestra guía visual de estado: **verde (`Aplicado`)** y **rojo (`Quitado`)**.
- Los morphs `.dsf` sin Property Card propio muestran tarjeta **negra** en la vista previa, igual que en Shaping de DAZ Studio.
- El diálogo **Restaurar…** agrupa todos los envíos del mismo producto en una sola fila, organiza las poses/morphs por carpeta y empareja automáticamente las miniaturas `.png` ligadas para que se restauren junto con su archivo sin duplicar filas.

## Personalizar: Property Cards, Probar en DAZ, restauración selectiva y árbol persistente — 15 de diciembre de 2026

- Personalizar conserva las carpetas abiertas, la selección y el scroll tras eliminar o restaurar archivos, sin contraer todo el árbol.
- El diálogo **Restaurar…** permite restauración **selectiva** con casillas (*Marcar todo* / *Desmarcar todo*) y muestra la **miniatura** de cada archivo (incluidos Property Cards de morphs `.dsf`).
- Los morphs `.dsf` muestran su **Property Card** (`presentation.icon_large` / `icon_small`) o su color de deslizador como miniatura.
- Nuevo botón **`Probar en DAZ`** para alternar un morph (`0 % ↔ 100 %`) o aplicar una pose `.duf` sobre la figura seleccionada en DAZ Studio; al eliminar morphs, se retiran también en vivo de Shaping mediante `removeModifier`.

## Personalizar: morphs `.dsf`, restauración directa y refresco selectivo en DAZ Studio — 15 de diciembre de 2026

- Corregido el `AttributeError` (`_report_quarantine_result`) al finalizar **Personalizar → Eliminar…**, usando `self._report_move(...)`.
- `core/dson.py` habilita la eliminación a cuarentena de **morphs `.dsf`** bajo `data/…/Morphs/` (`is_daz_morph_path`, `is_quarantinable_daz_path`) y amplía el análisis de dependencias para cruzar también **fórmulas ERC** (`output`, `parent` y URLs con prefijo de nodo como `Genesis8Female:/data/…`), manteniendo protegidas geometrías y `Runtime/`.
- Personalizar incorpora el botón **`Restaurar…`** (con contador y diálogo `PersonalizarRestoreDialog`) para deshacer cuarentenas en un clic sin cambiar de pestaña.
- Al eliminar o restaurar, DAZ Studio actualiza **únicamente las carpetas afectadas** en Content Library mediante `oPane.updateContainer(aIdPath)` (sin recargar toda la biblioteca ni cambiar tu carpeta actual).

## Personalizar: Eliminar… (a cuarentena reversible) — 15 de diciembre de 2026

- Personalizar (`ui/asset_customization.py`) activa la selección múltiple (`Ctrl`/`Shift` o carpetas modificables) y la operación **`Eliminar…`** con análisis de dependencias en segundo plano entre **todos los productos registrados**.
- `core/dson.py` incorpora `sidecar_thumbnail_paths()` y `plan_product_quarantine()` para proteger automáticamente rutas en `data/` y `Runtime/`, archivos compartidos y archivos referenciados por cualquier otro `.duf`/`.dsf` restante, incluir miniaturas laterales (`.duf.png`, `.png`, `.tip.png`) y detectar en cadena recursos exclusivos huérfanos (`DUF → data/*.dsf → Runtime/Textures/*`) como casilla opcional en el diálogo de confirmación.
- `core/manager.py` añade `quarantine_product_files()` y amplía `restore_quarantine()` para sincronizar `AssetDatabase` (`Manifest.dsx` y `metadata.json`), `PRODUCTS` y `BASE` tanto al enviar a cuarentena como al restaurar desde la pestaña **Cuarentena**.
- Se amplían las pruebas en `tests/test_dson.py` (+2), `tests/test_install_transactions.py` (+1) y `tests/test_qt_main_window.py` (+1 y actualización de operaciones).

## Refinamiento de Personalizar y dependencias DSON — 15 de diciembre de 2026

- `core/dson.py` incorpora `is_protected_daz_path()`, `normalize_dson_reference()`, `resolve_dson_references()` y `build_product_dependency_graph()` para resolver URLs DSON a rutas físicas de la biblioteca, distinguir raíces protegidas (`data/` y `Runtime/`) y calcular dependencias salientes/entrantes.
- Personalizar (`ui/asset_customization.py`) muestra un banner visible cuando se alcanza el límite de 20.000 archivos (con recuento de archivos y productos omitidos) y amplía la ficha de detalles con la zona DAZ y el estado resuelto de cada dependencia (`[OK]`, `[AUSENTE]`, `[EXTERNA]` y marca de ruta protegida).
- Se amplían las pruebas en `tests/test_dson.py` (+4) y `tests/test_qt_main_window.py` (+2).
- La vista permanece en solo lectura; la siguiente fase implementará **Eliminar… (a cuarentena reversible)** apoyándose en este grafo de dependencias.

## Corrección del bloqueo de pruebas Qt en CI — 15 de diciembre de 2026

- Se corrige el bloqueo indefinido de `test_saved_tab_order_keeps_each_page_attached_to_its_label` en modo `offscreen` (Windows CI y Linux): ahora espera a que termine el refresco en segundo plano (`_wait_for_idle`) antes de cerrar la ventana, evitando el diálogo modal bloqueante de `closeEvent`.
- Se aíslan las rutas de datos locales en `test_settings_change_library_updates_dialog_and_window` para que ejecutar la suite nunca escriba en `daz_manager_datos/`.
- Se añade `timeout-minutes: 10` al job `tests` en `.github/workflows/ci.yml`.

## Repositorio nuevo limpio «Yagih Daz Manager» — 15 de diciembre de 2026

- El proyecto pasa a llamarse «Yagih Daz Manager» en la interfaz, el lanzador, el README y la documentación; los identificadores internos de datos se mantienen por compatibilidad.
- Se añade la licencia MIT (`LICENSE`).
- Se incorpora `archive/original-tkinter/` como respaldo de emergencia (sin datos personales ni `stable-baseline`), con avisos de que solo debe usarse si la versión actual se rompe.
- Se actualiza el README con las seis secciones actuales (incluida Personalizar y la página Biblioteca de Configuración) y el empaquetado/CI verifican `LICENSE` y el archivo de emergencia.
- Base limpia con commit inicial único; pendiente de subir a GitHub y validar CI en Windows.

## Pulido de interfaz: botones, Configuración, Personalizar y F5 — 15 de diciembre de 2026

- Se unifica la altura de los botones de texto (34 px) y Personalizar usa `InteractiveButton` con estilo `AccentButton`; el engranaje conserva 42 × 40 px.
- La ruta de la biblioteca y el botón «Cambiar…» se trasladan de la barra superior a una página «Biblioteca» dentro de Configuración.
- Configuración aumenta el tamaño del texto (10–12 pt) y el ancho de la lista de categorías.
- Personalizar carga los productos automáticamente al abrir la pestaña, el botón pasa a «Recargar» (siempre utilizable) y se refresca al cambiar los productos.
- Se añade en Personalizar la sección deshabilitada «Operaciones de personalización · próximamente».
- F5 (Actualizar) refresca las seis pestañas, incluidas Detección manual, Texturas y Personalizar; las operaciones de Detección manual y Cuarentena refrescan sus listas aunque no estén visibles.
- Se añaden pruebas Qt para todos estos puntos y se registra en `ACUERDOS_Y_PLAN_TECNICO.md` (16.40) la lista de fallos similares pendientes.

## Explorador inicial de personalización de assets — 15 de diciembre de 2026

- Se añade una pestaña independiente «Personalizar» para explorar archivos DUF/DSF de la biblioteca.
- Se incorpora un lector DSON de solo lectura, miniaturas laterales DAZ, filtro, tamaños y panel de detalles.
- Se corrige un error de sintaxis en el panel de errores y se amplía la detección de referencias a rutas Windows.
- No se añaden dependencias externas ni operaciones de modificación/eliminación.

# Historial de cambios

## Cierre de sesión y planificación de investigación DAZ Studio — 15 de diciembre de 2026

- Se registra el rechazo de la prueba visual Fluent y el restablecimiento de la rama al estado anterior al experimento.
- Se establece que la siguiente sesión será de investigación técnica sobre la documentación oficial de DAZ Studio, sin implementar cambios hasta revisar y presentar los hallazgos.


## Configuración: panel adaptado a la ventana y engranaje ampliado — 14 de diciembre de 2026

- El panel se limita al área cliente de la ventana principal con margen de 50 px y sigue su movimiento/redimensionamiento.
- Ventanas pequeñas usan tamaño adaptable y desplazamiento para conservar acceso a los controles.
- El icono Lucide `settings` aumenta a 24 px; su botón pasa a 42 × 40 px. La rotación se mantiene en 60°.
- Se añaden pruebas geométricas para acoplamiento izquierdo/derecho, recorte parcial, segundo monitor, ventana pequeña y seguimiento de la ventana.


## Configuración: rotación de engranaje de 60° — 14 de diciembre de 2026

- El icono oficial Lucide `settings` avanza 60° al abrir y vuelve a 0° al cerrar.
- Se actualiza la prueba de regresión para verificar el nuevo ángulo.
- La duración (260 ms), el tamaño del icono (18 px) y la escala de la interfaz no cambian en esta modificación.


## Mensaje de traspaso entre sesiones — 14 de diciembre de 2026

- Se registra como acuerdo (sección 16.29) que, al terminar cada sesión, Claude envía al usuario un mensaje listo para pegar con todo lo necesario para la siguiente.
- `docs/ENTORNO_DE_DESARROLLO.md` incorpora el paso de cierre, la lista de contenido obligatorio y una plantilla.
- No cambia el código ni el comportamiento de la aplicación.

## Herramientas de desarrollo y registro de la prueba manual — 14 de diciembre de 2026

- Nueva rama `chore/dev-environment-handoff` con `tools/dev/` (preparación del entorno, lanzador de pruebas con límite de tiempo, estado de CI por commit, empaquetado verificado y renderizado de iconos), `requirements-dev.txt` y `docs/ENTORNO_DE_DESARROLLO.md`.
- El documento maestro registra el resultado de la prueba manual: icono validado, rotación acordada de 60° y error del panel de Configuración, que se dimensiona con el monitor y no con la ventana del programa. Ninguno de los dos cambios de código está implementado todavía.
- No cambia el comportamiento de la aplicación ni sus requisitos de ejecución.

## Corrección del icono de Configuración — 14 de diciembre de 2026

- El icono del botón de Configuración no coincidía con Lucide `settings`: su path SVG había sido dibujado a mano y se veía como un hexágono deformado. Se sustituyó por la geometría oficial de Lucide (`lucide-static` 1.91.0, licencia ISC).
- El icono se renderiza ahora a 4× de resolución con suavizado y `devicePixelRatio`, de modo que se ve nítido en pantallas normales y de alta densidad.
- La rotación se dibuja dentro de un lienzo de tamaño fijo. Antes se rotaba el pixmap y su caja crecía hasta √2 a 45°, por lo que Qt lo reducía y el engranaje se encogía durante la animación.
- Se mantienen el giro de 45° en sentido horario al abrir y el regreso a 0° al cerrar.
- Se añadieron pruebas de regresión: geometría oficial, lienzo fijo durante la rotación, simetría de seis dientes y tamaño de icono estable en el botón.

## Correcciones del panel de Configuración — 14 de diciembre de 2026

- Se corrigió la detección de clic exterior usando coordenadas globales: los botones, selectores, pestañas y demás controles internos ya no deben cerrar el panel.
- El panel ocupa casi toda el área disponible del monitor y deja un margen exterior de 32 px para poder cerrarlo con un clic fuera.
- Se conserva el icono Lucide `settings`; su animación ahora gira 45° en sentido horario al abrir y vuelve a 0° al cerrar, sin una vuelta completa.
- Se mantienen la expansión desde el icono, el botón X, el cierre con Escape/clic exterior y todos los controles de configuración.
- Se añadieron pruebas de regresión para clics internos/externos, tamaño del panel y ángulo de rotación.

## Menú desplegable de configuración — 14 de diciembre de 2026

- Se sustituyó la ventana independiente por un panel flotante anclado al icono Lucide.
- Se añadieron el botón X y el cierre por clic exterior o Escape.
- Los cambios se aplican con «Guardar» y se descartan al cancelar o cerrar desde fuera.
- El retardo de vistas previas admite de 0,5 a 5 segundos en incrementos de 0,5 segundos.

## Rediseño de vistas previas — 14 de diciembre de 2026

- Se sustituyó el popup pequeño anclado a la fila por una ventana flotante de 280 px que sigue el cursor, con offset y ajuste a los bordes del monitor.
- Se añadió transición de 140 ms y cambio de imagen en el mismo lugar.
- El retardo configurable admite de 0,5 a 5 segundos en incrementos de 0,5 segundos.
- Se incorporó en Configuración la selección entre mantener la imagen anterior durante el retardo del siguiente producto u ocultarla hasta que la nueva esté lista.
- Se elevó la copia derivada a 512 × 512 px y calidad JPEG 85 por defecto; tamaño, resolución, calidad y caché siguen siendo configurables.
- Se añadieron pruebas de preferencias, retardo mínimo, modos de transición, resolución y seguimiento del cursor.
- La suite y CI aún deben ejecutarse/confirmarse en Windows antes de validar esta iteración.

## Configuración y vistas previas de productos

- El engranaje de la esquina superior derecha abre el menú flotante de Configuración, con cierre exterior y animación de expansión/contracción.
- Las pestañas quedan bloqueadas por defecto y se pueden desbloquear desde Configuración; también se puede restaurar el orden inicial.
- Se añadieron preferencias para retardo, tamaño, compresión y caché de vistas previas, geometría de ventana, resumen de instalación y avisos de cuarentena por biblioteca.
- Productos permite asignar, reemplazar y quitar manualmente una imagen de vista previa. La copia JPEG se guarda en los datos locales de la biblioteca, con resolución configurable (512 × 512 px por defecto) y sin modificar el original.
- La vista previa flotante sigue el cursor, respeta los límites del monitor y aparece después de un retardo configurable cuyo mínimo es 2 segundos.
- Configuración permite comparar dos comportamientos al cambiar de producto: mantener la imagen anterior durante la espera u ocultarla hasta que aparezca la siguiente.
- Tamaño visible (280 px), resolución, calidad JPEG (85) y caché (32 MB) son configurables. La caché puede vaciarse sin borrar las imágenes asignadas.

## Cambios preparados en la rama de desarrollo

- «Quitar de la librería» desde Instalar ZIP: eliminación directa de archivos nuevos, restauración de originales reemplazados y limpieza automática de la lista si la operación termina correctamente.
- «Desinstalar» desde Productos: envío a cuarentena de archivos nuevos intactos, tanto en assets en prueba como conservados; restauración de originales reemplazados.
- La eliminación directa de paquetes legacy verifica que sus rutas no estén protegidas por AssetDatabase.
- Al desinstalar se solicita refrescar Content Library en DAZ Studio si hay una instancia abierta.
- Se evita iniciar tareas duplicadas al actualizar la vista Productos y la lista de ZIP.
- Se añadió al documento maestro el diseño pendiente del historial de assets instalados y retirados porque no gustaron. No se implementó todavía.

### Corrección de pestañas y purga de componentes antiguos

- Se corrigió la restauración del orden personalizado: bloquear las señales de `QTabBar` impedía que `QTabWidget` reordenara también las páginas internas. Ahora se conservan asociadas las etiquetas y sus contenidos.
- Se añadió una prueba de regresión que reproduce el orden visible en la captura y comprueba la identidad de cada página.
- Se retiraron las capturas antiguas, la interfaz Tkinter duplicada, sus lanzadores y el archivo de código redundante. PySide6 queda como única interfaz distribuida.
- Se actualizaron README, documentación de GUI y CI para reflejar la estructura vigente. Los snapshots anteriores siguen disponibles en el historial de Git.

Este registro documenta las iteraciones principales, los problemas detectados y las correcciones aplicadas. Los PR enlazados son cambios de desarrollo integrados; **no representan por sí mismos Releases oficiales**.

## Versión original — Tkinter

**Snapshot:** [commit `67eae2b`](https://github.com/YagiSenpai/Daz-Manager/commit/67eae2beaaebd9574bf18d2843abfe96cc5f1f36) · 3 de diciembre de 2026.

- Primera versión del gestor con interfaz Tkinter.
- El snapshot fuente puede recuperarse desde el historial de Git; la copia redundante ya no forma parte de la rama activa.
- El respaldo es solo de código: no debe utilizarse para distribuir datos de bibliotecas ni paquetes de assets.

## PySide6 / Dracula UI — versión visual inicial

**Integración inicial:** [PR #1](https://github.com/YagiSenpai/Daz-Manager/pull/1) · 4 de diciembre de 2026.

- Migración de la interfaz a PySide6 manteniendo los cinco flujos originales: Instalar ZIP, Detección manual, Productos, Cuarentena y Texturas.
- Se mantuvo `core/manager.py` como motor de operaciones.
- Se corrigió la comprobación inicial de cuarentena para evitar calcular recursivamente el tamaño de todos sus archivos durante el arranque.

### Correcciones posteriores

| Fecha | Iteración | Problema observado | Corrección |
|---|---|---|---|
| 4 dic 2026 | [PR #2](https://github.com/YagiSenpai/Daz-Manager/pull/2) | Análisis ZIP repetía lecturas completas de CRC y leía dimensiones de texturas incluso en modo Originales. | Caché de CRC validada por metadatos del archivo y análisis de texturas bajo demanda. Se normalizó la llamada de callbacks Qt. |
| 4 dic 2026 | [PR #3](https://github.com/YagiSenpai/Daz-Manager/pull/3) | La caché local de CRC podía quedar dentro del repositorio. | Se añadieron patrones de exclusión para los archivos temporales de caché. |
| 4 dic 2026 | [PR #4](https://github.com/YagiSenpai/Daz-Manager/pull/4) | Con ZIP totalmente instalado, el botón parecía activo aunque no hubiera nada que copiar. | Estilo deshabilitado explícito y mensaje que explica que todos los archivos ya existen iguales. |
| 4 dic 2026 | [PR #5](https://github.com/YagiSenpai/Daz-Manager/pull/5) | Los botones no daban respuesta contextual al pasar el puntero. | Cursor de mano en botones habilitados y cursor normal en controles deshabilitados. |

## En desarrollo — DSX e instalación transaccional

**PR #7:** [DSX e instalación transaccional con respaldo y rollback](https://github.com/YagiSenpai/Daz-Manager/pull/7) · 4 de diciembre de 2026.

- Reconoce Manifest.dsx y Supplement.dsx de control solo en la raíz del ZIP; conserva DSX anidados en Runtime/Support.
- Interpreta Manifest.dsx como XML y limita el soporte a ACTION=Install con TARGET=Content. Los tipos Software, Plugin y acciones/destinos no soportados se bloquean.
- Guarda ProductName, GlobalID, ProductStoreIDX, ProductFileGuid, ProductTags e InstallTypes disponibles en el registro del producto.
- Incorpora un manifiesto propio por instalación, con hash del ZIP, hashes de origen/instalación, estados por archivo y rutas de respaldo.
- Sustituye los originales solo después de copiar y verificar todos los respaldos requeridos del paquete.
- Escribe archivos temporales y registra cada commit. Ante fallos, revierte archivos nuevos y restaura originales; preserva modificaciones externas y archivos compartidos.
- BASE permanece sin cambios durante «En prueba». Se actualiza al conservar y se ajusta al retirar un producto conservado.
- La reducción/restauración interna de texturas actualiza los hashes del diario y no adelanta BASE en productos de prueba.
- La interfaz PySide6 utiliza el nuevo flujo para instalar, conservar y desinstalar productos.

**Validación automatizada actual:** CI de Windows/Python 3.12 aprobada sobre el commit `6e2bf4e`; compilación correcta y 43/43 pruebas superadas. La suite usa ZIP sintéticos temporales y cubre análisis DSX, nombres comerciales, interfaz y pestañas reorganizables, árboles contraídos, respaldos, rollback, conflictos y archivos compartidos.

### Ajustes de interfaz y mantenimiento del repositorio

- El nombre comercial del producto se muestra en la interfaz cuando existe en `Supplement.dsx` o en `Runtime/Support/*.dsx`; los identificadores internos permanecen como claves para las operaciones.
- Los árboles quedan contraídos por defecto y se expanden manualmente.
- Las pestañas son reorganizables y el orden queda guardado en la configuración local. El orden inicial conserva la prioridad funcional de las cinco secciones.
- Productos prioriza «En prueba», luego «Conservado» y, por último, registros históricos sin estado.
- Los iconos quedan limitados a las cinco pestañas superiores; los botones de acción usan exclusivamente etiquetas de texto.
- Se adopta **Catppuccin Mocha** como tema activo y **Lucide Outline** como única familia de iconos de navegación. Los cinco iconos SVG se renderizan localmente, sin descargas ni dependencias externas adicionales; solo aparecen en las pestañas superiores y el activo usa el acento malva.
- Se retiran del repositorio archivos de estado de una biblioteca concreta, archivos de inventario, paquetes DAZ reales usados como muestras, la librería sombra, una instantánea duplicada con bytecode y lanzadores redundantes. Los tests usan paquetes sintéticos generados en memoria temporal.

Esta iteración sigue en revisión y no representa una Release oficial. Falta probar la instalación y restauración en una biblioteca DAZ real, además de validar junctions y paquetes DAZ de distintos tipos. Los respaldos se conservan vinculados al manifiesto de cada instalación.


## Criterio de mantenimiento

- `main` es la rama principal y la fuente recomendada para descargar el programa.
- Las correcciones se incorporan a `main` después de pasar las pruebas automatizadas.
- Las iteraciones con problemas se documentan aquí y en su Pull Request; no se conservan como versiones de descarga recomendadas.
- Una Release oficial se publicará solo cuando se haya validado el comportamiento de la versión estable en una biblioteca DAZ real.

## Incidencia detectada — estructura de paquetes y gestión de metadatos

**Detección:** 10 de diciembre de 2026 · Rama afectada: `fix/dsx-root-manifest-handling` · PR #7.

### Problemas observados
- Se reportaron paquetes ZIP cuyos archivos no terminan en las carpetas DAZ esperadas.
- Se reportaron paquetes con imágenes independientes que provocan fallos durante la instalación. La muestra examinada en esta sesión no reprodujo por sí sola ese segundo fallo; no debe generalizarse ni excluirse contenido gráfico por extensión, ya que PNG/JPG pueden ser miniaturas o texturas legítimas.
- La muestra «Face in trouble for G9, G8f, G8.1f» contiene una carpeta contenedora de producto y una raíz `My Library/` con `People/`, `Runtime/` y `data/`. El análisis de rutas debe reconocer esa raíz de biblioteca sin instalarla como subcarpeta literal ni perder la estructura interna. La asignación de contenido ambiguo debe poder revisarse manualmente.

### Acuerdos nuevos
- Todo asset instalado por Daz-Manager tendrá registros internos propios, no solo los paquetes que carezcan de metadatos DAZ.
- El modelo tomará como referencia conceptual la estructura y los campos de `Manifest.dsx` y `Supplement.dsx` de DAZ Studio/DIM.
- Cada registro identificará el producto y enumerará los archivos realmente gestionados, sus rutas de destino, estados, tamaños y hashes, así como los respaldos y las relaciones de uso compartido que correspondan.
- Los registros se almacenarán dentro del directorio de datos de Daz-Manager, en una subcarpeta dedicada a la base de assets; no se mezclarán con el contenido de la biblioteca DAZ.
- Los metadatos originales del fabricante, cuando existan, se conservarán como fuente de información. Los archivos internos generados por Daz-Manager deberán distinguirse claramente de los oficiales y no atribuirse al fabricante.
- El registro interno será la fuente de verdad para conservar, verificar, reparar y desinstalar assets gestionados. El ZIP de origen se utilizará para analizar o recuperar contenido, no como única referencia para decidir qué borrar.
- La desinstalación deberá respetar archivos preexistentes idénticos, archivos modificados externamente, respaldos y archivos compartidos por otros productos. No se eliminará un archivo mientras siga siendo necesario para otro asset registrado.
- Cuando la estructura del ZIP no permita determinar un destino seguro, Daz-Manager mostrará una asignación manual y una vista previa antes de instalar. La estructura `My Library/` se tratará como posible raíz de contenido, no como destino final por sí misma.

### Estado
La rama actual queda marcada como **afectada por una incidencia de resolución de rutas/estructura de paquetes**. Se continuará desde una nueva rama derivada de su último commit, conservando esta rama y su PR como referencia histórica. La nueva implementación deberá ampliar los registros por asset y corregir el análisis de raíces antes de considerarse validada.

No se considera resuelto el caso de imágenes independientes hasta disponer de un ZIP que reproduzca el error y una prueba automatizada que lo cubra.

## En desarrollo — AssetDatabase y resolución de raíces DAZ

**Rama:** `feat/asset-manifest-registry` · Derivada de la rama marcada con incidencia.  
**Validación automatizada:** CI Windows/Python 3.12 aprobada en el commit `ad6cf570a912d90cc6aaf5a483161ba3113656e2`; compilación y suite de pruebas completadas correctamente.

### Registro central por asset
- Se crea `daz_manager_datos/AssetDatabase/<installation_id>/` para cada asset que Daz-Manager instala y registra, incluidos los assets añadidos mediante Detección manual.
- Cada registro contiene `Manifest.dsx`, `Supplement.dsx` y `metadata.json`.
- Los DSX internos siguen la estructura de referencia de DAZ para inventariar el contenido y describir el producto. Se identifican como generados por Daz-Manager y nunca se copian a la biblioteca DAZ ni se presentan como metadatos oficiales del fabricante.
- `metadata.json` complementa los DSX con estados, hashes, tamaños, archivos propios o idénticos, referencias a respaldos y metadatos originales del paquete.
- El diario transaccional JSON se conserva para el seguimiento de commits y recuperación; AssetDatabase es la fuente de verdad para conservar, desinstalar, restaurar, consultar dependencias compartidas y sincronizar hashes. Si falta el registro central de un asset gestionado, se bloquea el borrado en lugar de recurrir al diario como permiso.
- Al conservar o revertir un asset, el estado del registro central se sincroniza con la operación.

### Archivos compartidos
- Se detectan dependencias compartidas consultando AssetDatabase.
- Si un asset que instaló originalmente un archivo se retira mientras otro asset registrado lo utiliza, se transfiere la propiedad al asset dependiente.
- Cuando el archivo original había sido reemplazado, también se transfiere la referencia al respaldo para que la desinstalación posterior pueda restaurarlo.
- Se agregaron pruebas para verificar que un archivo compartido no se pierda ni quede sin propietario después de retirar el primer producto.

### Análisis de paquetes
- Se reconoce `My Library/` como marcador de raíz DAZ, incluso dentro de una carpeta contenedora de producto.
- Se eliminan los envoltorios `My Library`, `Content` y una carpeta de producto reconocible sin instalarlos literalmente en la biblioteca.
- Se evita instalar imágenes sueltas externas a la raíz de contenido, conservando PNG/JPG ubicados dentro de rutas DAZ como miniaturas y texturas.
- El análisis de metadatos de `Runtime/Support/*.dsx` también reconoce la estructura bajo `My Library`.

### Pendiente
- La GUI permite asignar manualmente el destino final de carpetas ambiguas, con validación para impedir destinos fuera de la biblioteca DAZ.
- Obtener un ZIP que reproduzca el fallo específico de imágenes independientes y añadir una prueba de regresión para ese caso.
- Validar con paquetes DAZ reales y una biblioteca real antes de considerar estable la iteración.
- No se ha integrado en `main` ni se ha publicado una Release.


## En desarrollo — consistencia de AssetDatabase y separación por biblioteca

**Rama:** `fix/asset-registry-consistency` · Derivada de `feat/asset-manifest-registry`.  
**PR de referencia:** PR #9 permanece abierto en borrador; esta rama no se integra en `main`.

### Correcciones funcionales
- La retirada desde la pestaña ZIP identifica instalaciones gestionadas mediante el SHA-256 del paquete y ejecuta su rollback transaccional. Si el ZIP no coincide pero sus rutas siguen gestionadas por AssetDatabase, bloquea la retirada por cuarentena para evitar registros huérfanos.
- `forget()` ya no puede retirar del índice las rutas que sigan vinculadas a AssetDatabase.
- Detección manual excluye los archivos nuevos y modificados que ya están vinculados a productos registrados. `register_manual_asset()` rechaza rutas duplicadas antes de crear otro registro.
- La instalación vuelve a validar el hash real de los archivos mostrados como idénticos. Si el destino cambió desde la vista previa, detiene la operación en lugar de confiar en el estado anterior.
- Las selecciones de varios ZIP detectan destinos duplicados sin distinguir mayúsculas/minúsculas y bloquean la instalación de la selección completa.
- BASE, productos, cuarentena, diarios, respaldos y AssetDatabase se separan en `daz_manager_datos/libraries/<id>/`. Una migración única traslada los datos históricos al espacio de la primera biblioteca configurada; cambiar de biblioteca conserva los datos de ambas.
- Al iniciar, la GUI detecta diarios interrumpidos y ofrece un rollback explícito, con verificación de hashes y protección de cambios externos. Las operaciones interrumpidas durante «Conservar» quedan para revisión manual.
- La transferencia de propiedad de archivos compartidos admite reintentos después de una escritura parcial. Si no se puede completar, el archivo y el respaldo se conservan y la reversión queda marcada como incompleta.

### Pruebas añadidas
- Detección manual y registro duplicado.
- Archivo modificado después de una vista previa «idéntico».
- Protección de AssetDatabase frente a `forget()`.
- Identificación de paquetes por hash y retirada transaccional.
- Recuperación de transacciones interrumpidas.
- Aislamiento de bibliotecas y migración de datos históricos.
- Transferencia compartida con fallo parcial y reintento.
- Conflictos de destinos entre ZIP con nombres comerciales iguales o distintos.

### Pendiente
- **CI confirmada:** Windows/Python 3.12 aprobó compilación y 71 pruebas en el commit `7dfbfd1` (13 dic 2026).
- Validar con paquetes DAZ reales, una biblioteca real y junctions de Windows.
- Reproducir el fallo reportado de imágenes independientes.
- Optimizar instalaciones pesadas y desarrollar después el inventario de solo lectura.

Esta iteración no está integrada en `main` ni publicada como Release.


## 15 de diciembre de 2026 — Explorador de personalización de assets

- Se añade una pestaña independiente **Personalizar**.
- Primera fase de solo lectura: búsqueda de archivos DUF/DSF, lectura DSON en JSON o zlib, resumen de metadatos/referencias y miniaturas laterales DAZ.
- Se reconocen las variantes de miniatura .duf.png / .dsf.png y .png.
- Se incorpora core/dson.py y ui/asset_customization.py; no se añaden dependencias externas.
- No se habilitan todavía movimientos, renombrados ni eliminaciones. La siguiente fase requiere completar el mapa de dependencias y probarlo con assets reales.


## 15 de diciembre de 2026 — Personalizar organizado por Productos

- Se corrige la vista previa inicial: Personalizar ya no recorre toda la biblioteca ni mezcla todos los archivos DUF/DSF en una lista plana.
- La pestaña recibe los productos registrados desde Productos, conserva sus nombres comerciales y su orden, y agrupa los archivos DSON dentro de cada producto.
- Solo se consultan las rutas registradas en el producto; los archivos sueltos no registrados quedan fuera.
- Los nodos de producto permanecen contraídos inicialmente; las miniaturas y los detalles se cargan al seleccionar un archivo.
- Se valida que las rutas sean relativas y no escapen de la biblioteca; se omiten enlaces simbólicos.
- Se mantiene el modo de solo lectura hasta validar el modelo de dependencias y la interacción de personalización.
- Añadidas pruebas de aislamiento de productos y exclusión de archivos no registrados.
- Pendiente: CI Windows/Python 3.12 y revisión visual del usuario. Esta versión es una preview, no una aprobación definitiva.


## 15 de diciembre de 2026 — Jerarquía de subcarpetas en Personalizar

- Se corrige el árbol de Personalizar para conservar las rutas originales: producto → carpetas anidadas → archivos DUF/DSF.
- Las carpetas se crean una vez por producto y solo aparecen si contienen archivos DSON registrados; no se muestran directorios vacíos.
- Se mantiene el alcance actual de solo DUF/DSF, la organización y el orden de Productos y el modo de solo lectura.
- El filtro ahora busca de forma recursiva por nombre o ruta, revela los ancestros de las coincidencias y expande las ramas necesarias.
- La selección de una carpeta muestra su ruta; la selección de un archivo conserva los detalles DSON y la miniatura.
- Se amplían las pruebas de GUI para la jerarquía anidada, los archivos registrados y el filtrado recursivo.
- Pendiente de CI Windows/Python 3.12 y revisión visual en Windows. La vista previa aún no está aprobada definitivamente.


## 15 de diciembre de 2026 — Corrección de pruebas de CI y mejoras en Personalizar

- Se corrigen las dos pruebas de pestañas en `tests/test_qt_main_window.py` que provocaban el fallo de CI en Windows desde la incorporación de la pestaña **Personalizar**.
- Se añade **Personalizar** al orden predeterminado en `_restore_default_tab_order()`.
- En el árbol de subcarpetas de **Personalizar**, las carpetas ahora se ordenan siempre antes que los archivos dentro del mismo nivel, y el encabezado indica `Producto / carpeta / archivo`.
- Al abrir **Personalizar** sin productos cargados (por ejemplo, tras cambiar de biblioteca), se solicita automáticamente la carga de registros desde **Productos**.
- Se mantiene el modo de solo lectura y la prueba de subcarpetas se amplía para validar el orden carpetas-antes-que-archivos.


## 15 de diciembre de 2026 — Auditoría de salud del proyecto (solo lectura)

- Se audita el commit `ca79d50` (versión del ZIP entregado): fortalezas del motor transaccional, deuda de estructura (dos archivos de 4.842 y 3.263 líneas), cobertura asimétrica de pruebas, riesgos puntuales (descompresión DSON sin límite de salida, bloqueo breve de UI con `tasklist`, 26 `except: pass`) y código CLI heredado.
- Se revisan las 8 ramas del remoto: 5 ya están incluidas en la rama activa; solo `cleanup/repository-housekeeping` y `arena/2240d374-daz-manager` no aportan trabajo nuevo.
- Sin cambios de código; se registra en la sección 16.38 del documento maestro el plan recomendado en 4 fases (CI verde, pulir Personalizar, dividir módulos, endurecer DSON y después diseñar operaciones).


## 15 de diciembre de 2026 — Limpieza de código obsoleto y retirada del CLI heredado

- Se eliminan 3 funciones sin uso de `core/manager.py` (`install_entries`, `product_locations`, `products_in_trial`) y el menú CLI heredado (14 funciones, `MENU` y punto de entrada de consola), reduciendo `core/manager.py` en 420 líneas.
- Se retira el adaptador `daz_manager.py`; `daz_manager_qt.py` queda como único punto de entrada.
- Se eliminan 3 pruebas duplicadas (78 líneas) en `tests/test_install_transactions.py`.
- Se actualizan `tests/test_project_structure.py`, `.github/workflows/ci.yml`, `tools/dev/build_zip.py` y `README.md`.
