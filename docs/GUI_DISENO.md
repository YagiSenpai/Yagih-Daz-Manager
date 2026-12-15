# Diseño de la interfaz gráfica de Yagih Daz Manager

**Estado:** seis secciones funcionales implementadas en PySide6 (incluida «Personalizar» en modo de solo lectura); pendiente validación final en Windows y biblioteca DAZ real.  
**Dirección visual:** minimalista y amigable, con Catppuccin Mocha como tema activo y Lucide Outline para la navegación.

## 1. Objetivo

Yagih Daz Manager debe poder utilizarse sin conocimientos técnicos. La interfaz no
debe obligar al usuario a entender términos internos de DAZ Studio ni del motor.

Prioridades:

1. Que las tareas habituales se entiendan a la primera.
2. Conservar las funciones originales que ya resultan útiles.
3. Evitar errores y explicar qué ocurrirá antes de una operación delicada.
4. Mantener una interfaz rápida y con un consumo de memoria controlado.
5. Mostrar opciones avanzadas solo cuando sean relevantes.

## 2. Tecnología y apariencia

- **PySide6 con Qt Widgets.**
- Tema activo **Catppuccin Mocha**:
  - Base/fondo: `#1e1e2e`
  - Mantle/superficie: `#181825`
  - Surface 0/bordes: `#313244`
  - Texto: `#cdd6f4`
  - Texto secundario: `#a6adc8`
  - Cian cielo: `#89dceb`
  - Verde: `#a6e3a1`
  - Naranja melocotón: `#fab387`
  - Rosa: `#f5c2e7`
  - Malva: `#cba6f7`
  - Rojo: `#f38ba8`
  - Amarillo: `#f9e2af`
- Tipografía de referencia: Consolas, con sustitución del sistema si no está disponible.
- No usar fondos animados, transparencias ni adornos que no ayuden a completar una tarea.
- Los únicos iconos de navegación deben aparecer en las cinco pestañas superiores. Los botones de acción usan texto sin iconos. Las miniaturas de assets son vistas previas y no forman parte del sistema de iconografía.

## 2.1. Alternativas visuales en evaluación

Catppuccin Mocha es el tema activo elegido para esta iteración. Las demás paletas permanecen como referencias visuales; todavía no existe un selector de temas.

| Tema | Fondo | Superficie | Texto | Acentos |
|---|---|---|---|---|
| **Catppuccin Mocha (activo)** | `#1e1e2e` | `#181825` | `#cdd6f4` | Malva `#cba6f7`, azul `#89b4fa`, teal `#94e2d5` |
| **Dracula** | `#282a36` | `#21222c` | `#f8f8f2` | Púrpura `#bd93f9`, cian `#8be9fd`, rosa `#ff79c6` |
| **Tokyo Night** | `#1a1b26` | `#24283b` | `#c0caf5` | Azul `#7aa2f7`, violeta `#bb9af7`, cian `#7dcfff` |
| **Nord** | `#2e3440` | `#3b4252` | `#eceff4` | Hielo `#88c0d0`, azul `#81a1c1`, acero `#5e81ac` |
| **One Dark** | `#282c34` | `#21252b` | `#abb2bf` | Azul `#61afef`, violeta `#c678dd`, verde `#98c379` |
| **Gruvbox Dark** | `#282828` | `#3c3836` | `#ebdbb2` | Amarillo `#fabd2f`, verde `#b8bb26`, rojo `#fb4934` |

### Estilos de iconos para las pestañas

- Se adopta **Lucide Outline**: trazo uniforme, geometría sencilla y apariencia ligera.
- Los iconos se renderizan a 20 px desde SVG embebido en el código, por lo que no requieren archivos externos, CDN ni paquetes adicionales.
- La pestaña activa utiliza el acento malva (`#cba6f7`); las inactivas usan texto secundario (`#a6adc8`).
- Mapeo fijo: `package-open` (Instalar ZIP), `scan-search` (Detección manual), `boxes` (Productos), `archive` (Cuarentena) e `image` (Texturas).
- No se mezclan familias ni se aplican iconos a botones de acción. Las miniaturas `.duf.png` continúan siendo vistas previas de assets.

## 3. Secciones principales

La GUI PySide6 organiza las seis secciones funcionales del programa:

1. **Instalar ZIP:** seleccionar o arrastrar ZIP, analizar su contenido, comparar archivos, revisar diferencias, instalar, sobrescribir de forma recuperable o quitar archivos a cuarentena.
2. **Detección manual:** crear/actualizar la BASE, comparar la librería, detectar nuevos archivos, conservarlos como producto o enviarlos a cuarentena.
3. **Productos:** ver productos registrados, aceptar productos en prueba, desinstalar con protección de archivos compartidos, consultar ubicación en Content Library, verificar restos, buscar archivos, limpiar carpetas pendientes y reducir/restaurar texturas.
4. **Cuarentena:** consultar carpetas y contenido, restaurar, eliminar definitivamente y vaciar elementos antiguos por antigüedad.
5. **Texturas:** escanear Runtime/Textures, estimar ahorro, reducir en su ubicación y permitir cancelar la operación.\n6. **Personalizar:** explorar archivos DUF/DSF de la biblioteca, leer su estructura DSON y mostrar las miniaturas laterales disponibles. En la primera fase es una herramienta de inspección de solo lectura; no mueve, renombra ni elimina archivos.

Los avisos de inicio sobre productos en prueba y cuarentena antigua se conservan.

## 4. Distribución visual

- Barra superior: título «Yagih Daz Manager» y botón de engranaje para abrir Configuración. La ubicación de la biblioteca y el botón «Cambiar…» están en la página «Biblioteca» de Configuración.
- Seis pestañas con nombres reconocibles. El orden inicial es Instalar ZIP, Detección manual, Productos, Cuarentena, Texturas y Personalizar; se pueden arrastrar para reorganizarlas y la preferencia queda guardada en la configuración local.
- Todos los botones de texto miden 34 px de alto; solo el engranaje (42 × 40 px) y el cierre de Configuración (34 × 34 px) difieren.
- F5 (Actualizar) refresca la pestaña activa en todas las secciones.
- Personalizar carga los productos automáticamente al abrir la pestaña, tiene un botón «Recargar» y una sección reservada «Operaciones de personalización · próximamente» con botones deshabilitados.
- Instrucciones breves al principio de cada sección; no bloques extensos que consuman demasiado espacio.
- Lista/árbol central para productos y archivos. Los productos y sus carpetas aparecen contraídos por defecto y solo se expanden mediante acción manual.
- La lista Productos muestra primero los assets «En prueba», después los «Conservados» y, al final, registros sin estado conocido. Dentro de cada grupo se ordena por nombre comercial.
- Panel lateral de detalles y ubicación en Daz Studio, contextual y ocultable.
- Barra inferior para estado, progreso y cancelación de tareas largas.

## 5. Vistas previas

Las vistas previas son **emergentes y bajo demanda**: ayudan a reconocer productos sin convertir el árbol en una galería ni añadir columnas permanentes que consuman espacio.

- Aparecen al mantener el puntero sobre la fila de un producto durante 2 segundos por defecto. El retardo es configurable.
- Si el puntero se mueve antes de completar el retardo, se cancela la vista previa. Al abandonar la fila, desaparece.
- La vista previa no cambia el alto de la fila, no desplaza el árbol y no requiere expandir ni seleccionar el producto.
- En la primera fase, cada producto recibe una imagen elegida manualmente por el usuario. Debe ser posible asignarla, reemplazarla y retirarla.
- La imagen asignada se copia a los datos locales de Daz-Manager y se conserva como derivado comprimido; no se modifica el archivo original ni se depende de que permanezca en su ruta fuente.
- Tamaño objetivo inicial: hasta 64 × 64 píxeles y compresión elevada para mantener el archivo derivado en pocos KB. El formato y calidad exactos se validarán con la biblioteca Qt disponible.
- No mostrar una imagen arbitraria ni cargar imágenes automáticamente en esta primera fase. La selección automática de una imagen DAZ representativa se diseñará después.
- Cargar y decodificar solo cuando sea necesario. Limitar la caché de memoria y permitir limpiar únicamente la caché regenerable.
- Si un producto no tiene imagen asignada o la imagen no puede leerse, la vista previa no se muestra y el resto de la interfaz continúa funcionando.

La vista previa emergente por producto se distingue de la vista lateral existente que muestra una imagen .duf.png al seleccionar un archivo concreto. La primera usa una imagen manual asociada al registro del producto; la selección automática de una imagen DAZ representativa queda para una fase posterior.
## 6. Rendimiento

- Mantener el motor de operaciones separado de la GUI.
- Ejecutar análisis ZIP, escaneos, comparación de BASE y operaciones de archivos fuera del hilo de la interfaz.
- Limitar la concurrencia de las tareas de interfaz.
- Utilizar listas/árboles con una cantidad de elementos controlada por vista.
- Evitar decodificar imágenes originales para mostrar vistas pequeñas.
- Dar estados claros de espera, finalización, error y cancelación.
- Evitar que dos operaciones de modificación de la librería se ejecuten simultáneamente.

El consumo de memoria y el tiempo de respuesta se medirán en el equipo de uso habitual.

## 7. Seguridad y continuidad

- PySide6 es la única interfaz activa y distribuida.
- Mantener la misma configuración y los datos locales de `daz_manager_datos/`; esa carpeta no se versiona ni se sustituye al actualizar.
- No cambiar la lógica de instalación/desinstalación salvo que una corrección sea necesaria y esté probada.
- Las acciones de riesgo deben conservar confirmaciones claras.
- La sobrescritura de archivos debe crear y verificar el respaldo selectivo vinculado al manifiesto de instalación.
- Los archivos compartidos por otros productos registrados deben respetarse.

## 8. Validación

Las pruebas automatizadas comprueban los cinco flujos, la asociación entre pestañas y páginas incluso después de restaurar un orden personalizado, y las operaciones de la GUI. La validación final de instalación y restauración en una biblioteca DAZ real sigue siendo independiente de estas pruebas. Los ajustes visuales y de rendimiento se evaluarán con capturas del equipo real.

## 9. Configuración

La ventana principal incluye un botón con icono Lucide settings en la esquina superior derecha, junto al selector de biblioteca. Abre una ventana independiente de Configuración; no añade otra pestaña a las cinco secciones existentes.

La ventana utiliza categorías a la izquierda y sus opciones a la derecha:

1. **Interfaz:** bloquear movimiento de pestañas (activado por defecto), permitir reorganizarlas cuando se desbloqueen, restaurar el orden predeterminado y recordar tamaño/posición de ventana. Catppuccin Mocha permanece como tema activo.
2. **Vistas previas:** activar/desactivar, retardo de aparición (2 segundos iniciales, ajustable entre 0,5 y 5 segundos), tamaño pequeño (objetivo 64 × 64), compresión elevada, límite de caché y limpieza de caché regenerable. La imagen se asigna manualmente a cada producto desde sus acciones.
3. **Instalación:** preferencias para confirmación de sobrescritura y resumen de resultados. Ningún ajuste puede desactivar respaldos, validación de ownership, seguridad de rutas o recuperación transaccional.
4. **Cuarentena:** antigüedad para avisos (30 días iniciales), avisos al iniciar y acceso a la carpeta. No hay borrado automático.
5. **Datos y mantenimiento:** abrir datos locales, consultar uso de espacio y limpiar solo cachés regenerables; mostrar versión.

Las preferencias de interfaz y comportamiento general son globales. Las asociaciones de imágenes y los ajustes propios de una biblioteca se conservan en su ámbito local. La carpeta daz_manager_datos/ no se incluye en el repositorio ni en los ZIP de actualización.

## 10. Personalizar assets (primera fase)

La pestaña **Personalizar** es independiente de los cinco flujos de administración existentes. Su primera versión permite:
- Examinar archivos DUF y DSF de la biblioteca seleccionada, sin modificarla.
- Leer DSON en texto JSON o en su variante comprimida con zlib.
- Mostrar datos descriptivos disponibles en asset_info y referencias de archivos detectadas.
- Buscar miniaturas laterales con ambos nombres admitidos por DAZ: archivo.duf.png / archivo.dsf.png y archivo.png.
- Mostrar la miniatura del archivo seleccionado en el panel de detalles.
- Limitar la lectura individual a 128 MiB y la exploración inicial a 20.000 archivos para evitar consumos descontrolados.

La pestaña no implementa todavía selección de componentes, cambios de carpetas, categorías ni eliminación. Antes de habilitar operaciones destructivas se debe completar el análisis de dependencias entre presets, geometrías, morphs, UV Sets, materiales y texturas, y validar con productos reales. Los archivos no reconocidos o referencias no resueltas nunca se eliminarán automáticamente.

La exploración se ejecuta en un hilo de trabajo separado. No añade dependencias nuevas: usa Python estándar y los componentes Qt ya incluidos en PySide6 Essentials.
