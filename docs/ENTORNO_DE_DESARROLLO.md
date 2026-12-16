# Entorno de desarrollo y traspaso entre sesiones

Guía para empezar una sesión de trabajo sin perder tiempo. Complementa a `ACUERDOS_Y_PLAN_TECNICO.md`, que sigue siendo la fuente de decisiones; este archivo solo describe **cómo trabajar**.

## 1. Datos del entorno del usuario

| Dato | Valor |
|---|---|
| Sistema | Windows 10/11 de 64 bits |
| Pantalla | 1920 × 1080, escala de Windows **100 %** |
| Disposición de la ventana | Acoplada a la mitad derecha de la pantalla (aprox. 960 px de ancho); no está maximizada |
| Biblioteca DAZ | `C:\Users\Public\Documents\My DAZ 3D Library` |
| Python | 3.12 recomendado |
| Cómo recibe el código | Descarga ZIP desde GitHub (**Code → Download ZIP**); no usa Git local |
| Datos locales | `daz_manager_datos/` — nunca debe estar en un ZIP ni sobrescribirse |

### Lo que necesita instalado para **usar** Yagih Daz Manager

- Python 3.12 (con `py` o `python` en el PATH).
- PySide6 Essentials: `requirements-gui.txt`. `iniciar_ventana.bat` lo instala solo la primera vez.
- Pillow (opcional): habilita el análisis y la reducción de texturas.
- DAZ Studio (opcional): solo para la función «Dónde está» que navega Content Library.

No necesita nada de la carpeta `tools/`: es solo para desarrollo.

## 2. Qué NO se puede hacer en el entorno del asistente

- No hay Windows, DAZ Studio ni pantalla real. Qt corre en modo `offscreen` con una pantalla virtual pequeña, así que **no se pueden reproducir** problemas de posición/tamaño frente a monitores reales (por ejemplo, el panel de Configuración con la ventana acoplada). Se razonan por código y se prueban con geometrías simuladas; la comprobación final la hace el usuario en su pantalla.
- Una prueba de pestañas se cuelga en offscreen (ver `tools/dev/known_hangs.txt`). La validación definitiva es la CI de Windows.

## 3. Arranque de sesión (≈ 5 minutos)

1. Leer **íntegro** `docs/ACUERDOS_Y_PLAN_TECNICO.md` (especialmente la última sección) y el último commit.
2. Conectar y clonar la rama de trabajo (`git clone --depth 1 --branch <rama> …`). Si el alta del repositorio indica un comando de registro que no existe como herramienta, seguir sin él.
3. `bash tools/dev/setup_env.sh` — instala PySide6 y Pillow y comprueba `gh`.
4. `python3 tools/dev/ci_status.py` — estado de CI **del HEAD exacto**. Una ejecución de otro commit o en cola no cuenta como aprobada.
5. `python3 tools/dev/run_tests.py` — suite completa con límites de tiempo.

## 4. Herramientas (`tools/dev/`)

| Herramienta | Para qué sirve |
|---|---|
| `setup_env.sh` | Instala `requirements-dev.txt` (PySide6 Essentials + Pillow) y verifica versiones y `gh`. |
| `run_tests.py` | Ejecuta la suite en subprocesos con límite de tiempo. Aísla la prueba que se bloquea, trata las de `known_hangs.txt` aparte y admite `-k texto` y módulos concretos. **No lanzar `unittest discover` sin límite de tiempo.** |
| `ci_status.py` | Resultado de GitHub Actions por SHA (`--sha`), con `--wait N` para esperar y `--logs` para ver los pasos fallidos. Salida 0/1/2 = aprobada/fallida/no concluyente. |
| `build_zip.py` | Genera el ZIP limpio con `git archive` y lo verifica (sin `daz_manager_datos/`, `.git` ni cachés; con `.github/`; compila). Imprime SHA-256 y la ruta a entregar. |
| `render_icon.py` | Renderiza un icono Lucide en varios ángulos a PNG para revisarlo visualmente (`--angles 0 60`). |
| `known_hangs.txt` | Pruebas conocidas por bloquearse en offscreen, con el motivo. |

## 5. Flujo de cada cambio

1. Trabajar en una rama de desarrollo cuando el cambio no sea directo en `main`; en el repositorio nuevo `main` es la rama principal limpia.
2. Cambiar código y **pruebas** a la vez; ejecutar `run_tests.py`.
3. Actualizar `docs/ACUERDOS_Y_PLAN_TECNICO.md` (nueva subsección numerada), `CHANGELOG.md` y, si cambia el uso, `README.md`.
4. Commit y push a la rama de trabajo. `git -c push.negotiate=true push origin HEAD:<rama>`.
5. `ci_status.py --sha <commit> --wait 15` y registrar el resultado **por commit**.
6. `build_zip.py --out <carpeta>` y entregar el ZIP con la descripción de qué contiene.
7. No publicar Releases, no tocar `main`, no incluir `daz_manager_datos/`.
8. **Cerrar la sesión con el mensaje de traspaso** (sección 7): es obligatorio y se envía al usuario en la respuesta final, después de actualizar el documento maestro y de entregar el ZIP.

## 6. Reglas aprendidas

- Probar siempre con límite de tiempo: una prueba de GUI colgada puede consumir 10 minutos.
- Nunca registrar «CI aprobada» sin comprobar que la ejecución corresponde al commit que se entrega.
- Un icono se verifica renderizándolo y mirándolo, no solo comprobando que no sea nulo.
- Los iconos Lucide se copian del paquete oficial (`npm pack lucide-static`), nunca se dibujan ni se recuerdan de memoria.
- Los cambios de geometría deben probarse con la ventana en posiciones no maximizadas (por ejemplo acoplada a la derecha), no solo en una pantalla completa.
- Mantener las pruebas existentes como protección contra regresiones y ampliarlas.

## 7. Mensaje de traspaso para la siguiente sesión (obligatorio al cierre)

**Solo cuando el usuario indique que da por finalizada la sesión** (no tras cada implementación intermedia), el asistente envía un mensaje listo para pegar en el chat nuevo, dentro de un bloque de código para que se copie sin cambios. Debe escribirse **después** de actualizar el documento maestro y de generar el ZIP, para que coincida con lo realmente entregado. No sustituye al documento: lo resume y apunta a él.

Debe incluir siempre:

1. Repositorio, **rama activa** y el SHA del último commit.
2. Qué leer antes de actuar: `docs/ACUERDOS_Y_PLAN_TECNICO.md` completo (indicando las secciones nuevas) y este archivo.
3. Qué se hizo en la sesión, en pocas líneas.
4. Estado de CI **por commit**: aprobado, fallido o «sin resultado», nunca dado por aprobado sin comprobar.
5. Tareas inmediatas, en orden, y decisiones que dependen del usuario.
6. Datos del entorno del usuario que afectan al trabajo (pantalla, escala, posición de la ventana, cómo recibe el código).
7. Acuerdos que se mantienen: no modificar `main`, no publicar Releases, no tocar `daz_manager_datos/`, PySide6 + Lucide + Catppuccin Mocha, actualizar el documento maestro con cada cambio, entregar ZIP verificado tras cada modificación.
8. La orden de enviar un mensaje de traspaso similar al terminar esa sesión.

Plantilla:

```text
Continuemos con el proyecto Yagih Daz Manager.
Repositorio: https://github.com/YagiSenpai/Yagih-Daz-Manager
Rama activa: `<rama>` (último commit `<sha>`).
Antes de realizar cualquier modificación, lee íntegramente `docs/ACUERDOS_Y_PLAN_TECNICO.md`,
especialmente las secciones <números>, y `docs/ENTORNO_DE_DESARROLLO.md`. Revisa el estado real
del repositorio y el último commit.

En la sesión anterior:
* <qué se hizo, una línea por punto>

Primero comprueba con `python3 tools/dev/ci_status.py` el resultado de GitHub Actions de los
commits <lista de SHA>. Si hay errores, analiza los registros y corrígelos antes de continuar.

Después, en este orden:
1. <tarea>
2. <tarea>
Decisiones que necesitas de mí: <lista>.

Mi entorno: <sistema, pantalla, escala, posición de la ventana>. No uso Git local; trabajo
descargando los ZIP desde GitHub.

Respeta los acuerdos existentes: no modificar `main`, no publicar Releases, no alterar ni incluir
`daz_manager_datos/`, mantener PySide6, Lucide y Catppuccin Mocha, actualizar el documento maestro
con cada decisión y cambio, y entregar un ZIP actualizado y verificado después de cada modificación.

Al finalizar la sesión, envíame un mensaje como este con todo lo necesario para la siguiente.
```
