# Archivo histórico — solo para emergencias

Esta carpeta **no forma parte de la aplicación actual**. Se conserva únicamente como
**último recurso** para recuperar manualmente la biblioteca o los datos si algo se rompe
con la versión nueva.

## Uso permitido

- **Solo emergencia:** cuando la versión actual (PySide6) no arranque o una operación
  haya dejado la biblioteca en un estado que no se pueda resolver con Daz Manager.
- Antes de usar cualquier archivo de aquí, **haz una copia de seguridad** de
  `daz_manager_datos/` y de las carpetas de la biblioteca afectadas.
- No se da soporte ni se actualiza esta copia; no recibe correcciones ni funciones nuevas.

## Uso NO permitido

- No es la versión normal del programa. Para el uso diario usa siempre `iniciar_ventana.bat`
  y `daz_manager_qt.py` de la raíz del proyecto.
- No instales ni ejecutes estos scripts dentro de tu biblioteca DAZ.
- No copies configuraciones, bases ni registros de producto desde esta carpeta.

## Contenido

- `original-tkinter/`: primera versión Tkinter (motor, interfaz, lanzador y utilidad de
  reinicio de biblioteca). Solo código fuente, sin datos personales ni assets de terceros.
