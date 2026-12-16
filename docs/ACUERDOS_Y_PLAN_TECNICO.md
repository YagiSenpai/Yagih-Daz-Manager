# Yagih Daz Manager — acuerdos funcionales y plan técnico

**Fecha de consolidación:** 14 de diciembre de 2026  
**Documento de referencia para continuar el desarrollo**  
**Repositorio nuevo:** [YagiSenpai/Yagih-Daz-Manager](https://github.com/YagiSenpai/Yagih-Daz-Manager) (base limpia sin historial antiguo)  
**Repositorio anterior (archivado, solo histórico):** `YagiSenpai/Daz-Manager`  
**Rama principal nueva:** `main` (commit inicial único)  
**Licencia:** MIT (ver `LICENSE`)

> Este documento consolida las decisiones y criterios acordados durante la conversación. No significa que las mejoras descritas ya estén implementadas. Las secciones de diseño expresan el comportamiento esperado; los hallazgos técnicos describen el estado observado en el código revisado.

---

## 1. Objetivo principal del programa

Yagih Daz Manager debe seguir siendo una aplicación sencilla, ligera y fiable para instalar y administrar assets de DAZ Studio.

Su función prioritaria es tomar un paquete ZIP, identificar su contenido, colocarlo en las rutas correctas de la biblioteca DAZ y llevar un registro preciso de los cambios realizados. Después, el usuario debe poder probar el asset en DAZ Studio y decidir si lo conserva o lo descarta.

**La prioridad no es crear un organizador avanzado ni un administrador de varias bibliotecas DAZ.** La aplicación conserva una única raíz de biblioteca de contenido. Sí se incorpora como función acotada del instalador la personalización de las carpetas de destino dentro de esa misma raíz: reglas generales y excepciones por asset. Esta función no autoriza mover automáticamente productos que ya estén instalados ni modificar los directorios técnicos protegidos data y Runtime.

### Principios que deben guiar el desarrollo

- Simplicidad: cada función debe resolver una necesidad real del flujo de instalación.
- Seguridad: nunca sobrescribir o eliminar un archivo sin conocer y proteger previamente su estado.
- Trazabilidad: registrar qué archivos se instalaron, reemplazaron, conservaron o restauraron.
- Reversibilidad: una instalación en prueba debe poder deshacerse de forma fiable.
- Integridad: un fallo de respaldo o de instalación no debe dejar una operación parcialmente aplicada sin control.
- Rapidez: evitar lecturas y recorridos innecesarios de toda la biblioteca.
- Transparencia: mostrar al usuario qué se va a modificar antes de hacerlo.

## 2. Alcance de la interfaz

La interfaz gráfica debe permitir probar la experiencia completa de instalación, no ser una demostración reducida. Se quiere conservar la funcionalidad que ya existía en la aplicación original y mantener un estilo visual coherente; en la iteración actual se adopta **Catppuccin Mocha** con iconos **Lucide Outline**.

Los flujos que ya contempla la interfaz actual son:

1. Instalación y análisis de paquetes ZIP.
2. Detección manual de cambios en la biblioteca mediante la base.
3. Consulta, verificación y administración de productos registrados.
4. Cuarentena, restauración y eliminación definitiva de elementos.
5. Análisis y reducción de texturas.

La prioridad funcional sigue siendo la instalación segura de assets. No se deben añadir sistemas de organización complejos durante esta fase.

La interfaz debe mantener su capacidad de respuesta durante los análisis y operaciones largas e informar del progreso. La incidencia de carga indefinida de la biblioteca reportada durante el desarrollo fue corregida; no se considera una tarea pendiente ni debe reabrirse sin una regresión reproducible. Se conserva la prueba de aceptación con una biblioteca grande para vigilar que no reaparezca.

## 3. Flujo de instalación esperado

La instalación debe tratarse como una operación controlada, con una fase de análisis previa y un registro por paquete.

### 3.1. Análisis y planificación

Al seleccionar un ZIP, Daz Manager debe:

1. Abrir y validar el archivo.
2. Leer los metadatos disponibles del paquete.
3. Analizar su estructura y determinar qué archivos pertenecen realmente al contenido instalable.
4. Resolver la ruta final de cada archivo dentro de la biblioteca.
5. Comparar cada destino con el archivo que ya existe, si lo hay.
6. Mostrar un resumen antes de modificar la biblioteca.

Cada archivo debe clasificarse, como mínimo, en uno de estos estados:

| Estado | Significado | Comportamiento |
|---|---|---|
| Nuevo | No existe en el destino | Se puede instalar |
| Idéntico | Ya existe y su contenido coincide | No se vuelve a copiar ni se considera propiedad nueva del producto |
| Diferente | Existe, pero su contenido no coincide | Solo se reemplaza con autorización y respaldo previo |
| No compatible / ambiguo | No se puede determinar un destino seguro | Se informa y no se instala automáticamente |

Si todos los archivos son idénticos, no hay nada que instalar. El botón de instalación debe permanecer desactivado y la interfaz debe explicar por qué.

Si se seleccionan varios ZIP, el análisis también debe detectar rutas de destino duplicadas entre paquetes. No debe dejar que el orden accidental de los trabajos determine qué producto sobrescribe al otro.

### 3.2. Ubicación de los archivos y personalización de destinos

Daz Manager trabaja con una sola raíz de biblioteca DAZ, configurada como en la versión actual. La personalización afecta a las rutas relativas dentro de esa raíz; no crea ni administra varias bibliotecas DAZ.

Reglas obligatorias:

- data/ siempre se instala bajo data/ y conserva toda su ruta interna.
- Runtime/ siempre se instala bajo Runtime/ y conserva toda su ruta interna.
- data y Runtime son directorios protegidos. No pueden renombrarse, reasignarse, desplazarse ni recibir una excepción por producto.
- Las demás carpetas de contenido, tanto las reconocidas como las ambiguas una vez revisadas, pueden dirigirse a una ruta relativa personalizada dentro de la misma raíz, siempre que la ruta sea segura y no entre en los directorios protegidos.
- Al cambiar el directorio inicial de una ruta, se conserva la estructura interna restante. No se aplanan carpetas ni se reorganiza el contenido interno basándose en nombres de archivos.
- Los envoltorios Content/ y My Library/ se siguen resolviendo como raíces de paquete cuando corresponda; no se crean literalmente dentro de la biblioteca destino.

Ejemplos de reglas permitidas:

- Content/People/... → Characters/...
- People/... → Characters/...
- Props/... → Objects/... o cualquier carpeta personalizada elegida.
- Environments/... → Scenes/...
- Content/data/... → data/... (fijo).
- Content/Runtime/... → Runtime/... (fijo).

La personalización tiene dos niveles:

1. **Reglas generales:** equivalencias persistentes entre una carpeta de origen modificable y una carpeta de destino relativa a la raíz, por ejemplo People → Characters. Se aplican por defecto a futuras instalaciones.
2. **Excepción por asset/paquete:** durante el análisis de un ZIP se puede elegir un destino distinto para ese producto o para una de sus raíces modificables. La excepción no altera la regla general. El usuario puede decidir posteriormente si desea guardar esa equivalencia como regla general.

Si un paquete contiene a la vez data/, Runtime/ y otras carpetas, solo estas últimas pueden personalizarse. Los archivos de data/ y Runtime/ deben conservar las rutas determinadas por el paquete y la estructura DAZ.

El instalador debe mostrar las rutas finales antes de escribir. La comparación con los archivos existentes, la detección de destinos duplicados entre ZIP y la autorización de reemplazos se realizan después de aplicar las reglas, usando las rutas finales. Si dos entradas terminan en la misma ruta, la operación se bloquea antes de modificar la biblioteca.

Toda ruta personalizada debe validarse y normalizarse. Se rechazan rutas absolutas, traversal (..), destinos fuera de la raíz, componentes inseguros, symlinks/junctions y cualquier destino cuyo primer componente sea data o Runtime cuando provenga de una ruta personalizable. Tampoco se permite que una regla general o excepción por asset redirija contenido hacia esos directorios protegidos.

No se reorganizan automáticamente los assets que ya estén instalados. La personalización se aplica a nuevas instalaciones. Una futura migración de productos existentes, si llega a solicitarse, será una operación distinta con análisis de referencias, respaldos, actualización de registros y reversión.


### 3.3. Respaldo de archivos reemplazados

Cuando un destino ya exista y tenga contenido diferente:

1. Crear una **copia** del archivo original en el área de respaldos de la instalación.
2. Mantener su ruta relativa para poder restaurarlo sin ambigüedad.
3. Verificar que la copia se haya creado correctamente y que coincida con el original.
4. Solo después de verificar el respaldo permitir el reemplazo.

El respaldo debe ser selectivo: **solo se respaldan los archivos que esa instalación vaya a reemplazar**. No se debe copiar la biblioteca entera.

Si falla la copia o la verificación de un solo respaldo requerido, se debe detener la operación antes de sobrescribir cualquier archivo afectado. No basta con informar del error y continuar.

La cuarentena existente puede seguir siendo útil para retirar archivos o gestionar elementos descartados, pero no debe confundirse con este respaldo de reemplazo. Para poder restaurar el estado anterior de una instalación, el original debe permanecer protegido como copia vinculada a su manifiesto.

### 3.4. Escritura y verificación

Una vez preparados y verificados todos los respaldos:

1. Copiar los archivos previstos.
2. Escribir primero en archivos temporales y sustituir el destino de forma controlada.
3. Verificar los archivos resultantes.
4. Registrar los resultados por archivo.
5. Si falla una parte de la instalación, ejecutar una reversión controlada de los cambios de esa operación.

La reversión de una instalación incompleta debe retirar los archivos nuevos que sí se hayan escrito y restaurar los originales reemplazados, siempre comprobando que no hayan sido modificados externamente durante la operación.

La verificación debe considerar que algunas opciones pueden transformar una textura durante la instalación. Por ello, cuando se aplique compresión o reducción, deben distinguirse el hash del archivo original del ZIP y el hash real del archivo instalado.

### 3.5. Estado «En prueba»

Después de una instalación satisfactoria, el producto queda en estado **En prueba**. El usuario debe poder abrir DAZ Studio y comprobar que el asset funciona correctamente.

La duración debe ser configurable. La interfaz actual usa siete días como valor predeterminado, pero el período no debe convertirse en una decisión irreversible: el usuario decide cuándo conservar o descartar el asset.

**Conservar:** registra el producto como instalado y aceptado, y actualiza la base únicamente en ese momento cuando corresponda.

**Descartar:** desinstala los archivos que pertenecen a esa instalación y restaura las versiones anteriores de los archivos reemplazados.

No se debe actualizar la base de la biblioteca inmediatamente después de copiar un ZIP en estado de prueba. Hacerlo puede ocultar los cambios que precisamente deben poder revertirse.

## 4. Registros y modelo de datos

Deben distinguirse tres responsabilidades:

### 4.1. Manifiesto de una instalación

Cada intento de instalación debe tener un registro propio, incluso mientras el producto esté en prueba. Puede almacenarse en una estructura equivalente a:

- Identidad de la instalación.
- Nombre comercial y metadatos del paquete.
- Nombre y ubicación del ZIP de origen.
- Fecha de instalación y estado actual.
- Huella del ZIP.
- Lista de archivos y rutas relativas.
- Resultado de cada archivo: nuevo, idéntico, reemplazado, omitido o fallido.
- Hash y tamaño del archivo de origen.
- Hash y tamaño del archivo instalado.
- Ubicación del respaldo del archivo previo, cuando exista.
- Información de otros productos que compartan ese archivo.

El manifiesto es la referencia principal para saber qué hizo exactamente una instalación y cómo revertirla.

### 4.2. Registro de productos

El registro de productos debe identificar los assets que el usuario ha decidido conservar, además de los que estén temporalmente en prueba si la interfaz necesita mostrarlos.

No debe inferirse que un producto está correctamente instalado solo porque algunos archivos del ZIP ya estén presentes en la biblioteca. Debe existir una identidad y un registro de instalación que permitan saber qué paquete se gestionó.

### 4.3. BASE

BASE mantiene su función de fotografía o referencia de la biblioteca y sirve para la detección manual de cambios.

No debe sustituir al manifiesto de cada instalación ni utilizarse como único mecanismo de respaldo y desinstalación. Tampoco debe modificarse antes de que el usuario confirme que conserva el asset.

## 5. Archivos DSX: tratamiento acordado

Los archivos DSX no deben tratarse todos de la misma manera. Es fundamental distinguir los archivos de control del paquete de los metadatos que forman parte del contenido de DAZ Studio.

### 5.1. Manifest.dsx en la raíz del paquete

El Manifest.dsx del paquete es un manifiesto de instalación de DAZ Install Manager. Puede contener:

- GlobalID.
- Entradas File.
- Rutas y destinos mediante atributos como TARGET.
- Acciones mediante ACTION.
- Valores mediante VALUE.

No es simplemente un archivo descriptivo. Puede indicar cómo debe instalarse cada elemento.

Para una primera implementación segura, se propone interpretar las entradas de instalación de contenido que se puedan resolver y validar. Como alcance inicial:

- Admitir ACTION=Install con TARGET=Content, mapeando el contenido a la raíz de la biblioteca.
- Comprobar que las rutas referenciadas existan realmente en el ZIP.
- Validar y normalizar las rutas antes de permitir su escritura.
- Rechazar rutas que escapen de la biblioteca.
- Si el paquete contiene acciones o destinos que la aplicación todavía no soporta, informar y bloquear la instalación de ese paquete hasta que exista un tratamiento seguro.

No se deben ejecutar comandos ni reproducir acciones arbitrarias de DIM. En particular, acciones como Execute o SetVariable y destinos como Application o Temp quedan fuera del soporte inicial. No deben ignorarse silenciosamente si su presencia puede cambiar el significado de la instalación.

La lectura debe centrarse en el Manifest.dsx de la raíz del ZIP, no en cualquier archivo que casualmente tenga ese nombre dentro de una subcarpeta.

### 5.2. Supplement.dsx en la raíz del paquete

El Supplement.dsx complementa la identidad y los metadatos del producto. Puede aportar campos como:

- ProductName.
- ProductStoreIDX.
- ProductFileGuid.
- ProductTags.
- InstallTypes.

El programa actual obtiene ProductName de forma limitada, pero todavía no interpreta todos estos campos.

La identidad no debe depender únicamente del nombre comercial. Se deben considerar conjuntamente los identificadores disponibles:

- GlobalID del Manifest.dsx.
- ProductStoreIDX del Supplement.dsx, cuando exista.
- SKU y número de parte derivados del nombre del paquete IM, cuando proceda.
- ProductFileGuid como dato auxiliar de identificación de paquete o revisión, teniendo en cuenta que DAZ indica que este campo se ignora en Supplement.dsx embebidos. Daz Manager lo conserva como metadato, pero no lo trata por sí solo como identidad definitiva.
- SHA-256 del ZIP para identificar exactamente el archivo de paquete recibido.

Un campo ausente no debe invalidar automáticamente un paquete. Se debe usar la información disponible y dejar explícito cuándo la identidad es incompleta o ambigua.

### 5.3. Runtime/Support/*.dsx

Los DSX que se encuentren dentro de Runtime/Support son diferentes: son metadatos de DAZ Studio, usados, entre otras cosas, para productos, assets y Smart Content.

**Estos archivos sí forman parte del contenido que debe instalarse y conservarse.** No se deben descartar por tener extensión DSX ni por llamarse Manifest.dsx o Supplement.dsx dentro de otra ruta.

La exclusión de los manifiestos de control debe limitarse a sus ubicaciones de control en la raíz del paquete y no aplicarse indiscriminadamente por nombre base.

### 5.4. Manifest.dsx del paquete frente al Install Manifest de DIM

Hay dos conceptos distintos:

- El Manifest.dsx que viene dentro del ZIP describe instrucciones de instalación del paquete.
- El Install Manifest que DIM genera después de instalar un paquete se guarda en su archivo/archivo de manifiestos configurado y registra datos de la instalación realizada, como ubicación, fechas y archivos.

Daz Manager no necesita imitar el formato interno del Install Manifest de DIM. Puede mantener su propio manifiesto, siempre que registre de forma fiable los archivos instalados, sus destinos, los respaldos y el estado de la operación.

## 6. Identidad del producto, reparación y actualizaciones

La comparación de archivos debe complementarse con la identidad del producto:

- **Producto registrado y contenido intacto:** ofrecer acciones como verificar, reparar, reinstalar o desinstalar según corresponda.
- **Producto registrado, pero con archivos ausentes:** ofrecer reparar los archivos que faltan desde el ZIP original.
- **Producto registrado, pero con archivos modificados:** mostrar los cambios y respaldar el estado actual antes de reparar o reemplazar.
- **Archivos presentes pero sin producto registrado:** no asumir que pertenecen a un producto gestionado. Se puede ofrecer registrar el producto sin copiar los archivos, o presentar una instalación normal con revisión de conflictos. No se debe habilitar una desinstalación automática como si Daz Manager conociera su origen.
- **Paquete con identidad coincidente y versión/huella diferente:** tratarlo como posible actualización y mostrar una vista previa de las diferencias antes de aplicar cambios.

Un registro de producto debe poder distinguir los archivos realmente instalados por él de los archivos que ya eran idénticos en la biblioteca antes de la operación.

## 7. Desinstalación, restauración y archivos compartidos

La desinstalación no debe borrar indiscriminadamente todas las rutas listadas en un ZIP.

- Los archivos nuevos instalados por el producto pueden retirarse si siguen siendo la versión que Daz Manager instaló.
- Los archivos reemplazados deben recuperar su versión anterior desde el respaldo asociado.
- Los archivos que ya existían idénticos antes de la instalación no deben considerarse propiedad exclusiva del nuevo producto.
- Si otro producto registrado comparte un archivo, no se debe retirar mientras siga siendo necesario para ese otro producto.
- Si un archivo fue modificado por el usuario, por DAZ Studio o por otro proceso después de la instalación, no se debe borrar ni reemplazar silenciosamente. Se debe detectar la diferencia y solicitar una decisión o conservarlo.
- Las carpetas solo deben eliminarse cuando queden vacías y se pueda demostrar que la operación las dejó vacías. Nunca se deben borrar carpetas preexistentes ajenas.

El uso de hash o de una verificación equivalente permite comprobar si el archivo actual sigue coincidiendo con la versión que el programa instaló.

## 8. Hallazgos técnicos en el código revisado

Los siguientes puntos se observaron al revisar la rama main indicada al inicio del documento. Deben tenerse presentes al planificar la siguiente modificación.

### 8.1. Tratamiento de DSX

La implementación inicial tenía dos defectos: excluía por nombre base cualquier archivo llamado Manifest.dsx o Supplement.dsx, incluso dentro de Runtime/Support, y buscaba metadatos DSX en cualquier subcarpeta.

En la rama de trabajo `fix/dsx-root-manifest-handling` se incorporó una primera corrección:

- Los archivos de control se reconocen únicamente cuando Manifest.dsx o Supplement.dsx están en la raíz del ZIP.
- Los DSX anidados, incluidos Runtime/Support/Manifest.dsx y Runtime/Support/Supplement.dsx, se conservan como contenido instalable.
- Si existe Manifest.dsx en la raíz, se lee como XML y las entradas File se resuelven explícitamente. El soporte inicial admite ACTION=Install y TARGET=Content.
- Supplement.dsx con InstallTypes ausente o Content puede continuar. Los tipos Software, Plugin y cualquier valor desconocido bloquean el paquete, porque requieren una ruta de instalación que todavía no está soportada.
- Se comprueba que las rutas sean relativas, no contengan traversal, correspondan a archivos existentes en el ZIP y no creen destinos duplicados.
- Acciones, destinos, elementos o atributos de plataforma/arquitectura no soportados bloquean el análisis del paquete. No se ejecutan comandos ni se emulan acciones de DIM.
- Supplement.dsx se lee solo desde la raíz y se extraen ProductName, ProductStoreIDX, ProductFileGuid, InstallTypes y ProductTags. Manifest.dsx aporta GlobalID.
- Los campos suplementarios obtenidos se guardan junto al registro del producto instalado.
- La suite genera ZIP sintéticos temporales para cubrir las estructuras de paquetes Character, Clothing, Hair y Pose. No se versionan ni redistribuyen paquetes reales de terceros.

La documentación de Package Manifest de DAZ está marcada como WIP. Esta implementación es deliberadamente limitada: no representa compatibilidad completa con DIM y todavía debe verificarse con paquetes DAZ reales de distintas estructuras antes de ampliar su soporte.
### 8.2. Respaldo antes de reemplazar

El flujo transaccional ya sustituye la cuarentena como mecanismo de protección de sobrescrituras:

- Solo se respaldan archivos cuyo destino existe y fue clasificado como diferente, y cuya sobrescritura fue autorizada.
- Los originales se copian a `daz_manager_datos/instalaciones/<id>/backups/<ruta_relativa>`.
- Cada copia se verifica mediante tamaño y SHA-256, y se comprueba que el original no haya cambiado durante el respaldo.
- La aplicación prepara y verifica todos los respaldos del paquete antes de escribir el primer archivo en la biblioteca.
- Si falla cualquier respaldo requerido, la operación se detiene sin sobrescribir archivos del paquete.

La cuarentena permanece para sus funciones existentes de retirada y restauración manual. No se utiliza como sustituto del respaldo vinculado al manifiesto de una instalación.

### 8.3. Instalación transaccional y reversión

La rama de trabajo incorpora `install_package_transaction`, que procesa cada ZIP como una operación independiente:

- Crea un identificador y un manifiesto JSON por instalación.
- Registra la huella SHA-256 del ZIP, las entradas, sus estados, el hash de origen, el hash instalado y los respaldos.
- Escribe cada archivo en un temporal junto al destino, calcula tamaño y hash, registra el estado `committing` y realiza una sustitución atómica.
- Verifica el archivo después de publicarlo y persiste el resultado en el manifiesto.
- Ante un error, revierte los cambios que ya se aplicaron: elimina archivos nuevos que sigan coincidiendo con el hash instalado y restaura los originales reemplazados desde respaldos verificados.
- No elimina ni sustituye silenciosamente archivos modificados externamente después de la instalación. Los conflictos quedan en el manifiesto y el registro del producto se conserva para revisión.
- Los archivos que también pertenecen a otros productos registrados se respetan. Las carpetas creadas por la operación solo se retiran si quedan vacías.

El rollback es deliberadamente conservador: cuando el hash actual no coincide con la versión que Daz Manager instaló, se preserva el archivo y se informa del conflicto. El diario queda guardado en la carpeta de datos para poder revisar la operación.

### 8.4. Actualización de BASE y estado «En prueba»

El flujo de instalación ya no modifica BASE. Los productos nuevos se registran en estado `prueba` con su identificador de instalación, y el usuario decide cuándo conservarlos.

Al utilizar «Conservar», `accept_product` actualiza BASE con los archivos propios que siguen presentes y cambia el estado del producto y de su manifiesto a `conservado`.

Al descartar un producto en prueba, se ejecuta el rollback sin incorporar los archivos de prueba a BASE. Al retirar un producto ya conservado, BASE se ajusta al estado restaurado: conserva las rutas originales recuperadas y deja de registrar los archivos nuevos retirados.

### 8.5. Protección de rutas

`target()` conserva la comprobación de que el destino quede dentro de la biblioteca. El nuevo flujo añade `_validated_install_target()`, que normaliza la ruta y rechaza enlaces simbólicos y junctions en los componentes del destino antes de respaldar, escribir o restaurar.

La protección reduce el riesgo de escapar de la biblioteca mediante puntos de reanálisis, pero todavía debe probarse expresamente con junctions y enlaces reales en Windows y con subdirectorios de bibliotecas DAZ. No se debe relajar esta validación.

### 8.6. Carga de la biblioteca y estabilidad de la GUI

La incidencia por la que la interfaz permanecía cargando la biblioteca indefinidamente fue corregida durante la iteración anterior, según la validación del usuario. No se considera un defecto abierto en el estado actual del proyecto.

Se mantiene el caso 18 de las pruebas de aceptación como protección contra regresiones: una biblioteca grande debe terminar el análisis o comunicar un estado útil, sin bloquear indefinidamente la interfaz. No se debe volver a investigar el problema antiguo sin evidencia de que haya reaparecido.
### 8.7. Reducción de texturas

La reducción y restauración de texturas siguen siendo operaciones distintas de una instalación nueva. Ahora, cuando Daz Manager modifica internamente una textura de un producto con manifiesto, actualiza el hash instalado en ese diario y en el registro del producto. Así, la desinstalación puede distinguir una transformación realizada por el propio programa de una modificación externa.

El refresco de BASE por reducción/restauración se limita a productos ya aceptados. Los productos en prueba no adelantan cambios a BASE. La reducción continúa sin crear una copia original adicional propia; el ZIP de origen sigue siendo la fuente para restaurar la textura a su versión original.

## 9. Pruebas de aceptación antes de una Release

La siguiente fase debe cubrir al menos estos casos:

1. ZIP con Content/People, Content/Runtime y Content/data: las rutas finales deben quedar correctamente mapeadas.
2. ZIP sin carpeta Content, pero con raíces conocidas: debe conservarse la estructura relativa.
3. ZIP con Manifest.dsx y Supplement.dsx en la raíz: se deben analizar como archivos de control y no copiar como contenido.
4. ZIP con Runtime/Support/*.dsx: esos archivos deben instalarse y conservarse.
5. ZIP con acciones o destinos no soportados: debe bloquearse la instalación de forma clara, sin modificar la biblioteca.
6. ZIP con rutas inválidas, traversal, nombres absolutos o destinos fuera de la biblioteca: debe rechazarse.
7. Archivo nuevo: debe instalarse y quedar registrado como propiedad de esa instalación.
8. Archivo idéntico: no debe copiarse ni eliminarse al desinstalar el producto.
9. Archivo diferente: debe crearse y verificarse el respaldo antes de reemplazarlo.
10. Fallo al respaldar un archivo: no debe reemplazarse ningún archivo protegido por esa operación.
11. Fallo durante la copia: la operación debe revertirse de forma controlada, sin dejar cambios parciales sin registro.
12. Desinstalación de un archivo sin modificaciones: debe retirarlo y restaurar el original si existía.
13. Archivo modificado después de instalar: debe detectarse y preservarse, sin eliminación silenciosa.
14. Archivo compartido por dos productos registrados: retirar uno no debe perjudicar al otro.
15. Confirmar producto en prueba: solo entonces debe actualizarse el registro definitivo y la BASE correspondiente.
16. Descartar producto en prueba: debe restaurarse el estado anterior de los archivos reemplazados.
17. Todos los archivos idénticos: botón de instalación desactivado y mensaje explicativo.
18. Biblioteca grande: el análisis y la GUI deben terminar o informar de forma útil; no debe existir una carga indefinida.
19. Rutas con enlaces o puntos de reanálisis: deben respetar la política de seguridad de rutas.
20. ZIP duplicados en una selección múltiple: los conflictos de destino deben mostrarse antes de copiar.
21. Manifest.dsx y Supplement.dsx en la raíz: deben extraerse GlobalID, ProductName, ProductStoreIDX, ProductFileGuid, ProductTags e InstallTypes cuando existan.
22. Manifiestos raíz duplicados, XML malformado, DTD/ENTITY, rutas ausentes o destinos duplicados: debe bloquearse el análisis sin modificar la biblioteca.
23. Manifest.dsx con referencias relativas a Content, con o sin carpeta envoltorio: cada referencia válida debe resolverse a la ruta final correcta.
24. Supplement.dsx con InstallTypes=Software, Plugin o un tipo desconocido: debe bloquearse antes de instalar contenido en la biblioteca.
25. Los ZIP sintéticos de prueba deben poder analizarse sin extraer archivos ni modificar una biblioteca.
26. Fallo en la creación/verificación de un respaldo: ningún archivo del paquete debe haberse escrito en la biblioteca.
27. Fallo al publicar un archivo después de instalar otros del mismo ZIP: debe revertirse la operación completa.
28. Archivo modificado externamente después de instalar: el rollback debe conservarlo, informar del conflicto y mantener el registro.
29. Archivos compartidos: desinstalar un producto no debe retirar archivos necesarios para otro producto registrado.
30. Producto en prueba: instalar y reducir/restaurar texturas no debe cambiar BASE; solo «Conservar» actualiza BASE.
31. Producto ya conservado: al desinstalar, deben restaurarse originales y ajustarse BASE al estado recuperado.
32. Transformación de textura realizada por Daz Manager: debe actualizar el hash del diario para que siga siendo reversible.
33. Nombre comercial disponible en Supplement.dsx raíz: debe ser el nombre visible en la lista de productos y sus acciones, sin sustituir la clave interna del registro.
34. Si falta Supplement.dsx o ProductName, debe intentarse recuperar el nombre desde Runtime/Support/*.dsx, dentro de Content/Runtime/Support o Runtime/Support.
35. Producto registrado sin nombre comercial: debe mantener el nombre histórico como alternativa legible.
36. Árbol de productos: todos los nodos deben iniciar contraídos y permanecer así hasta la expansión manual.
37. Pestañas: deben poder moverse, recordar el orden elegido y mantener las acciones funcionales aunque cambien de posición.
38. Lista Productos: el estado «En prueba» debe tener prioridad sobre «Conservado» y los registros antiguos sin estado; dentro de cada grupo se usa el nombre comercial.
39. Iconos: deben limitarse a las cinco pestañas superiores; los botones de acción permanecen sin iconos y conservan sus etiquetas. Las miniaturas de assets siguen siendo vistas previas.
40. Instalación manual: el nombre comercial se debe extraer de los metadatos DSX de Runtime/Support cuando estén disponibles.

## 10. Ajustes recientes de interfaz y mantenimiento

- La lista Productos usa `nombre_comercial` como etiqueta visible, con fallback al nombre histórico. La clave interna del producto permanece intacta para conservar compatibilidad con registros y manifiestos existentes.
- El nombre se obtiene primero de Supplement.dsx de la raíz del ZIP y, cuando no está disponible, de los metadatos DSX instalados bajo Runtime/Support. La detección manual utiliza el mismo extractor.
- Los árboles ya no ejecutan una expansión automática al cargarse. Los productos y carpetas permanecen contraídos hasta la intervención del usuario.
- Las pestañas admiten arrastrar y soltar; el orden se conserva en la configuración local. La navegación interna utiliza la referencia a cada pestaña, no una posición fija.
- La prioridad predeterminada de Productos es: En prueba, Conservado y registros históricos sin estado. Cada grupo se ordena por nombre comercial.
- Los iconos de navegación se limitan a las cinco pestañas superiores. Se retiraron de los botones de acción.
- Se cambió el tema activo a Catppuccin Mocha y se adoptó Lucide Outline para las cinco pestañas superiores. Los iconos SVG están embebidos, con malva para la pestaña activa y texto secundario para las inactivas; los botones de acción siguen sin iconos.
- Se retiraron del repositorio las bases, los registros de una biblioteca particular, informes, paquetes DAZ de muestra, copia de la biblioteca sombra y una instantánea duplicada/compilada. La carpeta `daz_manager_datos/` se genera localmente y está excluida de Git. Las pruebas usan ZIP sintéticos temporales.
- PySide6 queda como única interfaz activa. El código Tkinter duplicado y sus lanzadores se retiran de la rama; el snapshot original continúa disponible en el historial de Git. Se conserva el adaptador `daz_manager.py` para compatibilidad del motor.

## 11. Orden recomendado para la siguiente fase

El análisis DSX, el respaldo selectivo, el diario por instalación, la reversión y la conexión básica con la GUI están implementados en la rama de trabajo y pasan las pruebas automatizadas actuales. Antes de considerar Release, el trabajo pendiente es:

1. **Validar paquetes DAZ reales de distintas generaciones y tipos.** Comprobar la estructura real de Manifest.dsx/Supplement.dsx y confirmar qué casos deben aceptarse o bloquearse.
2. **Probar el flujo completo en una biblioteca DAZ real.** Instalar archivos nuevos y reemplazar archivos diferentes; conservar un producto, descartarlo y desinstalar uno ya aceptado.
3. **Validar restauración y conflictos reales.** Modificar un archivo fuera de Daz Manager, usar archivos compartidos y confirmar que se preserven las modificaciones y dependencias.
4. **Probar junctions y otros puntos de reanálisis de Windows.** Confirmar la protección de rutas con ejemplos reales de la biblioteca.
5. **Revisar recuperación y mantenimiento de los diarios.** Definir más adelante cómo se consultarán y limpiarán respaldos antiguos, sin borrar respaldos necesarios para productos registrados.
6. **Ejecutar todas las pruebas de aceptación y revisar el proyecto antes de publicar una Release.**

No se deben realizar refactorizaciones extensas ni cambios cosméticos sin necesidad. Cada modificación debe estar justificada por uno de los requisitos anteriores, tener pruebas y conservar las funciones que ya se acordó mantener.

## 12. Documentación oficial DAZ consultada

Estas páginas se utilizaron para establecer la distinción entre manifiestos de paquete, suplementos, manifiestos generados por DIM y metadatos de DAZ Studio. Algunas páginas oficiales se presentan como documentación en desarrollo; los ejemplos de paquetes reales también deben verificarse durante la implementación.

- [Package Manifest — DAZ Install Manager](https://docs.daz3d.com/public/software/install_manager/referenceguide/tech_articles/package_manifest/start)
- [Package Supplement — DAZ Install Manager](https://docs.daz3d.com/public/software/install_manager/referenceguide/tech_articles/package_supplement_file/start)
- [Package Naming — DAZ Install Manager](https://docs.daz3d.com/public/software/install_manager/referenceguide/tech_articles/package_naming/start)
- [Install Manifest — DAZ Install Manager](https://docs.daz3d.com/public/software/install_manager/referenceguide/tech_articles/install_manifest/start)
- [Metadata — DAZ Studio](https://docs.daz3d.com/public/software/dazstudio/4/referenceguide/tech_articles/metadata/start)
- [Adding Metadata to Products — DAZ Studio](https://docs.daz3d.com/public/software/dazstudio/4/userguide/creating_content/packaging/tutorials/adding_metadata/start)

---

## 13. Notas para continuar en otro chat

- Este documento es el punto de partida funcional y técnico. Debe leerse antes de proponer cambios.
- El objetivo inmediato sigue siendo un instalador fiable y simple, no un organizador avanzado de assets.
- La GUI debe conservar las funciones originales que se quieren probar y usar Catppuccin Mocha con Lucide Outline, manteniendo los iconos solo en las cinco pestañas superiores.
- El código debe examinarse con cuidado antes de cambiarlo; no se deben asumir causas de errores que todavía no se hayan reproducido.
- El usuario descarga el proyecto desde GitHub mediante **Code → Download ZIP** y no utiliza Git localmente. En cada iteración se debe proporcionar un enlace ZIP actualizado de la rama de trabajo y recordar que `daz_manager_datos/` local no debe sobrescribirse.
- Cuando se alcance una versión candidata a Release, debe revisarse el conjunto completo, ejecutar las pruebas y publicar únicamente lo que sea necesario y esté verificado.

## 14. Acuerdos del 10 de diciembre de 2026 — registro central por asset

Esta sección amplía el modelo de datos anterior y prevalece cuando haya diferencias sobre dónde reside la información definitiva de los assets gestionados.

### 14.1. Registro obligatorio para cada asset instalado

Todo asset que Daz-Manager instale y registre, tanto si el ZIP original trae metadatos DSX como si no, debe tener un registro interno propio. No es una función reservada para paquetes incompletos o con estructura ambigua.

El registro se almacena dentro de los datos de Daz-Manager, separado de la biblioteca de DAZ:

`daz_manager_datos/libraries/<library_id>/AssetDatabase/<installation_id>/`

Cada carpeta de asset contiene:
- `Manifest.dsx`: inventario de rutas del producto, usando como referencia la estructura de DAZ Install Manager.
- `Supplement.dsx`: identidad y datos descriptivos del asset, tomando como referencia los campos de DAZ.
- `metadata.json`: datos internos que el formato DSX no expresa suficientemente, como estado, hashes, tamaños, archivos realmente propios, dependencias, respaldos, transformaciones y procedencia.

Los archivos DSX generados se identifican como registros internos de Daz-Manager. No se presentan como archivos oficiales del fabricante ni se copian a la biblioteca DAZ. Los DSX originales del ZIP se conservan como metadatos de origen dentro de la información del registro cuando estén disponibles.

### 14.2. Fuente de verdad

Una vez que Daz-Manager instala un asset, su registro central pasa a ser la fuente de verdad para:
- determinar qué archivos pertenecen o están vinculados al asset;
- distinguir archivos instalados, reemplazados, idénticos o no instalados;
- saber qué archivos puede retirar, cuáles debe restaurar y cuáles debe conservar;
- identificar otros assets que utilizan la misma ruta;
- verificar cambios posteriores mediante hashes;
- mantener el estado «En prueba» o «Conservado».

El diario JSON de `instalaciones/<id>/manifest.json` se mantiene como diario transaccional y de recuperación: registra el proceso, los commits y el rollback. No reemplaza la función del registro central del asset. BASE tampoco reemplaza ninguno de estos registros.

Los JSON históricos de Productos pueden seguir funcionando como índice de interfaz y compatibilidad, pero las decisiones de propiedad y dependencias deben migrar a AssetDatabase.

### 14.3. Archivos compartidos y transferencia de propiedad

Un archivo idéntico ya existente no se convierte automáticamente en propiedad exclusiva del asset nuevo. Sin embargo, el registro debe guardar que ese asset también lo utiliza.

Si se retira el asset que instaló originalmente un archivo y otro asset registrado todavía lo necesita, el archivo debe permanecer. La propiedad y el respaldo original, cuando exista, deben transferirse al registro del asset dependiente para que una futura desinstalación pueda restaurar o retirar el archivo correctamente.

La transferencia debe actualizar de forma coherente el registro central y el diario transaccional del asset que recibe la propiedad. Si la transferencia no puede completarse, se debe preservar el archivo y registrar el conflicto; nunca se debe borrar por falta de información.

### 14.4. Identidad y contenido de los DSX internos

Los DSX internos siguen la estructura de referencia DAZ:
- `Manifest.dsx` usa un `DAZInstallManifest` con `GlobalID` y entradas `File` para el contenido del asset.
- `Supplement.dsx` usa `ProductSupplement` con `ProductName`, `ProductFileGuid`, `InstallTypes` y los campos disponibles que correspondan.
- Los identificadores internos se generan para Daz-Manager. Los identificadores del fabricante, como `GlobalID` o `ProductFileGuid` originales, se conservan como procedencia y no se reutilizan como identidad propia sin validación.
- `metadata.json` complementa los DSX con hashes, estados, respaldos y relaciones de uso compartido.

### 14.5. Resolución de estructura de ZIP

El análisis debe reconocer My Library/ como marcador de raíz de biblioteca, incluso si está dentro de una carpeta contenedora del producto. Su contenido se coloca desde esa raíz; no se crea una carpeta literal My Library dentro de la biblioteca destino.

Cuando no exista My Library/, también se debe reconocer una carpeta contenedora de producto si dentro de ella aparecen raíces DAZ conocidas como People, Runtime o data. Las imágenes sueltas externas a la raíz de contenido no se deben instalar accidentalmente ni deben provocar que se descarte contenido gráfico legítimo. PNG/JPG dentro de rutas de contenido pueden ser miniaturas o texturas y deben conservarse.

La asignación manual de destino, que ya existe para raíces ambiguas, debe ampliarse para permitir la personalización de las carpetas modificables reconocidas. La interfaz presentará la ruta de origen, la ruta final propuesta y la vista previa completa. Se podrán aplicar las reglas generales o una excepción por asset/paquete.

La asignación manual nunca se ofrecerá para data/ ni Runtime/: ambas raíces son fijas y sus rutas internas se preservan. No se debe inventar una ruta por extensión o por nombre comercial, aplanar el contenido ni mover archivos individuales fuera de su estructura.


### 14.6. Estado de implementación y validación

En `feat/asset-manifest-registry` se inició:
- el directorio central `AssetDatabase` y los archivos DSX internos por instalación gestionada, también para los assets registrados mediante Detección manual;
- la sincronización del estado de prueba/conservado;
- el uso del registro central para detectar referencias compartidas;
- la transferencia de propiedad y respaldos entre assets registrados;
- la eliminación de envoltorios `My Library`, `Content` y carpetas contenedoras conocidas durante el análisis;
- pruebas sintéticas para rutas con `My Library`, imágenes externas y archivos compartidos.

La GUI ya contiene asignación manual de destinos ambiguos con validación de rutas. Queda pendiente validar con paquetes DAZ reales variados y reproducir el fallo específico de imágenes independientes reportado. No se debe afirmar que este último está resuelto hasta disponer de un ZIP que reproduzca el problema.


## 15. Auditoría y consolidación de AssetDatabase — 13 de diciembre de 2026

**Rama de corrección:** `fix/asset-registry-consistency`  
**Base de trabajo:** `feat/asset-manifest-registry`  
**Alcance:** correcciones de consistencia y recuperación antes de comenzar el inventario de biblioteca. Esta rama no modifica `main` ni integra automáticamente la PR #9.

### 15.1. Una sola fuente de verdad para retirar contenido

- La acción «Quitar de la librería» desde la pestaña ZIP identifica una instalación gestionada mediante el SHA-256 del ZIP y utiliza `rollback_installation` con su diario y AssetDatabase.
- Si un ZIP no coincide con una instalación gestionada, pero alguno de sus destinos sigue referenciado por AssetDatabase, la retirada desde ZIP se bloquea. No se permite mover esos archivos a cuarentena y dejar manifiestos desactualizados.
- La cuarentena histórica sigue disponible para contenido sin registro central. `forget()` rechaza rutas que continúen vinculadas a AssetDatabase y `quarantine()` aplica la protección central también a los lanzadores de consola.
- Los productos transaccionales anteriores a AssetDatabase se identifican por el hash del ZIP consultando su diario cuando el registro central todavía no existe. Así se puede utilizar el rollback antiguo y sus respaldos sin recurrir a una coincidencia ambigua de rutas.
- Si hay varias instalaciones activas con el mismo hash de ZIP, el programa no elige una arbitrariamente: pide retirar cada registro desde Productos.

### 15.2. Detección manual y rutas ya registradas

- Detección manual consulta primero los propietarios registrados y excluye de «nuevos» los archivos que ya pertenecen o están vinculados a un asset gestionado.
- También excluye de «modificados» los archivos de assets gestionados, para impedir que conservar otro producto actualice BASE con cambios de un asset que sigue en prueba.
- `register_manual_asset()` vuelve a validar las rutas antes de crear el registro; no acepta registrar por segunda vez archivos ya asociados a otro producto.
- La protección se aplica también a productos históricos que todavía no tengan un registro central válido.

### 15.3. Verificación del plan y selecciones de varios ZIP

- El estado «idéntico» mostrado en la vista previa ya no se acepta como prueba suficiente durante la instalación. Antes de clasificar el archivo se compara el tamaño y SHA-256 reales contra el contenido del ZIP.
- Si un archivo mostrado como idéntico cambió o desapareció después del análisis, la operación se detiene y exige volver a analizar; no lo sobrescribe.
- Antes de instalar varios ZIP juntos, la GUI agrupa los destinos sin distinguir mayúsculas/minúsculas. Si dos paquetes apuntan a la misma ruta, bloquea la instalación de toda la selección para que el orden de procesamiento no decida qué producto prevalece.
- La identidad de cada paquete se diferencia por su ruta de origen, incluso cuando dos ZIP comparten el mismo nombre comercial.

### 15.4. Datos separados por biblioteca

Los datos mutables se guardan ahora en un espacio local asociado a la raíz DAZ configurada, usando una clave derivada de la ruta resuelta. Esta separación es un detalle interno para no mezclar registros cuando cambia la raíz configurada; **no representa una nueva función de administración de varias bibliotecas ni forma parte de la personalización de carpetas solicitada en la sección 16**:

`daz_manager_datos/libraries/<library_id>/`

Dentro de cada espacio están BASE, productos, cuarentena, pendientes de carpetas, diarios transaccionales, respaldos y AssetDatabase. La configuración general, caché CRC y log de errores continúan en la raíz de `daz_manager_datos/`. El usuario no necesita administrar simultáneamente varias raíces DAZ: la función nueva mantiene una sola raíz activa y modifica solamente los destinos relativos permitidos dentro de ella.

En la primera ejecución persistente, una migración única mueve los datos históricos que estaban directamente en la raíz al espacio de la biblioteca configurada. Los contextos temporales de la GUI (`persist_library=False`) no pueden activar esa migración ni reclamar los datos históricos. Al cambiar de biblioteca no se mueven ni se sustituyen los datos de la biblioteca anterior; al regresar a ella se recupera su propio espacio. Los informes de productos y la copia `base.anterior.json` también permanecen dentro del espacio correspondiente.

### 15.5. Recuperación de transacciones interrumpidas

- El diario permanece en estado recuperable `registering_asset` hasta que AssetDatabase y el vínculo desde Productos se han creado correctamente; solo después pasa a `prueba`.
- Al iniciar, Daz-Manager identifica diarios en `preparing`, `backing_up`, `installing`, `registering_asset` o `rollback_incomplete`.
- La GUI ofrece al usuario solicitar el rollback. Cada archivo se verifica mediante su hash y se preservan las modificaciones externas; no se inicia una eliminación automática en segundo plano.
- Las operaciones interrumpidas durante `accepting` quedan marcadas para revisión manual, porque el usuario ya había iniciado la confirmación y no es seguro decidir automáticamente entre conservar y revertir.

### 15.6. Transferencia de archivos compartidos

La transferencia de propiedad entre assets actualiza el diario transaccional receptor y AssetDatabase. Se reconoce el estado `adopted_from` para que un intento posterior pueda completar la sincronización si una de las dos escrituras falla. Si la transferencia no se confirma, el archivo y su respaldo permanecen bajo el registro de origen, se informa un conflicto y la reversión queda incompleta para permitir reintentarla.

### 15.7. Validación y trabajo aún pendiente

Se añadieron pruebas para: registro manual duplicado, modificación de un archivo después de una vista previa «idéntico», protección de `forget()`, búsqueda de instalaciones por hash, recuperación de diarios, aislamiento y migración de datos por biblioteca, transferencias compartidas interrumpidas, filtros de detección manual y conflictos entre varios ZIP.

**CI verificada:** Windows/Python 3.12 aprobó compilación y **71 pruebas** en el commit `7dfbfd125b976436a4b80ad99f8fdd8657af87a2` (13 de diciembre de 2026). Esta aprobación valida la suite automatizada de la rama, pero no sustituye las pruebas con una biblioteca DAZ real. Después siguen pendientes:
- validar instalación, conservación, desinstalación y recuperación con paquetes DAZ reales y una biblioteca real;
- comprobar junctions y puntos de reanálisis reales de Windows en todas las operaciones que escriben texturas o archivos;
- reproducir el caso concreto de imágenes independientes con un ZIP real y añadir su prueba de regresión;
- medir y optimizar lecturas repetidas en instalaciones pesadas, sin retirar las verificaciones de integridad;
- desarrollar el inventario de solo lectura de la biblioteca.

Esta rama continúa separada de `main`. No publicar una Release ni recomendar una limpieza de la biblioteca hasta completar las validaciones reales.

## 16. Acuerdos corregidos — personalización de rutas dentro de una única biblioteca y reductor de texturas — 14 de diciembre de 2026

**Esta sección prevalece sobre cualquier interpretación anterior que proponga administrar varias bibliotecas DAZ.** Se corrigió una interpretación equivocada de la solicitud: el usuario no busca múltiples bibliotecas ni un selector de bibliotecas por producto. Busca personalizar las carpetas donde se alojan los assets dentro de su única biblioteca DAZ.

### 16.1. Alcance correcto: una sola raíz DAZ

- Daz-Manager conserva una única raíz de biblioteca DAZ configurada mediante el flujo que ya existe.
- No se implementará un administrador de múltiples bibliotecas, un selector de varias raíces DAZ ni instalaciones distribuidas entre bibliotecas.
- La raíz física de la biblioteca no cambia. La personalización afecta únicamente a las rutas relativas de las carpetas de contenido que el usuario puede organizar.
- La separación local daz_manager_datos/libraries/<id>/ ya implementada es un detalle interno de aislamiento de los registros asociado a la ruta configurada. No debe confundirse con una función nueva de gestión de múltiples bibliotecas.
- Se descarta la propuesta anterior de introducir LibraryContext como arquitectura para seleccionar varias bibliotecas por asset. No se debe iniciar ese refactor para esta función.

### 16.2. Directorios protegidos e inmodificables

Las dos raíces siguientes quedan bloqueadas:

- data/
- Runtime/

No se permite renombrarlas, moverlas, redirigirlas, anidarlas bajo carpetas personalizadas ni asignarles excepciones particulares. Se conserva toda su estructura interna relativa.

Ejemplos:

- Content/data/... → data/...
- data/... → data/...
- Content/Runtime/... → Runtime/...
- Runtime/... → Runtime/...

La protección incluye cualquier descendiente, como Runtime/Textures y Runtime/Support. El reductor puede modificar la resolución de una textura en su ubicación actual, pero no puede cambiar su ruta.

Las reglas de mapeo y las excepciones por asset deben comprobar que ningún destino personalizado termine en data/ o Runtime/. Una regla que intente hacerlo se rechaza antes del análisis final o de la instalación.

### 16.3. Dos niveles de personalización — ambas modalidades solicitadas

La respuesta anterior ofrecía «reglas generales» y «personalización por asset». La aclaración del usuario confirma que **ambas** modalidades son deseadas, pero ambas operan dentro de la misma raíz DAZ:

1. **Reglas generales persistentes:** el usuario define dónde desea alojar cada carpeta superior modificable. Ejemplos: People → Characters, Environments → Scenes, Props → Objects. Se aplican por defecto a las futuras instalaciones.
2. **Excepción por asset/paquete:** durante el análisis de un ZIP, el usuario puede elegir una ruta personalizada diferente para ese producto o para una raíz de contenido concreta del paquete. La excepción no modifica las reglas generales.

El mapeo sustituye el prefijo de la carpeta de origen y conserva el resto de la ruta interna.

Ejemplo de regla general:

~~~text
Origen del ZIP:
Content/People/Genesis 8 Female/Characters/Product/Asset.duf

Regla:
People → Characters

Destino:
My DAZ 3D Library/Characters/Genesis 8 Female/Characters/Product/Asset.duf
~~~

Ejemplo de excepción para un paquete:

~~~text
Origen:
People/Genesis 8 Female/Characters/Product/Asset.duf

Regla general:
People → Characters

Excepción de este producto:
People → Custom Assets/Genesis 8 Female

Destino final:
My DAZ 3D Library/Custom Assets/Genesis 8 Female/Characters/Product/Asset.duf
~~~

Cuando un paquete contiene varias raíces modificables, la vista previa debe permitir asignar destino a cada raíz por separado. Las raíces protegidas data y Runtime no aparecen como campos editables.

Las carpetas desconocidas o ambiguas conservan el flujo actual de consulta manual, pero se integran con el sistema de reglas. No se instalarán silenciosamente en la raíz ni se elegirán rutas basándose solamente en extensión o nombre comercial.

### 16.4. Configuración, vista previa y validación de destinos

La configuración local guardará las reglas generales con una versión de esquema. Conceptualmente:

~~~json
{
  "install_path_rules": {
    "People": "Characters",
    "Props": "Objects",
    "Environments": "Scenes",
    "Animals": "Animals"
  }
}
~~~

El ejemplo no impone nombres predeterminados. El usuario podrá definir las carpetas de destino que prefiera, siempre dentro de la raíz configurada y excluyendo data/ y Runtime/.

Las excepciones se guardan en los datos del plan/producto para poder repetir la instalación con el mismo destino. La interfaz debe mostrar, como mínimo, origen, destino final y biblioteca raíz actual (solo como contexto; no como selector de varias bibliotecas).

La secuencia correcta es:

1. Analizar y normalizar la estructura del ZIP.
2. Quitar envoltorios conocidos como Content/ o My Library/ cuando corresponda.
3. Identificar raíces protegidas y modificables.
4. Aplicar reglas generales y, después, excepciones del producto.
5. Validar las rutas finales.
6. Recalcular comparación de existencia/hash usando las rutas finales.
7. Detectar duplicados después del mapeo, sin distinguir mayúsculas/minúsculas.
8. Presentar la vista previa y solicitar autorización antes de escribir.

Si se cambia una regla o excepción después de analizar el ZIP, el plan debe invalidarse y volver a calcularse. No se reutiliza una vista previa con destinos anteriores.

No se permite path traversal, rutas absolutas, destinos fuera de la raíz, componentes inseguros, symlinks ni junctions. Los destinos deben validarse mediante las protecciones existentes y cualquier nueva validación que requiera el mapeo.

### 16.5. Registros, AssetDatabase y rollback con rutas personalizadas

Cada archivo debe conservar dos rutas distintas:

- source_rel: ruta relativa original dentro del ZIP después de normalizar los envoltorios.
- rel: ruta relativa final dentro de la única biblioteca, después de aplicar reglas y excepciones.

Ejemplo:

~~~json
{
  "source_rel": "People/Genesis 8 Female/Characters/Product/Asset.duf",
  "rel": "Characters/Genesis 8 Female/Characters/Product/Asset.duf"
}
~~~

La ruta final rel es la referencia que utilizan la comparación de archivos, AssetDatabase, la propiedad compartida, los respaldos, la detección de cambios, el rollback y la desinstalación. source_rel conserva la procedencia para auditoría, actualización de paquetes y repetición del plan.

Los manifiestos y los registros deben conservar el identificador de la regla o la excepción aplicada cuando ayude a reproducir la instalación. No se debe reconstruir una ruta de desinstalación a partir de la configuración actual: se utiliza siempre el rel exacto registrado en la instalación.

Cambiar una regla general posteriormente no mueve archivos ya instalados ni altera los registros previos. Las nuevas reglas solo se aplican a instalaciones futuras. No se incorpora una función de migración masiva de productos existentes en esta fase.

La detección de conflictos entre varios ZIP debe operar sobre las rutas finales, después del mapeo. Si dos entradas terminan en el mismo destino, la selección se bloquea antes de modificar archivos. También se deben revisar conflictos con archivos ya existentes y preservar el respaldo selectivo y el rollback transaccional que ya existen.

### 16.6. Compatibilidad con DAZ Studio y metadatos

La documentación de DAZ diferencia la vista física de Content Library de las categorías basadas en CMS. El árbol de carpetas sigue la estructura del disco; las categorías permiten organizar referencias sin mover archivos.

DAZ indica que las subcarpetas pueden renombrarse o moverse, pero recomienda no hacerlo cuando se pretende conservar las asociaciones de metadatos de los creadores. Por tanto:

- La personalización física solicitada se implementa, pero no se promete que todos los metadatos de terceros sigan resolviéndose correctamente después de cambiar una carpeta.
- data/, Runtime/ y sus subrutas se preservan para proteger recursos y metadatos relacionados.
- Daz-Manager no reescribirá automáticamente rutas en archivos Runtime/Support/*.dsx, DUF, DSF ni otros archivos de terceros.
- Daz-Manager se integra únicamente con la navegación por carpetas de Content Library; no utilizará Smart Content, CMS, Products ni Categories basadas en metadatos.
- La personalización física no debe confundirse con el registro de productos ni con las categorías de DAZ.

Documentación oficial relevante:

- Content Directory Manager: https://docs.daz3d.com/public/software/dazstudio/4/userguide/finding_loading_and_organizing_content/tutorials/content_directory_manager/start
- DAZ Studio Formats — advertencia sobre subdirectorios y metadatos: https://docs.daz3d.com/public/software/dazstudio/4/referenceguide/interface/panes/content_library/container_view/daz_studio_formats/start
- Metadata — DAZ Studio: https://docs.daz3d.com/public/software/dazstudio/4/referenceguide/terms/metadata/start
- Content Library — DAZ Studio: https://docs.daz3d.com/public/software/dazstudio/4/referenceguide/interface/panes/content_library/start

### 16.7. Reductor de resolución de texturas — alcance confirmado

El usuario confirma que desea **mejorar la reducción de resolución existente**, no añadir un compresor genérico que cambie formatos o convierta archivos para reducir peso sin modificar dimensiones.

Queda fuera de alcance en esta fase:
- Conversión de PNG/TIFF a JPEG.
- Compresión de almacenamiento como función independiente.
- Cuantización de colores o paletas para ahorrar espacio.
- Cambios generales de formato o extensión.
- Reorganización/movimiento de archivos de texturas.

El reductor conserva la ruta existente de cada textura. En particular, nunca cambia la ubicación de Runtime/Textures/.

#### 16.7.1. Estado observado en el código actual

En la rama fix/asset-registry-consistency, core/manager.py contiene:

- TEX_EXT: JPG/JPEG, PNG, TIF/TIFF.
- is_texture(): limita la detección a Runtime/Textures/.
- image_size(): obtiene dimensiones con Pillow y excluye algunos modos de alta precisión y PNG de 16 bits.
- reduce_image(): utiliza LANCZOS; usa draft() para JPEG cuando está disponible; vuelve a guardar JPEG con calidad fija 90, PNG optimizado y TIFF con LZW.
- compress_textures(): lee cada archivo completo en memoria, procesa con ThreadPoolExecutor(max_workers=3) y sustituye el original sin un respaldo original independiente.
- restore_textures(): depende del ZIP original del producto y vuelve a extraer las texturas desde ese paquete.
- _write_zip_member_temp(): durante la instalación, puede cargar completamente la textura desde el ZIP mediante archive.read(info) antes de reducirla.

Estos puntos son observaciones del código, no afirmaciones de rendimiento medidas. La optimización debe medirse antes y después con paquetes representativos.

#### 16.7.2. Comportamiento deseado

- Mantener la resolución máxima configurable (las opciones actuales incluyen 2048 y 1024 píxeles; pueden revisarse mediante pruebas, sin cambiar la expectativa de control del usuario).
- Mantener la relación de aspecto.
- Mantener el formato original, la extensión y la transparencia cuando corresponda.
- Conservar perfiles ICC y metadatos compatibles cuando sea técnicamente posible.
- No aplanar canales alfa ni convertir automáticamente texturas a otro formato.
- Excluir de la reducción automática imágenes de 16 bits, flotantes o modos de alta precisión que no estén soportados de manera segura.
- Tratar nombres sugerentes de mapas Normal, Bump, Displacement, Opacity, Roughness, Metallic y otros mapas de datos como señales para revisión; no inferir con certeza la función de una textura solo por el nombre.
- Para JPEG, evitar una recodificación adicional con pérdida innecesaria. Evaluar la conservación de parámetros de cuantización/submuestreo originales mediante las funciones de Pillow compatibles con la versión distribuida.
- Para PNG, no emplear cuantización de paleta como optimización automática.
- Cualquier formato, modo o metadato no soportado debe quedar sin modificar y producir un motivo legible en el resultado.

#### 16.7.3. Algoritmo y rendimiento

Investigar y probar:
- thumbnail() con reducing_gap para reducción eficiente en varias etapas cuando corresponda.
- Decodificación reducida JPEG mediante draft() cuando Pillow y el archivo lo permitan.
- Apertura desde disco o archivo temporal en vez de mantener simultáneamente originales y resultados grandes en varios buffers.
- Un límite de concurrencia calculado a partir de un presupuesto de memoria y tamaños estimados, en vez de fijar tres trabajadores en todos los casos.
- Límites seguros de Pillow para imágenes excesivamente grandes. No modificar globalmente Image.MAX_IMAGE_PIXELS a un valor permisivo como la estrategia normal.
- En instalaciones ZIP, evitar leer cada textura completa con archive.read() cuando sea posible; utilizar staging temporal basado en disco o un flujo seguro y verificar el hash de origen.

No fijar valores de rendimiento o afirmar mejoras sin benchmarks. Medir tiempo total, memoria máxima aproximada, número de texturas procesadas y bytes ahorrados con los mismos paquetes antes y después.

Referencias Pillow:

- Image.thumbnail() y reducing_gap: https://pillow.readthedocs.io/en/stable/reference/Image.html#PIL.Image.Image.thumbnail
- JPEG: quality, subsampling y quality=keep: https://pillow.readthedocs.io/en/stable/handbook/image-file-formats.html#jpeg
- Image.MAX_IMAGE_PIXELS y protección de imágenes grandes: https://pillow.readthedocs.io/en/stable/reference/Image.html#PIL.Image.MAX_IMAGE_PIXELS

#### 16.7.4. Respaldo y restauración independientes del ZIP

La reducción no debe dejar la única posibilidad de restaurar condicionada a conservar el ZIP original.

Implementar un respaldo original verificable, independiente del ZIP:
- Crear y verificar el original antes de sustituir la textura.
- Utilizar SHA-256 y tamaño; puede deduplicarse el almacenamiento de respaldos cuando los bytes originales sean exactamente idénticos.
- Guardar un diario de operación por lote, con biblioteca raíz, ruta relativa, hash y tamaño originales, hash y tamaño reducidos, dimensiones antes/después y referencia al respaldo.
- Escribir la versión reducida en temporal, validarla y sustituir mediante operación atómica.
- Actualizar los hashes instalados en el diario transaccional, AssetDatabase y el índice de Producto cuando corresponda.
- No adelantar cambios de BASE para productos en prueba; mantener la regla actual de que BASE se actualiza al conservar.
- Al restaurar, comprobar que el archivo actual coincide con el hash reducido registrado. Si se modificó externamente, conservarlo y mostrar un conflicto; nunca sobrescribir silenciosamente.
- Permitir restaurar aunque el ZIP original ya no exista.
- La cancelación debe dejar registrados los archivos ya procesados y no publicar temporales incompletos.

### 16.8. Orden de implementación acordado

La siguiente fase debe realizarse en una rama nueva basada en la rama de corrección validada, sin trabajar directamente en main.

1. **Auditoría de rutas existentes:** revisar zip_scan(), load_zips(), zip_root_mappings, la vista previa, install_package_transaction(), AssetDatabase y rollback. Confirmar la forma actual de rutas antes de cambiarla.
2. **Reglas de destino:** añadir configuración versionada para reglas globales de carpetas modificables y funciones puras de normalización/mapeo.
3. **Excepciones por asset:** ampliar la GUI para establecer destinos específicos durante el análisis, conservando las reglas generales.
4. **Integridad transaccional:** registrar source_rel y rel, recalcular conflictos después del mapeo y verificar la desinstalación/restauración con rutas personalizadas.
5. **Pruebas de rutas:** cubrir data/Runtime fijos, reglas globales, excepciones, rutas anidadas, colisiones sin distinguir mayúsculas/minúsculas, traversal, symlinks/junctions, varios ZIP y rollback.
6. **Reductor:** separar clasificación, inspección, redimensionamiento y escritura; luego introducir gestión de memoria y benchmarks.
7. **Respaldos de texturas:** implementar almacén original verificable y restauración sin ZIP.
8. **Pruebas de regresión e integración:** formatos de imagen, metadatos, cancelaciones, fallos parciales, paquetes reales y pruebas dentro de DAZ Studio.

No empezar con un refactor amplio. Cada fase debe tener pruebas específicas y mantener las 71 pruebas existentes como protección contra regresiones, ampliándolas según sea necesario.

### 16.9. Decisiones descartadas y límites

Quedan expresamente descartados:
- Administrador de varias bibliotecas DAZ.
- Selector de bibliotecas destino por asset.
- Arquitectura nueva de LibraryContext para soportar múltiples bibliotecas simultáneas.
- Mover o renombrar data/ o Runtime/.
- Mover automáticamente assets que ya estaban instalados.
- Reescribir automáticamente DSX/DUF y referencias de terceros para reparar metadatos.
- Conversión de formatos o compresión de almacenamiento como parte de la mejora del reductor.
- Publicar una Release antes de validar el funcionamiento con paquetes y biblioteca DAZ reales.

### 16.10. Estado del repositorio y punto de continuación

- Repositorio: YagiSenpai/Daz-Manager.
- Rama de referencia: fix/asset-registry-consistency.
- Código de referencia antes de esta actualización documental: d515f2e85e638ae16cba875351f78812b1673e8a.
- PR #10 está actualmente **cerrada sin merge**. No asumir que sus cambios llegaron a main.
- En el commit de código verificado anterior, CI Windows/Python 3.12 compiló correctamente y aprobó 71 pruebas. Los commits posteriores hasta el código de referencia documentado fueron cambios de documentación; la aprobación automatizada no sustituye las validaciones DAZ reales.
- Esta actualización modifica el documento maestro; no modifica el código del instalador ni del reductor.
- Para la siguiente sesión, leer el documento completo desde el repositorio y desde la rama actualizada. No continuar a partir de resúmenes parciales.
- Crear una nueva rama de desarrollo desde fix/asset-registry-consistency para las nuevas funciones, conservar main intacta y no reabrir/cambiar PR #10 sin una razón explícita.
- El usuario trabaja descargando ZIP desde GitHub y no usa Git localmente. Al finalizar cada cambio de código se debe entregar un enlace ZIP de la rama de trabajo. Recordar que la carpeta local daz_manager_datos/ no debe sustituirse al actualizar el código.
- Primer trabajo de la siguiente sesión: comprobar el estado actual de la rama, leer íntegramente este documento y auditar el código de rutas. No comenzar modificando archivos hasta confirmar la arquitectura real y las pruebas actuales.


### 16.11. Navegación directa a un asset en Content Library

El usuario confirma que utiliza **Content Library**, no Smart Content. La integración solicitada se limita a la vista por carpetas y archivos de esa biblioteca.

Comportamiento deseado:
- Tras instalar un producto, permitir abrir en DAZ Studio la carpeta de Content Library donde aparece su primer asset visible.
- Desde los detalles de un producto instalado, ofrecer la misma acción para la selección actual o, si esta es un archivo de soporte, para el primer asset visible del producto.
- La acción navega a la carpeta que contiene el asset y lo muestra en el Asset View de Content Library. No carga el asset en la escena ni promete seleccionar/resaltar su miniatura.
- Para DAZ Studio Formats usar \`DzContentLibraryPane.browseToNativeFolder()\`; para Poser Formats bajo \`Runtime/Libraries\`, usar \`browseToPoserFolder()\`.
- Antes de navegar, refrescar Content Library con \`DzContentMgr.refresh(false)\` y mostrar/elevar el panel si está oculto.
- El puente temporal se implementa con un archivo DAZ Script \`.dsa\` en la carpeta temporal del sistema. Cuando DAZ Studio ya está abierto, invocar el ejecutable con el mismo \`-instanceName\` para reutilizar la instancia existente; si no está abierto, se puede iniciar usando la ruta de instalación registrada en Windows.
- Si hay varias instancias de DAZ Studio diferentes y no puede elegirse una sin ambigüedad, informar al usuario y no abrir una instancia nueva por error.
- Si el producto solo contiene archivos de soporte (por ejemplo \`data/\` o \`Runtime/Textures\`) y no hay un asset visible, la acción permanece deshabilitada.
- Eliminar las acciones y el helper de «Abrir en el Explorador» de Windows. Daz-Manager no incluirá un explorador de archivos propio ni abrirá el sistema de archivos para este flujo.

Límites conocidos:
- La API oficial documenta el cambio del contenedor/carpeta activo, no una selección garantizada de la miniatura individual.
- La reutilización de una instancia abierta mediante el mismo \`-instanceName\` está respaldada por la experiencia compartida en los foros de desarrolladores de DAZ; debe validarse en la instalación real del usuario.
- La biblioteca debe estar registrada como directorio de contenido en DAZ Studio para que la carpeta aparezca en Content Library.

Referencias:
- Ejemplo oficial Set Content Library Container: https://docs.daz3d.com/public/software/dazstudio/4/referenceguide/scripting/api_reference/samples/specific_ui/set_content_library_container/start
- API DzContentMgr: https://docs.daz3d.com/public/software/dazstudio/4/referenceguide/scripting/api_reference/object_index/contentmgr_dz
- Opciones de línea de comandos: https://docs.daz3d.com/public/software/dazstudio/4/referenceguide/tech_articles/command_line_options/start
- Reutilizar una instancia abierta con un script: https://www.daz3d.com/forums/discussion/534621/how-to-start-a-dsa-script-right-after-daz-is-opened



Actualización del puente de navegación:
- El script recibe la ruta absoluta de la única biblioteca de Daz-Manager y la compara, sin distinguir mayúsculas/minúsculas, con las raíces registradas en DAZ Studio.
- Para DAZ Studio Formats itera \`getNumContentDirectories()/getContentDirectoryPath(index)\`; para Poser Formats itera \`getNumPoserDirectories()/getPoserDirectoryPath(index)\`.
- Construye la ruta de contenedor mediante \`getStudioDirID()\` o \`getPoserDirID()\`, base mapeada y cada componente de la ruta; usa \`browseToIDPath()\` y \`updateContainer()\`. Esto evita depender de que la biblioteca administrada por Daz-Manager sea la primera raíz registrada.
- Para Poser añade el prefijo \`Runtime/Libraries\` exigido por el ejemplo oficial.
- Si la raíz no está mapeada en DAZ Studio en el formato correspondiente, muestra un aviso y no intenta navegar a otra biblioteca.



### 16.12. Diferencia entre eliminación directa y desinstalación desde Productos

El usuario aclara expresamente que la cuarentena no debe aplicarse a todas las rutas de desinstalación. **El destino depende del lugar desde el que se ejecuta la acción, no del estado del asset (en prueba o conservado).**

#### 16.12.1. «Quitar de la librería» desde Instalar ZIP

Este flujo es para retirar directamente los archivos que coinciden con el ZIP que se está analizando:
- Los archivos nuevos de una instalación gestionada se eliminan directamente mediante el rollback transaccional, sin enviarlos a cuarentena.
- Si la instalación había reemplazado archivos previos, se restaura el respaldo verificado de los originales.
- Los archivos compartidos con otros productos se preservan y los archivos modificados externamente se conservan como conflictos.
- Para assets históricos/no registrados, la eliminación directa solo puede alcanzar los archivos que hayan superado las comprobaciones de ownership, seguridad de ruta y coincidencia del paquete; no se debe borrar una ruta protegida por AssetDatabase.
- La acción no debe informar que los archivos se enviaron a cuarentena. El mensaje debe indicar claramente que se realizó una **eliminación directa**.
- Cuando la operación termina sin errores ni conflictos, Daz-Manager limpia automáticamente la lista/preview de ZIP. Si queda una operación parcial o un conflicto, conserva la lista para que el usuario pueda revisarla.
- Después de completar la retirada, solicitar la actualización de Content Library en DAZ Studio si hay una instancia abierta.

#### 16.12.2. «Desinstalar» desde la pestaña Productos

Este es el único flujo de desinstalación de productos que debe enviar archivos nuevos a cuarentena:
- Aplica tanto a un producto con estado de prueba como a uno conservado.
- Los archivos nuevos e intactos, que sean propiedad exclusiva del producto, se trasladan a cuarentena para permitir su restauración.
- Si el producto reemplazó archivos existentes, se restaura el respaldo original verificado a su ruta.
- Los archivos modificados externamente se conservan como conflictos; los archivos compartidos conservan o transfieren su ownership según las reglas existentes.
- El rollback registra la ruta, tamaño y SHA-256 de cada archivo enviado a cuarentena, de modo que una operación parcial se pueda reintentar y verificar.
- Cuando se desinstala un producto conservado, BASE debe reflejar el resultado: retirar del baseline las rutas nuevas que se mandaron a cuarentena y mantener las rutas originales que fueron restauradas.
- El texto de confirmación y el resultado deben indicar que se enviarán/se enviaron archivos a cuarentena, sin depender del estado prueba/conservado.
- Después de completar la operación, solicitar la actualización de Content Library en DAZ Studio si hay una instancia abierta.

La opción interna de rollback llamada quarantine_new_files representa la elección explícita del flujo de la pestaña Productos y exige que también se retire el registro del producto. No debe activarse desde la retirada por ZIP. La eliminación directa permanece como comportamiento predeterminado del rollback cuando no se solicita esta opción.

#### 16.12.3. Detección manual

El botón explícito «Mandar a cuarentena» de Detección manual conserva su función: el usuario ya está eligiendo expresamente guardar esos archivos en cuarentena. No debe confundirse con la eliminación directa que se ejecuta desde Instalar ZIP ni cambiarse como parte de esta corrección.

#### 16.12.4. Aviso de tarea en curso y refresco de listas

El usuario mostró el diálogo «Hay una tarea en curso. Espera a que termine.» después de una desinstalación que, aun así, retiraba el asset correctamente.

- No mostrar un segundo diálogo de tarea en curso al intentar lanzar simultáneamente el refresco de Productos y el reanálisis de los ZIP.
- El flujo Instalar ZIP debe limpiar su preview en el callback de finalización, no lanzar inmediatamente otra carga de ZIP sobre una tarea recién iniciada.
- La lista Productos debe refrescarse una sola vez después de completar la operación.
- Las solicitudes repetidas de desinstalación mientras el proceso sigue activo deben ignorarse sin un mensaje intrusivo.
- Un error al actualizar Content Library no debe revertir ni declarar fallida una desinstalación que ya terminó correctamente. Informar del problema de actualización por separado.

#### 16.12.5. Pruebas requeridas

Mantener pruebas que distingan la procedencia de cada acción:
- Retirada desde ZIP: rollback sin quarantine_new_files, eliminación directa de archivos nuevos, restauración de originales reemplazados y limpieza automática de la lista al completar.
- Retirada desde Productos: quarantine_new_files=True tanto para estado de prueba como conservado; hashes de cuarentena correctos y restauración de originales.
- BASE consistente cuando se desinstala un producto conservado y sus archivos nuevos se envían a cuarentena.
- Conflictos externos, ownership compartido, fallos parciales y reintentos sin duplicados ni pérdida de archivos.
- La eliminación directa de rutas legacy debe respetar AssetDatabase, rutas seguras y limpieza exclusiva de carpetas que queden vacías.
- DAZ abierto: emitir la actualización de Content Library; DAZ cerrado: no iniciar otra instancia solo para actualizar.
- No aparece el aviso genérico de tarea en curso por una actualización duplicada de listas.

### 16.13. Próxima sesión: historial de assets desinstalados / lista de assets que no gustaron

El usuario quiere estudiar una función futura que permita recordar productos ya instalados y posteriormente retirados porque no le gustaron. El objetivo es que, si intenta instalar nuevamente ese asset, Daz-Manager le indique que ya estuvo instalado y que se desinstaló anteriormente por decisión del usuario.

Alcance previsto para investigar y diseñar en la próxima sesión:
- Mantener un historial persistente independiente de la lista de Productos activos. El historial no debe desaparecer cuando se elimina el registro de instalación vigente.
- Identificar productos con la mayor fiabilidad posible mediante metadatos disponibles: nombre comercial, Product ID, Global ID, hash SHA-256 del ZIP y otros identificadores del manifiesto cuando existan.
- Registrar fechas de instalación/desinstalación, resultado y motivo de retirada. El motivo «No me gustó» puede proponerse como opción sencilla por defecto, pero debe confirmarse el diseño del diálogo.
- Al analizar un ZIP para una nueva instalación, comparar sus identificadores con el historial y mostrar una advertencia comprensible indicando que el producto ya se había instalado y retirado.
- El concepto «lista de baneados» es provisional. No implementar un bloqueo irreversible ni impedir reinstalar automáticamente: el requisito expresado es recordar e informar. La decisión entre advertencia, confirmación adicional o bloqueo queda pendiente de discutir.
- Investigar cómo reconocer paquetes con el mismo producto pero distinto ZIP/versión, paquetes divididos en partes y assets sin identificador fiable. Evitar falsos positivos por nombres iguales.
- Definir cómo se registra la retirada desde Instalar ZIP (eliminación directa) frente a la pestaña Productos (cuarentena), sin confundir el motivo de desinstalación con el resultado físico de la operación.
- No implementar todavía esta función. Es tema de diseño de la siguiente sesión, después de leer el documento maestro completo y comprobar el estado real del repositorio.

### 16.14. Estado de continuación y criterios de trabajo

- Mantener el trabajo en la rama feat/install-path-rules-texture-backups; main no debe modificarse.
- Leer íntegramente este documento en la próxima sesión antes de actuar.
- Leer también el estado actual del repositorio/commits y las pruebas de la rama; no asumir que un commit o ejecución anterior representa el HEAD actual.
- La separación entre eliminación directa desde Instalar ZIP y cuarentena desde Productos es un acuerdo explícito y debe preservarse.
- El historial de assets desinstalados queda como propuesta pendiente para la próxima sesión, no como función aprobada para implementar ahora.
- El usuario trabaja descargando ZIP de GitHub y no usa Git localmente. Al entregar cambios, generar un ZIP limpio de la rama y verificar que no incluya daz_manager_datos/, .git ni cachés. El usuario debe conservar su carpeta local daz_manager_datos/ al actualizar el programa.
- Eliminar componentes obsoletos en futuras ramas para evitar confusión, manteniendo PySide6 como la interfaz vigente; no conservar lanzadores Tkinter en la distribución.
- No publicar una Release ni modificar main sin una petición expresa y validación adicional.



### 16.15. Corrección de pestañas y purga de la distribución

**Incidencia confirmada por captura del usuario (14 de diciembre de 2026):** la pestaña seleccionada «Detección manual» mostraba la lista y los botones de «Productos»; el usuario reporta la correspondencia inversa al entrar en «Productos». La captura también muestra un orden personalizado guardado.

**Causa técnica identificada:** `_restore_tab_order()` llamaba a `QTabBar.moveTab()` mientras todas las señales del tab bar estaban bloqueadas. La señal interna `tabMoved` es necesaria para que `QTabWidget` actualice el orden de sus páginas en el `QStackedWidget`. Al bloquearla, se reordenaban las etiquetas, pero las páginas conservaban el orden anterior.

**Corrección aplicada en la rama:**
- Restaurar el orden con `moveTab()` sin bloquear las señales internas de Qt.
- La conexión de persistencia de Daz-Manager se registra después de restaurar el orden, por lo que la restauración no guarda de nuevo una preferencia intermedia.
- Añadir una prueba de regresión con el mismo orden personalizado mostrado en la captura. La prueba comprueba que cada etiqueta sigue vinculada a su widget, y que los árboles `new_tree` y `prod_tree` permanecen dentro de sus respectivas páginas.

**Purga del código activo:**
- Retirar `App Screenshot/`: capturas antiguas sin uso operativo ni referencias necesarias.
- Retirar `iniciar_ventana_tk.bat`, `daz_manager_gui.py` y `ui/main_window.py`: lanzador, puente GUI y GUI Tkinter ya obsoletos.
- Retirar `archive/original-tkinter/`: copia duplicada del código anterior y su lanzador. El snapshot original sigue accesible mediante el historial de Git.
- Mantener `daz_manager.py` como adaptador de compatibilidad del motor; mantener `core/manager.py`, la GUI PySide6, los tests, documentación funcional y lanzador PySide6.
- Actualizar README, changelog, diseño de GUI y CI para que no indiquen que Tkinter sigue siendo una alternativa distribuida.
- No modificar `main`, no publicar Release y no incluir ni modificar `daz_manager_datos/`.

El historial de assets retirados sigue pendiente de diseño y no forma parte de este cambio.


### 16.16. Base confirmada para la siguiente fase

**Confirmación del usuario:** el commit `4a1becec0a12babbf0b6f595cd19430ebac94567` (14 de diciembre de 2026) es la nueva base de trabajo de Daz-Manager.

- Rama activa: `feat/install-path-rules-texture-backups`.
- La rama `main` permanece intacta.
- Se conservan los cinco flujos PySide6 y el orden de pestañas personalizable.
- La corrección de asociación entre pestañas y páginas forma parte de esta base. La regresión se reproducía al restaurar el orden guardado porque se bloqueaban las señales internas de `QTabBar`; `QTabWidget` no podía sincronizar el orden del `QStackedWidget`. La restauración ahora mueve las pestañas sin bloquear las señales.
- Se añadió una prueba con un orden personalizado que comprueba que cada etiqueta conserva su página, y que los árboles de Detección manual y Productos pertenecen a su contenedor correcto.
- La purga eliminó las capturas antiguas, la GUI Tkinter activa, sus lanzadores y la copia archivada duplicada. PySide6 es la única interfaz distribuida. `daz_manager.py` permanece como adaptador compatible del motor.
- La estructura activa verificada contiene 19 archivos y no incluye `daz_manager_datos/`, `.git/` ni componentes Tkinter.
- La CI asociada al commit (ejecución #349) había completado instalación de Qt y compilación al momento de la última revisión, pero seguía ejecutando las pruebas unitarias. No se debe registrar esa ejecución como aprobada hasta consultar su resultado terminal.

Esta base queda confirmada para continuar el diseño del historial y las miniaturas. No publicar Release ni modificar `main` sin petición expresa.

### 16.17. Auditoría y limpieza de ramas antiguas

Se revisaron las 11 ramas existentes en el repositorio. La limpieza debe preservar `main` y la rama activa.

**Conservar por ahora:**
- `feat/install-path-rules-texture-backups`: base activa confirmada.
- `cleanup/repository-housekeeping`: PR #8 sigue abierto y la rama tiene tres commits exclusivos (`74b114e`, `491e029`, `fa53c1a`) que no están contenidos en la base actual. No borrar hasta revisar o cerrar ese trabajo.
- `feat/asset-manifest-registry`: PR #9 sigue abierto. Su punta es antecesora de la base actual, pero el PR continúa abierto.
- `fix/dsx-root-manifest-handling`: PR #7 sigue abierto. Su punta también es antecesora de la base actual. Mantener mientras el PR siga abierto.
- `main`: rama principal; no modificar ni eliminar.

**Candidatas a eliminación, al estar vinculadas a PR cerrados:**
- `refactor/fase-1-estructura` (PR #1).
- `fix/zip-analysis-install` (PR #2).
- `chore/ignore-local-crc-cache` (PR #3).
- `fix/install-button-no-op-feedback` (PR #4).
- `ui/button-hand-cursor` (PR #5).
- `docs/organized-downloads-and-archive` (PR #6).
- `fix/asset-registry-consistency` (PR #10, cerrado sin merge; su punta está contenida en la historia de la rama activa).

La auditoría encontró que esas siete ramas no son necesarias como referencias de trabajo actuales: las PR #1–#6 están cerradas y la punta de `fix/asset-registry-consistency` es antecesora de la base. La eliminación de las referencias todavía queda pendiente de completar mediante GitHub; no afirmar que ya fueron borradas hasta verificar la lista de ramas después de la operación.

### 16.18. Historial de assets retirados: estado del diseño

El objetivo permanece como se definió en 16.13: recordar assets que se instalaron y después se retiraron, especialmente los que no gustaron, y avisar si el usuario intenta instalarlos otra vez. El historial debe ser independiente de Productos activos.

Puntos de diseño que siguen abiertos:
- Decidir si se solicita el motivo después de toda desinstalación satisfactoria o solo al descartar un producto desde En prueba. También falta definir qué hacer cuando el usuario retira directamente desde el análisis ZIP.
- Separar identidad del producto, identidad del paquete/versión y eventos. ProductStoreIDX, GlobalID, SKU/parte y ProductFileGuid pueden ayudar a identificar el producto; SHA-256 del ZIP identifica el paquete exacto, pero no debe usarse como única identidad del producto. El nombre comercial sirve como dato visible, no como clave suficiente.
- Registrar por separado la procedencia de la retirada (Productos o Instalar ZIP), el destino físico (cuarentena o eliminación directa), la fecha, el motivo y si la operación terminó completa o con conflictos.
- Una operación parcial o con errores no debe registrarse como desinstalación completa.
- Al reanalizar un ZIP, informar de coincidencia exacta del paquete, coincidencia del producto con otra versión o coincidencia dudosa. No bloquear automáticamente la reinstalación.
- Resolver la identidad de paquetes divididos, versiones distintas y productos sin identificadores fiables para evitar falsos positivos.
- La propuesta de motivos («No me gustó», «No funciona correctamente», «No lo necesito», «Otro motivo» y «Sin especificar») y el uso de una observación libre siguen pendientes de confirmar.
- No implementar hasta acordar el diálogo, la identidad, el comportamiento de advertencia y el almacenamiento persistente.

### 16.19. Vistas previas de productos

El usuario prefiere una **vista previa** en lugar de una miniatura permanente en la lista. Su finalidad es identificar visualmente un producto sin ocupar espacio constante ni alterar la densidad del árbol.

**Comportamiento acordado:**
- La vista previa aparece al mantener el puntero sobre la fila de un producto durante un tiempo configurable. El valor inicial será **2 segundos**.
- Si el puntero abandona la fila antes de que transcurra el tiempo, se cancela la aparición. Al retirar el puntero después de mostrarla, la vista previa desaparece.
- La vista previa será flotante o emergente: no debe cambiar la altura de las filas, desplazar el árbol ni exigir seleccionar/expandir el producto.
- El tiempo de espera podrá modificarse desde Configuración, con un intervalo inicial propuesto de 0,5 a 5 segundos y pasos de 0,5 segundos.
- La imagen debe ocupar muy poco espacio: objetivo inicial de hasta **64 × 64 píxeles**, con compresión elevada y un archivo derivado de pocos KB. El formato y los parámetros exactos se validarán con Qt y con imágenes reales antes de implementarlos.
- La vista previa no modifica nunca los archivos originales de DAZ ni los archivos de imagen fuente elegidos por el usuario.
- No se cargan ni decodifican todas las imágenes al abrir la biblioteca. La lectura, generación y caché son bajo demanda, con límites de memoria y limpieza de caché regenerable.

**Imagen asignada manualmente en la primera versión:**
- De momento, el usuario elegirá la imagen de vista previa mediante un selector de archivos para cada producto.
- Se debe permitir asignar, reemplazar y retirar la imagen asociada a un producto.
- Daz-Manager guardará una copia derivada comprimida dentro de sus datos locales, en el ámbito de la biblioteca correspondiente. No dependerá de que la imagen original permanezca en su ubicación de origen y no la modificará.
- La asociación se guardará con una identidad estable del asset/registro interno; no se usará únicamente el nombre visible del producto como identificador cuando exista un ID interno más fiable.
- Si un producto no tiene una imagen asignada, no se mostrará una imagen inventada ni se elegirá automáticamente una imagen arbitraria.

**Pendiente para una fase posterior:**
- Determinar qué archivo DAZ o qué imagen del paquete debe considerarse automáticamente como imagen representativa.
- Estudiar reglas para seleccionar entre múltiples archivos .duf.png, distinguir escenas/materiales/poses y evitar elecciones engañosas.
- La vista previa automática de archivos individuales y la selección automática de portada no quedan aprobadas en esta fase; el alcance inicial es una imagen manual asociada al producto.

La implementación parcial existente que muestra una vista previa lateral al seleccionar un archivo .duf es una función distinta. No debe confundirse con la nueva vista emergente al pasar el puntero sobre la fila del producto. Su integración o simplificación se decidirá al implementar esta experiencia.

### 16.20. Configuración general de Daz-Manager

El usuario aprueba añadir un centro de **Configuración**, accesible mediante un botón Lucide con icono de engranaje (settings) en la esquina superior derecha de la ventana principal, junto al control «Cambiar…» de biblioteca.

**Presentación:**
- Ventana independiente, no una sexta pestaña principal.
- Diseño sencillo: categorías de configuración a la izquierda y opciones de la categoría seleccionada a la derecha.
- Las opciones se organizan en las categorías acordadas abajo.
- La configuración se divide entre preferencias globales del programa y preferencias vinculadas a la biblioteca seleccionada. No se crearán bibliotecas adicionales: la biblioteca activa sigue siendo una sola ubicación elegida por el usuario.

**Categorías y opciones previstas:**

1. **Interfaz**
   - Bloquear el movimiento de pestañas, activado por defecto para evitar cambios accidentales.
   - Permitir reorganizar las pestañas al desactivar temporalmente el bloqueo.
   - Restaurar el orden predeterminado.
   - Recordar el tamaño y la posición de la ventana.
   - Catppuccin Mocha continúa como tema activo; no se introduce un selector de temas en esta fase.

2. **Vistas previas**
   - Activar o desactivar las vistas previas al pasar el puntero.
   - Configurar el tiempo de espera. Valor inicial: 2 segundos.
   - Mantener una presentación muy pequeña; tamaño objetivo inicial: 64 × 64 píxeles.
   - Compresión elevada para generar archivos derivados de pocos KB. El formato y la calidad exactos se validarán en la implementación.
   - Límite de caché y opción para limpiar únicamente la caché regenerable.
   - La asignación manual de imagen se realiza desde el producto mediante «Asignar imagen de vista previa»; también debe permitirse reemplazarla o retirarla.

3. **Instalación**
   - Preferencias de confirmación antes de sobrescribir archivos.
   - Mostrar un resumen de los resultados al terminar una instalación.
   - Las opciones de comodidad no pueden desactivar respaldos necesarios, comprobaciones de ownership, protección de rutas ni recuperación transaccional.

4. **Cuarentena**
   - Antigüedad predeterminada para señalar elementos antiguos (valor inicial propuesto: 30 días).
   - Aviso al iniciar cuando haya elementos antiguos.
   - Acceso a la carpeta de cuarentena de la biblioteca activa.
   - Nunca eliminar automáticamente elementos por antigüedad; la eliminación definitiva sigue requiriendo una acción expresa del usuario.

5. **Datos y mantenimiento**
   - Abrir la carpeta local de datos de Daz-Manager.
   - Consultar el espacio ocupado por datos de biblioteca, respaldos y caché.
   - Limpiar cachés regenerables, sin incluir registros de instalación, manifiestos, suplementos, respaldos ni datos necesarios para la restauración.
   - Mostrar la versión del programa.

**Alcance de almacenamiento:**
- Globales: bloqueo/reorganización de pestañas, tamaño/posición de ventana y preferencias generales de vistas previas (activación, retardo, tamaño, compresión y límite de caché).
- Por biblioteca: asociaciones de imágenes manuales con productos, antigüedad/avisos de cuarentena y cualquier preferencia que afecte a los datos de esa biblioteca.
- Los valores locales permanecen dentro de daz_manager_datos/, excluidos de Git y de los ZIP de actualización.

No se implementará un panel que exponga detalles internos innecesarios ni controles para desactivar protecciones críticas. La primera implementación debe priorizar el botón de engranaje, el bloqueo de pestañas y las preferencias de vistas previas; las demás categorías podrán incorporarse progresivamente.

El historial de assets retirados descrito en 16.18 continúa siendo un sistema independiente de Configuración y de las vistas previas. No se implementa como parte de este cambio documental.


### 16.21. Implementación inicial de Configuración y vistas previas — 14 de diciembre de 2026

**Configuración**
- Botón Lucide `settings` en la esquina superior derecha, junto a «Cambiar…». Abre una ventana independiente con cinco categorías; no crea una sexta pestaña principal.
- Las pestañas quedan bloqueadas por defecto (`lock_tabs=true`); se pueden desbloquear y restaurar el orden inicial.
- Se puede recordar la geometría de la ventana.
- La confirmación antes de sobrescribir archivos permanece obligatoria. El resumen de instalación puede ocultarse solo en operaciones correctas; los errores siempre se notifican.
- La antigüedad y los avisos de cuarentena se guardan en `settings.json` dentro del espacio local de la biblioteca activa (30 días por defecto). Nunca se ejecuta una purga automática.
- Datos y mantenimiento muestra las rutas de datos globales y de la biblioteca actual y permite abrirlas.

**Vistas previas**
- En Productos, el usuario puede asignar, reemplazar o quitar manualmente una imagen.
- La copia se guarda en `daz_manager_datos/libraries/<id>/previews/`, con nombre derivado de la identidad estable del asset. Se usa AssetDatabase ID, después ID de instalación y finalmente la clave histórica del producto.
- La imagen fuente no se modifica, mueve ni necesita permanecer en su ubicación original.
- La copia se genera como JPEG, máximo 64 × 64 px y calidad configurable (55 por defecto), centrada sobre fondo Catppuccin.
- Aparece al mantener el puntero sobre la fila raíz del producto durante el retardo configurado (2 segundos por defecto). Abandonar la fila cancela o cierra la vista previa y no se cambia el alto de las filas.
- El tamaño en pantalla puede ser 48 o 64 px. La caché de pixmaps de Qt tiene límite configurable en MB; vaciarla no elimina copias JPEG asignadas.
- La selección automática de una imagen representativa DAZ sigue pendiente. No se infiere ni se elige una imagen arbitraria en esta fase.

**Limitaciones**
- La calidad configurada se aplica al asignar o reemplazar una imagen. Las ya guardadas no se regeneran automáticamente al cambiar esos valores.
- Quitar la vista previa solo elimina su copia derivada, nunca el producto ni el archivo fuente.
- El historial de assets retirados continúa pendiente y no forma parte de esta implementación.

### 16.22. Rediseño de vistas previas siguiendo el patrón Hover Preview List — 14 de diciembre de 2026

**Referencia visual aportada por el usuario:** [Hover Preview List — Framer](https://www.framer.com/marketplace/components/hover-preview-list/).

El usuario aclara que la vista previa no debe parecer un icono ni una miniatura pequeña junto a la fila. La experiencia deseada se aproxima al componente de Framer: una lista de elementos y una imagen de cada elemento que aparece cerca del puntero y lo sigue mientras se recorre la lista.

La referencia describe una imagen que aparece bajo el puntero con una transición suave, permanece siguiendo el cursor, cambia a la imagen de la siguiente fila sin regresar a su posición inicial y desaparece gradualmente al abandonar la lista. La vista se mantiene ligada a la ventana, no recortada dentro del área de la lista.

**Decisiones confirmadas por el usuario:**
- La vista previa debe ser considerablemente más grande y legible; deja de tratarse como un icono o miniatura de 48/64 px.
- La imagen flotante debe seguir el movimiento del cursor mientras este permanece sobre la fila del producto.
- El usuario considera adecuado exigir que el puntero permanezca sobre el mismo elemento durante **al menos 2 segundos** antes de mostrar la imagen. Este retardo es intencional: evita que las imágenes aparezcan constantemente al recorrer la lista y reduce las molestias visuales.
- La imagen debe desaparecer al abandonar el elemento/lista, con una transición discreta.
- Al pasar de una fila de producto a otra, la imagen correspondiente debe cambiar en el mismo lugar, sin un desplazamiento innecesario o una animación de regreso al punto inicial.
- La vista flotante no debe cambiar la altura de las filas, mover el árbol ni quedar recortada por los límites del widget de lista.
- Se mantiene la asignación manual de imágenes por producto en esta fase. No se autoriza elegir imágenes DAZ automáticamente ni mostrar imágenes inventadas.

**Aspectos técnicos y visuales que deben diseñarse en la próxima sesión:**
- Definir un tamaño visual apropiado y su posible configuración. El valor exacto queda pendiente; no conservar como requisito el límite actual de 48/64 px.
- Definir resolución de la copia derivada y calidad de compresión para que la imagen se vea nítida al tamaño de presentación sin consumir espacio excesivo. El límite actual de 64 × 64 px y calidad 55 ya no satisface el objetivo visual y debe revisarse.
- Seguir el cursor con un pequeño offset para no ocultar el puntero ni el texto bajo él.
- Mantener la ventana flotante dentro del área visible de pantalla, invirtiendo su posición cuando se aproxime a los bordes.
- Evitar que el popup sea recortado por el viewport, el árbol o contenedores con clipping. Evaluar una ventana flotante independiente anclada a coordenadas globales.
- Definir transiciones suaves de aparición, sustitución y desaparición; no añadir efectos decorativos que distraigan.
- Considerar el rendimiento al mover el cursor: no volver a cargar ni decodificar la imagen en cada evento MouseMove; usar caché y actualizar únicamente la posición. Cambiar la imagen solo al entrar en otra fila.
- Confirmar el comportamiento al desplazarse por la lista, cambiar de pestaña, cambiar de biblioteca, minimizar o perder el foco de la ventana.

**Estado de implementación actual:** la implementación del commit `b3d460d` todavía usa imágenes JPEG reducidas a 64 × 64 px, tamaño visible de 48/64 px y popup situado al costado de la fila sin seguir al cursor. Es una primera versión funcional, pero no cumple el nuevo diseño. No debe confundirse con el comportamiento acordado aquí.

**Alcance de la siguiente sesión:**
1. Leer íntegramente este documento y revisar el HEAD real de la rama activa antes de modificar archivos.
2. Revisar el código actual de asignación, almacenamiento, caché, temporizador, popup y event filter.
3. Acordar los detalles pendientes del tamaño, calidad y transiciones antes de implementar.
4. Rediseñar el popup para que siga el patrón Hover Preview List, conservando el retardo mínimo de 2 segundos.
5. Actualizar pruebas para cubrir el retardo, seguimiento del cursor, cambio entre filas, cierre y límites de pantalla.
6. Actualizar README/changelog y este documento con los cambios realmente implementados.

Esta sección actualiza y prevalece sobre los requisitos anteriores de tamaño y posicionamiento de las vistas previas en 16.19, 16.20 y 16.21. Se conservan las decisiones anteriores que no entren en conflicto: asociación manual por identidad estable, originales intactos, almacenamiento local por biblioteca, carga bajo demanda y caché limitada.


### 16.23. Implementación del rediseño Hover Preview List — 14 de diciembre de 2026

**Rama:** `feat/install-path-rules-texture-backups`. La implementación se realizó sobre el HEAD `bf5232911bfebe180e95eaf0c98050c81f8c124e`, sin modificar `main`.

**Comportamiento implementado**
- La vista previa es una ventana flotante independiente que sigue las coordenadas globales del cursor, con un offset para no cubrir el puntero.
- El posicionamiento invierte horizontal o verticalmente el popup cuando se acerca a los bordes y limita su geometría al área disponible del monitor.
- La aparición y desaparición usan una transición breve de 140 ms. Al cambiar de producto, la imagen nueva sustituye a la anterior en el mismo popup.
- El retardo tiene un mínimo obligatorio de 2 segundos y se mantiene configurable hasta 5 segundos.
- Salir de la lista, desplazarse, cambiar de pestaña, ocultar/minimizar o perder el foco cancela la espera y cierra la vista previa.
- El seguimiento del cursor solo actualiza la posición; no vuelve a leer ni decodificar la imagen en cada movimiento. La carga sigue siendo bajo demanda y usa la caché de pixmaps existente.

**Dos comportamientos comparables desde Configuración > Vistas previas**
1. **Mantener la imagen anterior durante la espera:** la vista actual permanece visible mientras transcurren los 2 segundos (o el retardo configurado) del siguiente producto; después se sustituye en el mismo lugar.
2. **Ocultar la imagen mientras espera la siguiente:** la vista actual desaparece al entrar en otra fila y la siguiente solo aparece cuando termina su propio retardo.

La opción predeterminada es mantener la imagen anterior. El usuario puede alternar ambas opciones desde Configuración, sin editar archivos ni reiniciar el programa.

**Parámetros iniciales configurables**
- Tamaño visible: 220, 280 o 340 px; valor predeterminado 280 px.
- Resolución de la copia derivada: 384, 512 o 768 px; valor predeterminado 512 px.
- Calidad JPEG: 55–95; valor predeterminado 85.
- Caché: 8–128 MB; valor predeterminado 32 MB.
- Retardo: 2–5 segundos; valor predeterminado 2 segundos.

La imagen fuente continúa intacta. La copia se almacena por biblioteca, conserva la proporción y se centra sobre el fondo Catppuccin Mocha. Las imágenes asignadas antes de este cambio no se regeneran automáticamente: para beneficiarse de la nueva resolución y calidad, habrá que volver a asignarlas desde Productos.

**Pruebas añadidas**
- Preferencias predeterminadas y selección de ambos modos.
- Respeto del mínimo de 2 segundos.
- Generación de copia de 512 × 512 px sin alterar el original.
- Programación del cambio de producto y seguimiento de coordenadas del cursor.

**Validación pendiente:** las pruebas se añadieron al repositorio, pero todavía no se ejecutó la suite ni se confirmó CI en esta iteración. No considerar esta versión validada hasta completar esa comprobación en Windows/Python 3.12.

El rediseño queda implementado en la rama de desarrollo. No se integró en `main`, no se publicó una Release y no se modificaron datos locales ni la carpeta `daz_manager_datos/`.


### 16.24. Menú desplegable de Configuración y refinamiento del retardo — 14 de diciembre de 2026

**Referencia visual aportada por el usuario:** menú desplegable de Shadcn UI con trigger, contenido flotante, grupos y separadores. Se toma como referencia de estructura y comportamiento, no como dependencia de React ni como código para incorporar.

**Comportamiento acordado e implementado**
- Configuración se presenta como un panel flotante anclado visualmente al botón de la esquina superior derecha; no es una ventana convencional ni un menú compacto.
- El panel ocupa casi toda el área disponible del monitor donde se encuentra la ventana principal, dejando un margen exterior de aproximadamente 32 px para que un clic fuera permita cerrarlo.
- El panel conserva las cinco categorías y todos los controles existentes; no se eliminan opciones de configuración.
- El icono del botón es Lucide `settings`. Al abrir, gira 45° en sentido horario (un paso entre posiciones de los dientes del engranaje); al cerrar, vuelve a 0°. No realiza una vuelta completa.
- El panel se expande desde el icono mediante animación de geometría y opacidad y se contrae hacia él al cerrarse.
- Se añade un botón X en la esquina superior izquierda del panel.
- El panel se cierra con la X, al pulsar de nuevo el engranaje, al hacer clic fuera, al pulsar Escape o al cambiar a otra aplicación.
- La detección de clic exterior se basa en las coordenadas globales reales del puntero y los límites del panel/ancla, no en la identidad del widget que recibió el evento. Ningún clic dentro del panel debe cerrarlo; los botones, selectores, pestañas y demás controles deben seguir funcionando.
- Los cambios se guardan únicamente con «Guardar». Cancelar, la X, el engranaje o un clic exterior descartan los cambios no guardados.
- El tamaño del panel se calcula a partir del área disponible del monitor, respetando el margen exterior incluso en pantallas con barras del sistema.

**Retardo de vistas previas**
- El mínimo configurable se reduce de 2 a **0,5 segundos**.
- El máximo continúa en **5 segundos**.
- El incremento del control es de **0,5 segundos**.
- Valor predeterminado: **2 segundos**.
- La validación de preferencias guardadas y la configuración visible aceptan el nuevo rango de 500 a 5000 ms.

**Alcance preservado**
- No cambia la asignación manual de imágenes, el almacenamiento por biblioteca, la caché ni la resolución.
- Se conservan los dos comportamientos al cambiar de producto: mantener la imagen anterior durante la espera u ocultarla hasta que aparezca la siguiente.
- La transición de las imágenes permanece en fade al aparecer y desaparecer; no se agregan efectos distintos a las vistas previas.
- No se modifica `main`, no se publica una Release y `daz_manager_datos/` permanece fuera del repositorio y de los ZIP.

**Validación**
- Se actualizan las pruebas de rango para comprobar 0,5 y 5 segundos, el cierre X y los controles de configuración existentes.
- La suite debe ejecutarse en GitHub Actions con Windows y Python 3.12 antes de considerar validada la implementación.


### 16.25. Corrección de interacción y tamaño del panel de Configuración — 14 de diciembre de 2026

**Problemas reportados durante la prueba manual**
- El panel se cerraba al pulsar botones y otros controles de su interior.
- El panel de 650 × 500 px ocupaba demasiado poco espacio de pantalla.
- El giro completo de 360° del engranaje era excesivo.

**Correcciones implementadas**
- La detección de clic exterior ahora utiliza la posición global del evento de ratón y comprueba si está dentro de la geometría real del panel o del botón que lo abre. Ya no depende de que el objeto receptor sea un QWidget descendiente directo; esto evita falsos cierres en botones, selectores, listas, páginas y viewports.
- El panel se expande hasta casi todo el área disponible del monitor activo, con un margen exterior de 32 px en cada lado. Ese margen permanece libre para cerrar con un clic externo.
- Se conserva el botón X y el cierre con Escape, clic externo, pérdida de activación de la aplicación o segundo clic en el botón de Configuración.
- El botón conserva el icono Lucide `settings`.
- La animación del engranaje se limita a 45° en sentido horario al abrir y vuelve a 0° al cerrar: equivale a avanzar un diente, sin una rotación completa.
- Se mantiene la expansión/contracción geométrica del panel y su transición de opacidad.
- Se mantienen todas las categorías y controles. «Guardar» aplica los cambios; los demás métodos de cierre descartan los cambios pendientes.

**Pruebas de regresión añadidas**
- El panel ocupa el área disponible menos los márgenes acordados.
- Un clic cuya coordenada global cae dentro del panel no activa el cierre, aunque el evento lo reciba un control hijo.
- Un clic externo sí solicita el cierre.
- La animación del engranaje termina en 45° al abrir y en 0° al cerrar.

**Validación**
- Ejecutar la suite completa en GitHub Actions (Windows/Python 3.12) y revisar el resultado antes de distribuir el ZIP.
- Probar manualmente todos los controles del menú, guardar/cancelar, X, Escape y clic externo en una pantalla real.
- No modificar `main`, no publicar una Release y mantener `daz_manager_datos/` fuera de los cambios y paquetes.


### 16.26. Corrección del icono de Configuración — 14 de diciembre de 2026

**Incidencia reportada por captura del usuario:** el botón de Configuración no mostraba el engranaje de Lucide `settings`, sino una figura hexagonal deformada con un dibujo irregular en el centro.

**Causa técnica:**
- El path SVG almacenado en `LUCIDE_ICON_PATHS["settings"]` no era el de Lucide: era una aproximación dibujada a mano. Se confirmó renderizando el icono original y comparándolo con la captura.
- Además, `RotatingSettingsButton` rotaba el pixmap con `QPixmap.transformed()`. Esa operación amplía la caja del pixmap (hasta √2 a 45°) y Qt reducía luego la imagen al tamaño del icono, de modo que el engranaje se encogía mientras giraba.
- El icono se rasterizaba a 18 × 18 px reales, sin sobremuestreo.

**Corrección aplicada:**
- Se sustituyó el path por la geometría oficial de Lucide `settings`, obtenida de `lucide-static` 1.91.0 (licencia ISC): un path de contorno y un círculo central de radio 3.
- Nuevo `_lucide_pixmap()`: renderiza a 4× de resolución con suavizado, rota con `QPainter` alrededor del centro dentro de un lienzo lógico fijo y marca el pixmap con `devicePixelRatio`.
- `RotatingSettingsButton` guarda nombre, color y tamaño del icono y vuelve a renderizar en cada ángulo en lugar de transformar un pixmap ya reducido.
- No cambian el comportamiento ni los ángulos acordados en 16.24 y 16.25: giro de 45° en sentido horario al abrir y regreso a 0° al cerrar.

**Observación sobre el ángulo (decisión pendiente del usuario):** el engranaje oficial de Lucide tiene **seis** dientes, por lo que un «paso de un diente» equivale a 60°, no a 45°. La justificación de «ocho posiciones» que figuraba en el comentario del código partía del icono dibujado a mano y era incorrecta; el comentario se corrigió. Se mantienen los 45° porque son el valor que el usuario pidió explícitamente. Si se prefiere que el engranaje avance exactamente un diente, bastaría cambiar el ángulo final a 60°.

**Pruebas añadidas:**
- El path de `settings` coincide con la geometría oficial (un path y el círculo central).
- El pixmap rotado conserva su tamaño lógico de 18 × 18 px para cualquier ángulo.
- La imagen a 60° coincide con la de 0° (simetría de seis dientes) y la de 45° no; protege contra volver a una geometría inventada.
- El botón conserva `iconSize` de 18 × 18 px durante la rotación.

**Validación local (Linux, PySide6 6.12.1, modo offscreen):** 100 pruebas aprobadas con la suite completa, excepto `test_saved_tab_order_keeps_each_page_attached_to_its_label`, que se queda bloqueada en este entorno. El mismo bloqueo ocurre sobre el commit `2a37d11` sin los cambios de esta sección, por lo que no es una regresión introducida aquí. La validación definitiva sigue siendo la CI de GitHub Actions en Windows/Python 3.12.

**Estado de CI al iniciar esta sesión:** las ejecuciones de la rama seguían en cola o en curso. La ejecución 49422813949 correspondía al commit `d96c584`, no al HEAD `2a37d11`, y no tenía resultado terminal. No se debe registrar ninguna de ellas como aprobada hasta consultar su conclusión.

**Alcance preservado:** sin cambios en `main`, sin Release y sin tocar `daz_manager_datos/`.


### 16.27. Resultado de la prueba manual y decisiones para la siguiente sesión — 14 de diciembre de 2026

**Entorno de la prueba (capturas del usuario):** Windows, pantalla de 1920 × 1080, escala de Windows **100 %**, ventana de Daz Manager acoplada a la **mitad derecha** de la pantalla (aprox. 960 px de ancho, no maximizada). Código probado: commit `4f85967`.

**Resultado**
- El icono ya es el engranaje oficial de Lucide `settings`: **confirmado por el usuario**. La corrección de 16.26 queda validada visualmente.
- El usuario indica que el resto del comportamiento del panel funciona correctamente.
- La interfaz le resulta muy pequeña al 100 % de escala y, por ello, **no aprecia bien el giro** del engranaje. Es una observación **sujeta a cambios**: no hay todavía una decisión de tamaño.

**Decisión: la rotación del engranaje es de 60°, no de 45°.** El valor de 45° fue un error del usuario al pedirlo; se corrige lo indicado en 16.24 y 16.25. El engranaje oficial tiene seis dientes, de modo que 60° equivale exactamente a avanzar un diente, y al cerrar vuelve a 0°.
- Estado: **implementada** en `chore/dev-environment-handoff`; el código y la prueba de regresión verifican 60° al abrir y 0° al cerrar (sección 16.30).
- Cambio mínimo: valor final de `_animate_settings_button()` y la comprobación correspondiente en `test_settings_gear_rotates_one_tooth_clockwise_and_returns`.
- Consecuencia a tener en cuenta: por la simetría de seis dientes, la posición final a 60° es visualmente idéntica a la inicial; el giro solo se aprecia **durante** la animación, no comparando el icono abierto y cerrado. Si el usuario sigue sin apreciarlo, las palancas posibles son el tamaño del icono (hoy 18 px en un botón de 36 × 34 px), la duración (hoy 260 ms) y la escala general de la interfaz. Ninguna está decidida.

**Error confirmado: el panel de Configuración no se adapta a la posición del programa.**
- Síntoma: con la ventana acoplada a la derecha, el panel se despliega como si el programa estuviera a pantalla completa; ocupa casi todo el monitor (aprox. x 80–1888, y 32–1048) y cubre el área fuera de la ventana.
- Causa localizada en el código: `SettingsDialog._target_geometry()` calcula el tamaño con `QApplication.screenAt(...).availableGeometry()`, es decir, con el monitor, y no con la geometría de la ventana principal.
- Este error **prevalece sobre el criterio de 16.24 y 16.25** («casi toda el área disponible del monitor»): el panel debe adaptarse a la ventana del programa. El usuario lo declara un bug que debe corregirse.
- Comportamiento esperado: el panel se despliega dentro del área de la ventana principal en la posición donde esté, y no sobre el resto de la pantalla.
- Detalles **propuestos, pendientes de confirmar** con el usuario al implementar: conservar un margen exterior de 32 px respecto a la ventana principal para poder cerrar con un clic fuera; limitar el resultado al área disponible del monitor donde está la ventana; qué hacer si la ventana se mueve o se redimensiona con el panel abierto (recalcular o cerrar); tamaño mínimo utilizable cuando la ventana es muy pequeña.
- Pruebas requeridas: ventana acoplada a la derecha y a la izquierda; ventana parcialmente fuera de pantalla; ventana en un segundo monitor; ventana pequeña; clic exterior dentro del margen sigue cerrando; la prueba actual que exige «área disponible menos márgenes» debe sustituirse por una que use la geometría de la ventana.
- No se dispone de Windows ni de pantalla real en el entorno del asistente (Qt corre en modo offscreen): la geometría se prueba con ventanas simuladas y la comprobación final la hace el usuario.

**Plan de la siguiente sesión (orden recomendado)**
1. Leer este documento completo y `docs/ENTORNO_DE_DESARROLLO.md`; ejecutar el arranque de sesión descrito allí.
2. Comprobar con `ci_status.py` el resultado de GitHub Actions del commit `4f85967` y del HEAD de la rama. Registrar cada resultado asociado a su commit.
3. Rotación del engranaje a 60° y prueba actualizadas; ver sección 16.30.
4. Corregir la geometría del panel para que siga a la ventana principal, con pruebas de posición.
5. Con el usuario, decidir si hace falta aumentar el icono, alargar la animación o revisar la escala de la interfaz.
6. Actualizar este documento, `CHANGELOG.md` y `README.md`; entregar el ZIP verificado.

**Prácticas de trabajo adoptadas para evitar pérdidas de tiempo**
- La CI de Windows/Python 3.12 es la validación definitiva. No se declara aprobado ningún commit sin consultar el resultado terminal de **su** ejecución; cada resultado se registra indicando el commit exacto.
- Las pruebas locales se ejecutan con `tools/dev/run_tests.py`, con límite de tiempo, y no con un `unittest discover` sin límite.
- Los iconos Lucide se toman del paquete oficial; se verifican renderizándolos.

**Continuación de rama:** las herramientas y este registro están en la rama `chore/dev-environment-handoff`, creada a partir de `feat/install-path-rules-texture-backups` en `4f85967`. Contiene todo el código de esa rama más `tools/dev/`, `requirements-dev.txt` y `docs/ENTORNO_DE_DESARROLLO.md`. Los cambios de la siguiente sesión se realizan sobre esta rama. No se modifica `main`, no se publica una Release y `daz_manager_datos/` permanece fuera del repositorio y de los ZIP.

### 16.28. Herramientas de desarrollo y traspaso entre sesiones — 14 de diciembre de 2026

Se añadió el directorio `tools/dev/` y `docs/ENTORNO_DE_DESARROLLO.md` para que cada sesión nueva pueda empezar sin reconstruir el entorno:
- `setup_env.sh`: instala `requirements-dev.txt` (PySide6 Essentials y Pillow) y verifica `gh`.
- `run_tests.py`: ejecuta la suite por módulos en subprocesos con límite de tiempo, aísla las pruebas bloqueadas y gestiona `known_hangs.txt`.
- `ci_status.py`: consulta GitHub Actions por SHA y no da por buena una ejecución de otro commit.
- `build_zip.py`: genera y verifica el ZIP limpio para el usuario.
- `render_icon.py`: renderiza iconos Lucide en varios ángulos para revisarlos.
- `known_hangs.txt`: registra `test_saved_tab_order_keeps_each_page_attached_to_its_label`, que se bloquea en el entorno Linux/offscreen también sobre el commit `2a37d11` sin los cambios de 16.26. Su validación definitiva sigue siendo la CI de Windows.

Estas herramientas no forman parte de la aplicación: no cambian `requirements-gui.txt`, el lanzador ni el comportamiento del programa, y el usuario no necesita ejecutarlas.

### 16.29. Mensaje de traspaso obligatorio al final de cada sesión — 14 de diciembre de 2026

**Acuerdo del usuario:** al finalizar cada sesión, Claude debe enviarle un mensaje con todo lo que necesite para iniciar la siguiente, redactado en el mismo formato que él usa para abrir un chat nuevo, de modo que pueda copiarlo y pegarlo sin editarlo.

Reglas:
- El mensaje se envía en la **respuesta final** de la sesión, dentro de un bloque de código, y se escribe después de actualizar este documento y de generar el ZIP, para que coincida con lo realmente entregado.
- No sustituye al documento maestro: lo resume y remite a las secciones que hay que leer.
- Contenido mínimo: repositorio; rama activa y SHA del último commit; qué leer antes de actuar; qué se hizo; estado de CI **por commit** (aprobado, fallido o sin resultado); tareas inmediatas en orden; decisiones que dependen del usuario; datos de su entorno que afectan al trabajo; acuerdos vigentes; y la orden de enviar un mensaje de traspaso equivalente al terminar la sesión siguiente.
- Si la sesión se interrumpe o el usuario indica que es la última tarea, el mensaje se envía en ese momento.
- La plantilla y la lista de contenido están en `docs/ENTORNO_DE_DESARROLLO.md`, sección 7, y se actualizan allí si el usuario cambia el formato.
- Este requisito se suma a los acuerdos permanentes: no modificar `main`, no publicar Releases, no tocar `daz_manager_datos/`, mantener PySide6, Lucide y Catppuccin Mocha, actualizar este documento con cada decisión y cambio, y entregar un ZIP verificado tras cada modificación.


### 16.30. Implementación de la rotación de 60° del engranaje — 14 de diciembre de 2026

- Se implementa la decisión de 16.27: el botón Lucide `settings` gira **60° en sentido horario** al abrir y regresa a **0°** al cerrar.
- Se actualiza `DazManagerWindow._animate_settings_button()`; la duración se mantiene en 260 ms y el tamaño del icono permanece en 18 × 18 px. No se cambia todavía la escala general de la interfaz ni el tamaño del botón.
- Se actualiza `test_settings_gear_rotates_one_tooth_clockwise_and_returns` para exigir 60° al abrir y 0° al cerrar.
- El engranaje de seis dientes es simétrico cada 60°: su estado final se ve igual al inicial. El giro se aprecia durante la animación; no es un cambio permanente de orientación.
- Esta modificación no resuelve el error de geometría del panel. Ese trabajo queda separado y requiere acordar margen, política al mover la ventana y tamaño mínimo del panel.
- La validación automatizada corresponde a la CI de Windows/Python 3.12 del nuevo commit. No se considera aprobada hasta que la ejecución asociada termine con conclusión `success`.



### 16.31. Geometría del panel de Configuración y tamaño del engranaje — 14 de diciembre de 2026

**Decisiones del usuario y comportamiento aplicado**
- El margen interior del panel será de **50 px** respecto a los cuatro bordes del área cliente de la ventana principal. Sustituye el margen previo de 32 px.
- El panel se calcula usando la posición y el tamaño reales de la ventana principal, no el área completa del monitor. En ventanas parcialmente fuera de pantalla se limita a la intersección visible con el monitor donde está el botón de Configuración.
- Si la ventana principal se mueve o redimensiona con el panel abierto, el panel permanece abierto y actualiza su geometría para seguirla. Los eventos Move/Resize se sincronizan después de que Qt haya actualizado la geometría global.
- Tamaño mínimo de diseño: **420 × 320 px**. Cuando el espacio interior disponible es menor, el mínimo efectivo se adapta al rectángulo posible y el área central del panel pasa a ser desplazable. La barra lateral reduce su ancho en ventanas estrechas.
- El botón Lucide `settings` aumenta de **18 × 18 px a 24 × 24 px** y el botón pasa de 36 × 34 px a 42 × 40 px. La rotación se mantiene en **60°** al abrir y 0° al cerrar; la duración continúa en 260 ms. No se cambia la escala global de la interfaz.

**Implementación y pruebas**
- `SettingsDialog._target_geometry()` usa el rectángulo global del área cliente de la ventana principal y lo ajusta con el margen solicitado; la geometría del monitor solo se utiliza para contener la parte visible del panel.
- Se añade seguimiento de eventos Move/Resize de la ventana principal. El cambio de tamaño ajusta también los mínimos temporales y el ancho de categorías.
- El cuerpo de Configuración queda dentro de un `QScrollArea` para mantener accesibles los controles en ventanas pequeñas.
- Las pruebas cubren ventana acoplada a izquierda/derecha, ventana parcialmente fuera de pantalla, monitor secundario simulado, ventana pequeña y seguimiento al mover/redimensionar, además del nuevo tamaño del icono y la rotación de 60°.
- Las coordenadas multi-monitor y de ventana real se prueban de forma simulada en Linux/offscreen; la validación visual final de escritorio debe realizarse en Windows con la ventana acoplada.

Esta sección prevalece sobre los tamaños/márgenes anteriores del panel y las observaciones pendientes sobre el tamaño del icono en 16.27, 16.24 y 16.25. Se conservan el cierre por X/Escape/clic exterior, los controles existentes, el guardado explícito y el tema Catppuccin Mocha.


### 16.32. Cierre de sesión y siguiente fase: investigación de la documentación de DAZ Studio — 15 de diciembre de 2026

**Resultado de la prueba visual Fluent**
- El usuario no aprobó la propuesta de interfaz Fluent inspirada en Windows 11 y pidió retirarla completamente.
- Se restableció la rama `chore/dev-environment-handoff` al commit `0d3f8b27d90ae9866eb0d9014bf50fe387c3fc7d`, el estado exacto anterior al experimento.
- La operación fue verificada: la rama quedó en ese SHA; `main` y las demás ramas no se modificaron.
- No se debe reintroducir Fluent, QFluentWidgets ni la prueba visual en futuras sesiones, salvo que el usuario lo solicite expresamente.
- Se mantiene como dirección de interfaz la GUI original: PySide6, Lucide y Catppuccin Mocha.

**Objetivo de la siguiente sesión**
- No comenzar implementaciones todavía. La siguiente sesión estará dedicada a investigación técnica basada en la documentación oficial de DAZ Studio.
- Localizar y leer la documentación oficial relevante, priorizando guías de usuario, documentación de gestión de contenido/bibliotecas y documentación de scripting/API cuando corresponda.
- Investigar, con fuentes verificables, cómo DAZ Studio representa, registra y administra productos y contenido instalado; el papel y estructura de los archivos manifest y supplement (.dsx); las rutas de contenido y reglas de instalación; y qué mecanismos documentados existen para identificar, categorizar, localizar y retirar contenido.
- Distinguir claramente entre comportamiento oficialmente documentado, comportamiento observado mediante pruebas y supuestos de diseño de Daz-Manager. No convertir una hipótesis en requisito ni modificar el programa durante la fase de investigación sin aprobación del usuario.
- Registrar enlaces directos a las fuentes oficiales, títulos/secciones consultadas, hallazgos, limitaciones y preguntas pendientes. Si la documentación oficial no cubre un punto, indicarlo y buscar una fuente técnica complementaria sin presentarla como documentación oficial.
- Al terminar la investigación, presentar conclusiones y una propuesta técnica para que el usuario decida qué cambios, si alguno, pasan a planificación e implementación.

**Estado de trabajo al cierre**
- Rama activa: `chore/dev-environment-handoff`.
- HEAD: `0d3f8b27d90ae9866eb0d9014bf50fe387c3fc7d`.
- No se modificó `main`, no se publicó Release y `daz_manager_datos/` permanece fuera del repositorio.
- El experimento Fluent fue descartado; no forma parte del diseño aprobado ni del plan de trabajo.


### 16.33. Primera implementación del explorador de personalización de assets — 15 de diciembre de 2026

**Motivo y alcance acordado**
- El usuario quiere poder conservar partes concretas de un producto DAZ (por ejemplo, algunas poses o variantes de cabello), retirar lo que no utiliza y reorganizar lo conservado mediante carpetas y categorías propias.
- Se acuerda empezar por una pestaña independiente llamada **Personalizar**, separada de Instalar ZIP, Detección manual, Productos, Cuarentena y Texturas.
- El usuario informa que el intento de debugging anterior falló y no produjo cambios. Se verificó el repositorio antes de comenzar: la rama activa seguía en chore/dev-environment-handoff, HEAD 5868f05553f0ba5b8b0f3a595901a363aa4545de. No se encontró una rama posterior con cambios de debugging.
- Se creó feat/asset-customization-explorer directamente desde ese HEAD, sin modificar main ni las demás ramas.

**Implementación inicial**
- Nuevo módulo core/dson.py: lectura de DUF/DSF como JSON UTF-8 o contenedor comprimido zlib (con fallback gzip), límite de 128 MiB por archivo, extracción básica de asset_info y búsqueda de referencias a archivos.
- Nuevo módulo ui/asset_customization.py: exploración asíncrona de la biblioteca seleccionada, listado de DUF/DSF, filtro por ruta/nombre, panel de detalles y miniatura del archivo seleccionado.
- La búsqueda de miniaturas admite ambos estilos documentados por DAZ: sufijo discreto .duf.png / .dsf.png y sufijo inclusivo .png.
- La pestaña se integra como sección independiente en la GUI PySide6. El tema sigue siendo Catppuccin Mocha y los iconos de pestañas siguen siendo Lucide.
- Se añaden pruebas unitarias para DSON sin compresión, DSON zlib, rechazo de JSON ajeno, resumen de referencias y nombres de miniaturas.
- Se actualizan las pruebas de la ventana para comprobar la nueva pestaña y se documenta el alcance en docs/GUI_DISENO.md y CHANGELOG.md.
- No se añadió ninguna dependencia externa. La implementación usa la biblioteca estándar de Python y PySide6 Essentials existentes.

**Límites deliberados de esta primera fase**
- La pestaña es de solo lectura: no mueve, renombra, categoriza ni elimina archivos.
- La exploración se limita a 20.000 archivos DUF/DSF y la lectura individual a 128 MiB.
- La miniatura se muestra al seleccionar el archivo, en el panel de detalles. No se carga una galería masiva ni se decodifican todas las miniaturas de la biblioteca.
- El resumen de referencias es preliminar; todavía no constituye un grafo completo de dependencias. No usarlo para borrar archivos.
- La interpretación DSON debe validarse con archivos reales de distintos tipos y productos. No se debe asumir que todos los DUF/DSF tienen el mismo esquema o que toda referencia textual es una dependencia eliminable.

**Siguientes pasos**
1. Comprobar CI de Windows/Python 3.12 para el HEAD exacto de esta rama y corregir cualquier fallo antes de entregar.
2. Verificar importación, compilación y suite de pruebas con límites de tiempo.
3. Validar visualmente en Windows que la nueva pestaña se muestra correctamente y que las miniaturas DAZ aparecen para archivos que dispongan de ellas.
4. Probar varios ejemplos reales: una pose DUF, un preset de material, un cabello con geometría DSF, un archivo de morph y un archivo comprimido.
5. Ampliar el lector para resolver URLs DSON a rutas físicas de biblioteca y construir un grafo de dependencias con referencias entrantes/salientes.
6. Solo después de validar ese grafo, diseñar la selección de elementos conservables y las operaciones de reorganización/eliminación con restauración.

**Entorno y acuerdos que continúan vigentes**
- Windows 10/11, Python 3.12, pantalla 1920×1080 al 100 %, ventana normalmente acoplada a la mitad derecha.
- El usuario no usa Git local: descarga ZIP desde GitHub.
- Mantener PySide6 + Lucide + Catppuccin Mocha; no reintroducir Fluent ni QFluentWidgets.
- No modificar main, no publicar Releases y no tocar ni incluir daz_manager_datos/.
- Actualizar el documento maestro y CHANGELOG con cada cambio; verificar CI por SHA exacto y entregar ZIP verificado tras cada modificación cuando se cierre la sesión.


### 16.34. Explorador inicial de personalización: lector DSON y miniaturas — 15 de diciembre de 2026

**Estado de la rama y depuración**
- La implementación se desarrolla en `feat/asset-customization-explorer`, creada a partir de `chore/dev-environment-handoff` en `5868f05553f0ba5b8b0f3a595901a363aa4545de`. No se modifica `main`.
- Al revisar la rama se encontró que la primera implementación ya estaba presente, pero su bloque de error en `ui/asset_customization.py` contenía una cadena f-string partida por saltos de línea sin escapar, lo que impedía importar/compilar el módulo. Se corrigió para usar `\n`.
- Se corrigió también la detección preliminar de referencias con rutas Windows: ahora reconoce separadores de barra inversa simple. Se añadió una prueba unitaria para ese caso.
- Último commit de esta fase: `218e08afa941466e4ac997f99561a47e0965a0cc`. La CI de este SHA debe consultarse y registrarse por separado; no se presume aprobada.

**Alcance implementado**
- Pestaña independiente **Personalizar**, con icono Lucide `layers`, integrada en la GUI PySide6 y con tema Catppuccin Mocha.
- Escaneo asíncrono de la biblioteca seleccionada para localizar archivos `.duf` y `.dsf`; límite actual de 20.000 archivos.
- Lista con nombre, extensión y tamaño, filtro por ruta/nombre y panel de detalles.
- Lector DSON de solo lectura: JSON UTF-8 sin comprimir o contenedor zlib (más compatibilidad gzip), límite de 128 MiB para el tamaño del archivo de entrada, extracción inicial de `asset_info` y recolección heurística de referencias.
- Vista previa de miniaturas laterales: prioriza `.duf.png`/`.dsf.png` y utiliza `.png` como alternativa. La imagen se carga solo al seleccionar el archivo, mediante Qt; no se genera una galería masiva.
- No se añadió ninguna dependencia externa: el lector usa la biblioteca estándar de Python; la interfaz usa PySide6 Essentials ya incluido en `requirements-gui.txt`.

**Límites y seguridad**
- Esta fase es estrictamente de solo lectura. No renombra, mueve, categoriza ni elimina archivos.
- Las referencias encontradas son preliminares, no un grafo completo de dependencias. No deben usarse para decidir eliminaciones.
- La lectura DSON y las miniaturas deben probarse con archivos reales de distintos tipos y productos. No se garantiza que todos los DUF/DSF tengan el mismo esquema ni que cada referencia textual sea una dependencia física.
- El límite de 128 MiB se aplica al archivo de entrada; revisar más adelante la protección frente a datos comprimidos con expansión desproporcionada.
- Falta comprobar el cambio de biblioteca después de abrir la pestaña, el rendimiento con bibliotecas grandes y la visualización real de miniaturas en Windows.

**Próximos pasos**
1. Consultar CI de Windows/Python 3.12 para el SHA exacto `218e08afa941466e4ac997f99561a47e0965a0cc`.
2. Ejecutar las pruebas con `tools/dev/run_tests.py` y revisar la integración de la pestaña.
3. Probar en Windows miniaturas reales de DAZ y ejemplos DUF/DSF: pose, material, cabello, morph y geometría.
4. Ampliar la resolución de rutas DSON a archivos físicos y construir un grafo de dependencias antes de diseñar cualquier operación destructiva.
5. Mantener la personalización en modo lectura hasta que el usuario valide la interpretación de los archivos reales.

**Instalación de dependencias de ejecución**
- Desde la carpeta raíz del proyecto, en CMD de Windows con Python 3.12: `py -3.12 -m pip install -r requirements-gui.txt`.
- `requirements-gui.txt` contiene PySide6 Essentials. No se requiere instalar una biblioteca adicional para leer JSON, zlib o gzip.


### 16.35. Reorganización de Personalizar por productos registrados — 15 de diciembre de 2026

**Incidencia detectada en la primera vista previa**
- La pestaña Personalizar recorría toda la biblioteca con `os.walk` y presentaba todos los archivos DUF/DSF en una lista plana.
- Ese comportamiento no respeta la organización por producto que ya existe en la pestaña Productos y mezcla contenido perteneciente a instalaciones distintas.
- El usuario indicó que Personalizar debe basarse en Productos, conservar la separación y permitir trabajar sobre el producto elegido desde esa estructura.

**Corrección implementada para revisión**
- Se elimina el recorrido general de la biblioteca.
- La pestaña recibe el mismo conjunto de productos que se muestra en Productos, con sus nombres comerciales, claves y rutas registradas.
- El contenido se agrupa en nodos de producto; cada nodo contiene exclusivamente los archivos DUF/DSF registrados en ese producto.
- Los grupos conservan el orden de Productos (prioridad de estado y nombre comercial) y permanecen contraídos inicialmente.
- La lectura de tamaño, metadatos DSON y miniaturas sigue ocurriendo por archivo seleccionado; no se carga una galería masiva.
- Se validan las rutas relativas para impedir que registros malformados escapen de la biblioteca, y se omiten enlaces simbólicos.
- Al cambiar de biblioteca se limpia la lista de productos hasta que Productos se actualice con los registros de la nueva biblioteca.
- Se conserva el modo de solo lectura. No se habilitan todavía renombrados, movimientos, categorías físicas ni eliminaciones.

**Pruebas añadidas**
- Un producto registrado muestra únicamente su archivo DUF/DSF aunque exista otro archivo DSON suelto en la biblioteca.
- La vista mantiene el nombre comercial y el nodo de producto contraído.
- Sin productos registrados, Personalizar no presenta archivos independientes de la biblioteca.

**Validación pendiente antes de aprobar**
- Ejecutar suite y compilación en CI Windows/Python 3.12 para el SHA de esta corrección.
- Probar en Windows con varios productos reales, incluidos productos que comparten rutas o contienen numerosos DUF/DSF.
- Confirmar que al cambiar biblioteca la lista se refresca y no mezcla registros anteriores.
- La siguiente sesión debe revisar visualmente la organización y decidir la interacción de selección/edición antes de habilitar operaciones que modifiquen archivos.

**Estado:** vista previa corregida, pendiente de aprobación definitiva del usuario. No modificar main, no publicar Release y no tocar ni incluir `daz_manager_datos/`.


### 16.36. Jerarquía de subcarpetas en Personalizar — 15 de diciembre de 2026

**Defecto visual corregido**
- La vista ya agrupaba los archivos DUF/DSF por producto, pero insertaba todos los archivos como hijos directos del producto. Aunque sus rutas completas seguían disponibles en los datos, se perdía la jerarquía real de directorios en el árbol.
- El usuario confirmó continuar con una estructura que muestre las subcarpetas originales, no una lista plana.

**Comportamiento implementado**
- Cada producto registrado sigue siendo el nodo raíz y conserva el nombre comercial y el orden procedente de Productos.
- Los archivos DUF/DSF se insertan bajo los directorios reales de su ruta relativa a la biblioteca: producto → carpeta → subcarpeta → archivo.
- Las carpetas intermedias se crean una sola vez y se comparten visualmente entre los archivos del mismo producto. No se crean carpetas vacías: solo aparecen las que contienen archivos DUF/DSF registrados.
- El explorador sigue limitado a los archivos .duf y .dsf presentes en los registros de Productos. No se amplía todavía a texturas, geometrías, DSX u otros formatos.
- Los productos y las carpetas permanecen contraídos al cargar. El filtro busca por nombre y ruta de forma recursiva, mantiene visibles los ancestros de cada coincidencia y abre las ramas necesarias para mostrar el resultado.
- Seleccionar una carpeta muestra su ruta y una indicación de uso; seleccionar un archivo mantiene la vista DSON, los metadatos y la miniatura.
- Se conserva el modo de solo lectura y la validación existente de rutas y enlaces simbólicos. No se habilitan movimientos, renombrados, categorías ni eliminaciones.

**Pruebas**
- La prueba de interfaz comprueba la jerarquía de tres niveles antes del archivo, la presencia de dos DSON dentro de la misma subcarpeta y la exclusión de un archivo suelto no registrado.
- Se comprueba que el filtro recursivo deja visibles las carpetas ancestro, oculta el archivo que no coincide y expande la rama del resultado.

**Validación pendiente**
- Ejecutar CI Windows/Python 3.12 para el nuevo SHA exacto y corregir cualquier fallo.
- Revisar en Windows la jerarquía visual con productos reales y rutas profundas, además de comprobar el filtro y el cambio de biblioteca.
- Esta actualización sigue siendo una vista previa de solo lectura; no equivale a aprobar las futuras operaciones de personalización.

**Estado:** corrección de jerarquía implementada en feat/asset-customization-explorer; pendiente de CI y revisión del usuario. No modificar main, no publicar Releases y no tocar ni incluir daz_manager_datos/.


### 16.37. Corrección de CI de pestañas y ajustes de Personalizar — 15 de diciembre de 2026

**Incidencias revisadas y corregidas**
- **CI en GitHub Actions:** se verificó que los commits `0e8fb59` (Run 414) y `b00c6c8` (Run 415) fallaban en `Run unit tests` desde la incorporación de la sexta pestaña `Personalizar` (Run 395), porque dos pruebas de `tests/test_qt_main_window.py` (`test_saved_tab_order_keeps_each_page_attached_to_its_label` y `test_tabs_are_movable_have_icons_and_keep_handlers_after_reordering`) seguían esperando 5 pestañas. Ambas pruebas se actualizan para incluir `"Personalizar"` y `window.customization_tab`.
- **Orden predeterminado de pestañas:** se añade `"Personalizar"` a `DazManagerWindow._restore_default_tab_order()`.
- **Jerarquía de subcarpetas en Personalizar:** sobre la base de `b00c6c8` (árbol `Producto → Carpeta → Subcarpeta → Archivo`), se ajusta la ordenación de ramas en `ui/asset_customization.py` para mostrar siempre las subcarpetas antes que los archivos dentro del mismo directorio y se actualiza el encabezado a `Producto / carpeta / archivo`. Se amplía la prueba `test_customization_preserves_registered_product_subfolders_and_filters_recursively` para verificar ese orden.
- **Refresco automático al entrar en Personalizar:** `DazManagerWindow._on_tab()` dispara `refresh_products()` cuando se abre **Personalizar** y aún no hay productos cargados (por ejemplo, al iniciar o tras cambiar de biblioteca).
- Se mantiene el modo de solo lectura sin operaciones destructivas.

**Validación y estado**
- Compilación y pruebas no-Qt verificadas localmente; las pruebas Qt (`test_qt_main_window.py`) requieren validación en la CI de Windows/Python 3.12 una vez subido el commit, ya que el entorno Linux carece de `libEGL.so.1`.
- Pendiente: revisión visual en Windows del nuevo ZIP y aprobación definitiva de la estructura antes de diseñar las operaciones de personalización. No modificar `main`, no publicar Releases y no tocar ni incluir `daz_manager_datos/`.


### 16.38. Auditoría de salud del proyecto (solo lectura) — 15 de diciembre de 2026

**Base auditada:** commit local `ca79d50ab17a90a0ab944c5fce133fde94f1bcc9` (versión del ZIP `Daz-Manager-ca79d50.zip`). Sin cambios de código en esta auditoría.

**Hallazgos principales**
- **Fortaleza real:** el motor de instalación transaccional, el registro de activos, la cuarentena con rollback y conflictos, y el aislamiento de datos por biblioteca están bien resueltos y cubiertos por 33 pruebas específicas. La suite total suma 118 pruebas.
- **Concentración de código:** casi todo el programa vive en dos archivos grandes: `ui/qt_main_window.py` (4.842 líneas, `DazManagerWindow` con más de 100 métodos) y `core/manager.py` (3.263 líneas, 115 funciones). Es la principal fuente de dificultad de mantenimiento.
- **Cobertura asimétrica:** `Personalizar` tiene solo 2 pruebas de interfaz (jerarquía/filtro y ausencia de registros) y `core/dson.py` tiene 8; no hay pruebas de cambio de biblioteca en la UI de Personalizar ni de límites de descompresión DSON.
- **Riesgo técnico puntual:** `read_dson` limita la entrada a 128 MiB pero `zlib.decompress`/`gzip.decompress` se aplican sin límite de salida (posible expansión desproporcionada).
- **Bloqueo breve de interfaz:** `daz_ok()` ejecuta `tasklist` de forma síncrona (timeout de 6 s) en varios manejadores.
- **Silencios:** 26 bloques `except ...: pass` entre `core/manager.py` (14) y `ui/qt_main_window.py` (12), algunos legítimos de limpieza y otros ocultan errores.
- **Código heredado:** `core/manager.py` conserva el menú CLI interactivo (`main()`, `input()`) expuesto por `daz_manager.py`, ya no usado por la GUI.
- **Detalle de Personalizar:** si un producto se conserva o elimina en la pestaña Productos con Personalizar ya cargado, hay que pulsar «Cargar productos» (o volver a entrar estando vacío) para refrescar; el límite de 20.000 archivos puede cortar el listado de productos posteriores.

**Estado de ramas en el remoto**
- Incluidas ya en la rama activa (se pueden eliminar sin perder trabajo una vez confirmado): `main` (se conserva por acuerdo), `chore/dev-environment-handoff`, `feat/install-path-rules-texture-backups`, `feat/asset-manifest-registry`, `fix/dsx-root-manifest-handling` y `feat/asset-customization-explorer` (activa).
- No incluidas: `cleanup/repository-housekeeping` (3 commits antiguos sobre `main`, 230 commits por detrás; probablemente superada) y `arena/2240d374-daz-manager` (sin base común; espacio de trabajo automático).

**Plan recomendado (en orden)**
0. Subir `ca79d50` y confirmar CI en verde; limpiar las ramas acordadas dejando `main` intacta.
1. Pulir Personalizar: recarga automática tras cambios en Productos, aviso claro del límite de 20.000 y pruebas de UI de selección/filtro/miniaturas/cambio de biblioteca.
2. Dividir `core/manager.py` y `ui/qt_main_window.py` en módulos por responsabilidad sin cambiar comportamiento, usando la suite como red de seguridad.
3. Endurecer el lector DSON (límite de salida descomprimida), revisar los `except: pass` sensibles y retirar/aislar el CLI heredado.
4. Solo después, diseñar las operaciones de personalización no destructivas sobre un grafo de dependencias validado.

**Estado:** auditoría completada; pendiente decisión del usuario sobre limpieza de ramas y orden de las fases. No modificar `main`, no publicar Releases y no tocar ni incluir `daz_manager_datos/`.


### 16.39. Limpieza de código obsoleto y retirada del CLI heredado — 15 de diciembre de 2026

**Cambios aprobados y aplicados**
- **Código muerto eliminado en `core/manager.py`:** se retiran `product_locations`, `products_in_trial` e `install_entries` (instalador antiguo no-transaccional sustituido por `install_package_transaction`), además del `import threading` ya sin uso.
- **Retirada del menú CLI heredado:** se eliminan las 14 funciones exclusivas de consola (`main`, `action_base`, `action_detect`, `action_zip`, `action_list`, `action_uninstall_registered`, `action_quarantine`, `get_library`, `confirm`, `ask_name`, `pick`, `summarize`, `report_move`, `zip_files`), la constante `MENU`, el bloque `if __name__ == "__main__":` y el adaptador `daz_manager.py`. En total `core/manager.py` baja de 3.263 a 2.843 líneas (-420 líneas).
- **Pruebas duplicadas eliminadas:** se retira el bloque duplicado de 3 pruebas en `tests/test_install_transactions.py` (78 líneas), conservando la versión más reciente.
- **Referencias actualizadas:** se actualizan `tests/test_project_structure.py`, `.github/workflows/ci.yml`, `tools/dev/build_zip.py` y `README.md` para dejar `daz_manager_qt.py` como único punto de entrada.

**Siguiente paso:** pruebas del usuario en Windows con el nuevo ZIP limpio; si todo sigue funcionando correctamente, continuar con la creación del nuevo repositorio limpio sin historial previo con datos personales ni assets de terceros. No modificar `main`, no publicar Releases y no tocar ni incluir `daz_manager_datos/`.


### 16.40. Pulido de interfaz: botones, Configuración, Personalizar y refresco F5 — 15 de diciembre de 2026

**Ajustes pedidos por el usuario y aplicados**
- **Altura uniforme de botones:** todos los botones de texto (`InteractiveButton`) comparten `padding: 6px 12px; min-height: 20px`, lo que da una altura real de 34 px en la interfaz. El engranaje de Configuración conserva 42 × 40 px y su icono de 24 px; el botón de cierre «×» de Configuración pasa a 34 × 34 px. Se extrae `InteractiveButton` a `ui/widgets.py` para que Personalizar use el mismo widget y el mismo estilo `AccentButton` en lugar de un `QToolButton` con hoja de estilos propia (antes 33 px).
- **Ruta de biblioteca en Configuración:** se retiran `lib_label` y `change_library_button` de la barra superior (ahora solo muestra «Daz Manager» y el engranaje). `SettingsDialog` incorpora la página «Biblioteca» (primera categoría) con la ruta actual, el botón «Cambiar…» y una nota; el cambio se aplica en el momento conservando los datos por biblioteca. La página se actualiza tras el cambio y la barra lateral de categorías amplía a 195 px (mínimo 128 px en ventanas estrechas).
- **Texto de Configuración más grande:** el panel usa 10 pt para controles generales, 10,5 pt en la lista de categorías (filas de ~30 px de alto) y 12 pt en títulos; el botón de cierre usa 18 px. Se mantienen el ancho mínimo 420 × 320, el margen de 50 px y el desplazamiento para ventanas pequeñas.
- **Personalizar con carga automática:** al entrar en la pestaña se cargan los productos registrados si aún no se había hecho y se lanza el escaneo DSON sin pulsar ningún botón. El botón «Cargar productos» pasa a llamarse «Recargar» y ya no depende de haber pasado por Productos: si no hay productos muestra el aviso correspondiente y permanece habilitado. `set_products` detecta cambios reales en los productos (incluidos alta/baja/conservación) y recarga el árbol automáticamente; si los productos cambian durante un escaneo, lo repite con los datos nuevos. Tras conservar o mandar a cuarentena en Detección manual se refrescan Productos y Personalizar; el borrado definitivo y el vaciado de cuarentena refrescan la lista aunque no sea la pestaña visible.
- **Sección reservada en Personalizar:** se añade el grupo «Operaciones de personalización · próximamente» con los botones deshabilitados «Renombrar…», «Mover…», «Categorías…» y «Eliminar…» y una nota de que la vista sigue siendo de solo lectura. No hay lógica destructiva.
- **Refresco/F5 de todas las pestañas:** `_refresh_current` atiende ahora Instalar ZIP (recarga los ZIP), Detección manual (lanza la detección), Productos, Cuarentena, Texturas (nuevo escaneo si hay Pillow) y Personalizar (refresca Productos y fuerza un escaneo nuevo). `_on_tab` también encola el refresco de Productos si se cambia a Personalizar con una tarea en curso.

**Otros fallos similares detectados en esta revisión (pendientes, no corregidos en este cambio)**
- `daz_ok()` ejecuta `tasklist` de forma síncrona (timeout de 6 s) y puede congelar brevemente la interfaz.
- `core/dson.py` limita la entrada a 128 MiB, pero `zlib.decompress`/`gzip.decompress` no tienen límite de salida descomprimida.
- Personalizar corta el listado en 20.000 archivos y puede omitir productos posteriores (solo avisa en el estado).
- Existen 26 bloques `except ...: pass` entre `core/manager.py` y `ui/qt_main_window.py`, algunos ocultan errores reales.

**Pruebas**
- Actualizadas las pruebas de Personalizar sin productos (botón «Recargar» habilitado) y de botones (altura 34 px común).
- Nuevas pruebas: sección de operaciones futuras; carga automática y recarga tras cambios en Productos; ruta/botón de biblioteca en Configuración; cambio de biblioteca desde Configuración; tipografía y botones uniformes en Configuración; F5 en las seis pestañas.
- Ejecutadas localmente en Linux offscreen (61 pruebas Qt sin fallos; `test_saved_tab_order_keeps_each_page_attached_to_its_label` sigue en `known_hangs.txt` por el bloqueo conocido en Linux) y la suite no-Qt (60 pruebas) con `tools/dev/run_tests.py`.

**Estado:** cambios locales en `feat/asset-customization-explorer`; pendiente validación visual del usuario en Windows con el ZIP nuevo. No modificar `main`, no publicar Releases y no tocar ni incluir `daz_manager_datos/`.


### 16.41. Repositorio nuevo limpio «Yagih Daz Manager» — 15 de diciembre de 2026

**Decisiones del usuario**
- **Nombre del proyecto:** «Yagih Daz Manager». Se actualiza el nombre visible en la ventana principal, Configuración, título de aplicación, lanzador `.bat`, `README.md`, cabeceras de `docs/` y textos de licencia. Los identificadores internos (`daz_manager_datos/`, `daz_manager_qt.py`, `generated_by: Daz-Manager`) se conservan para no romper datos existentes ni pruebas.
- **Licencia:** MIT, con `LICENSE` en la raíz (titular: YagiSenpai, año 2026).
- **Archivo de emergencia:** se incluye `archive/original-tkinter/` (código fuente Tkinter del commit histórico `67eae2b`), sin `stable-baseline` ni datos personales. Se añade `archive/README.md` y se reescribe el README interno para dejar claro que **solo se usa en emergencias** (si la versión PySide6 no arranca o algo se rompe), con copia de seguridad previa, sin mantenimiento y sin uso diario. `tools/dev/build_zip.py` verifica que el archivo va incluido y que `LICENSE` existe.
- **Historial:** commit inicial único en una rama `main` nueva y limpia (rama huérfana), sin arrastrar el historial antiguo. La rama `feat/asset-customization-explorer` local y el repositorio anterior `YagiSenpai/Daz-Manager` conservan su estado; el usuario archivará el repositorio antiguo en GitHub cuando el nuevo esté validado.
- **Contenido incluido:** código (`core/`, `ui/`, `daz_manager_qt.py`), pruebas, documentación (`docs/`, `CHANGELOG.md`, `README.md`), herramientas de desarrollo (`tools/dev/`), CI (`.github/workflows/ci.yml`), lanzador, requisitos, `LICENSE` y `archive/original-tkinter/`. Quedan fuera `daz_manager_datos/`, `.git`, cachés, `artifacts/` y archivos del espacio de trabajo (`AGENTS.md`).
- **Publicación:** el usuario crea el repositorio vacío en GitHub (`YagiSenpai/Yagih-Daz-Manager`), sube el contenido del ZIP descomprimido (incluida la carpeta oculta `.github`) y comprueba que la CI de Windows/Python 3.12 queda en verde. Sin credenciales en este entorno no se puede hacer push desde aquí; no se pega ningún token en el chat.

**Estado:** árbol limpio preparado y verificado en commit inicial local; pendiente de que el usuario cree el repositorio en GitHub, suba el ZIP y confirme la CI.


### 16.42. Diagnóstico y corrección del bloqueo en CI de Windows — 15 de diciembre de 2026

**Verificación del repositorio nuevo (`YagiSenpai/Yagih-Daz-Manager`)**
- La rama `main` contiene los 15 elementos de nivel superior y 37 archivos esperados, sin `daz_manager_datos/`, `AGENTS.md`, `artifacts/` ni `archive/stable-baseline/`.
- Los archivos fueron subidos a GitHub en tres commits (`ca05ead`, `bd9b7a8` y `83ca94b`, este último añade `.github/workflows/ci.yml`).
- La ejecución de GitHub Actions **Run 1 (`49614929472`, commit `83ca94b`)** quedó bloqueada durante más de 25 minutos en el paso `Run unit tests` (`windows-latest`, Python 3.12, `QT_QPA_PLATFORM=offscreen`).

**Causa raíz identificada**
- En `tests/test_qt_main_window.py`, `test_saved_tab_order_keeps_each_page_attached_to_its_label` cambia a `window.products_tab` al final de la prueba, lo que dispara `_on_tab` → `refresh_products()` en segundo plano (`window.busy = True`).
- Inmediatamente después, el bloque `finally` llamaba a `window.close()` sin esperar con `self._wait_for_idle(window)`. Al estar `self.busy` activo, `DazManagerWindow.closeEvent` abría un diálogo modal `QMessageBox.warning("Tarea en curso", ...)` que en modo `offscreen` no puede cerrarse y dejaba la suite bloqueada indefinidamente (el mismo motivo por el que esa prueba figuraba en `tools/dev/known_hangs.txt`).
- Además, `test_settings_change_library_updates_dialog_and_window` ejecutaba `on_change_lib()` (`persist=True`) sin aislar `dm.DATA_DIR`/`dm.CONFIG`, por lo que al correr las pruebas localmente podía escribir en `daz_manager_datos/`.

**Correcciones aplicadas**
- `tests/test_qt_main_window.py`: se añade `self._wait_for_idle(window)` antes de `window.close()` en `test_saved_tab_order_keeps_each_page_attached_to_its_label` y se aíslan las rutas de `dm` a un directorio temporal en `test_settings_change_library_updates_dialog_and_window`.
- `.github/workflows/ci.yml`: se añade `timeout-minutes: 10` al job `tests` para que cualquier bloqueo futuro falle rápido en lugar de consumir horas de CI.

**Pendiente**
- Subir esta corrección al repositorio y confirmar en GitHub Actions que la CI de Windows/Python 3.12 termina en verde.
- Confirmar con el usuario que `YagiSenpai/Daz-Manager` quedó archivado, que su `daz_manager_datos/` local sigue intacto tras probar en Windows y qué bloque de 16.38 priorizar a continuación (pulir Personalizar, dividir módulos o endurecer DSON).


### 16.43. Refinamiento de Personalizar y resolvedor de dependencias DSON — 15 de diciembre de 2026

**Decisiones del usuario**
- El endurecimiento de límites de descompresión en `core/dson.py` queda aplazado por el momento.
- Se prioriza **Personalizar**: primero refinar la vista actual junto con la resolución real de dependencias DSON, y a continuación implementar **Eliminar… (a cuarentena)** como primera operación real.

**Cambios implementados**
- **`core/dson.py`:**
  - `is_protected_daz_path()`: clasifica las rutas bajo `data/` y `Runtime/` (sin distinguir mayúsculas/minúsculas) como raíces fijas protegidas.
  - `normalize_dson_reference()`: decodifica rutas DSON con `%20` y separadores Windows, descarta fragmentos internos (`#nodo`), esquemas externos y rutas inseguras (`..`, letras de unidad).
  - `resolve_dson_references()`: resuelve referencias a rutas relativas físicas dentro de la biblioteca y las clasifica en `exists`, `missing` o `external`, indicando si pertenecen a una zona protegida.
  - `build_product_dependency_graph()`: construye el grafo de dependencias salientes (`outgoing`) y entrantes (`incoming`) entre los `.duf`/`.dsf` registrados de un producto, base directa para validar **Eliminar… (a cuarentena)** en la siguiente fase.
- **`ui/asset_customization.py`:**
  - Banner visible (`limit_warning`) cuando se alcanza el límite de 20.000 archivos, indicando cuántos archivos y productos quedaron sin mostrar.
  - Ficha de detalles ampliada: muestra la **Zona DAZ** (ruta protegida `data/` o `Runtime/` frente a contenido modificable) tanto en carpetas como en archivos, conteo de dependencias resueltas (en biblioteca, protegidas, ausentes y externas) y etiquetas `[OK]`, `[OK · protegida]`, `[AUSENTE]` o `[EXTERNA]` por referencia.
- **Pruebas:**
  - `tests/test_dson.py`: 4 pruebas nuevas de rutas protegidas, normalización segura de URLs DSON, resolución física y grafo saliente/entrante.
  - `tests/test_qt_main_window.py`: 2 pruebas nuevas para el banner de límite de archivos, miniaturas `.duf.png`, zona DAZ, dependencias resueltas y limpieza al cambiar de biblioteca.

**Siguiente paso acordado**
- Confirmar en GitHub Actions (Windows/Python 3.12) que las correcciones de 16.42 y 16.43 pasan en verde.
- Implementar la operación **Eliminar… (a cuarentena reversible)** en Personalizar, bloqueando rutas protegidas (`data/` y `Runtime/`), archivos con dependencias entrantes (`incoming`) o compartidos por otros productos, y sincronizando `AssetDatabase` y `BASE`.


### 16.44. Personalizar: operación «Eliminar… (a cuarentena reversible)» con cruce entre productos — 15 de diciembre de 2026

**Validaciones previas confirmadas**
- GitHub Actions (Windows/Python 3.12, Run 5, commit `27bb9ad`) aprobó en verde todas las pruebas Qt y no-Qt.
- El usuario validó manualmente en Windows (ventana ~960 px) la pestaña Personalizar refinada y confirmó que `daz_manager_datos/` permanece intacto.
- El usuario decidió registrar también *Genesis 8 Starter Essentials* dentro de Yagih Daz Manager para poder personalizarlo, y acordó el diseño de **Eliminar…**: selección múltiple (archivos `.duf` o carpetas modificables), cruce de dependencias `.duf`/`.dsf` entre **todos los productos registrados**, inclusión automática de miniaturas laterales y casilla opcional para recursos exclusivos huérfanos en `data/` y `Runtime/`.

**Cambios implementados**
- **`core/dson.py`:**
  - `sidecar_thumbnail_paths()`: localiza todas las miniaturas laterales existentes asociadas a un `.duf`/`.dsf` (`.duf.png`, `.png`, `.duf.tip.png`, `.tip.png`).
  - `plan_product_quarantine()`: analiza el grafo de referencias DSON cruzando **todos los productos registrados**:
    - Bloquea la eliminación directa de rutas protegidas (`data/` y `Runtime/`), archivos compartidos con otros productos registrados y archivos referenciados por cualquier `.duf`/`.dsf` restante de este u otro producto (con iteración a punto fijo).
    - Incluye automáticamente las miniaturas laterales exclusivas del producto.
    - Detecta en cadena (`DUF → data/*.dsf → Runtime/Textures/*`) los recursos exclusivos del producto que quedarían huérfanos y los ofrece como opción reversible.
- **`core/manager.py`:**
  - `quarantine_product_files()`: mueve los archivos seleccionados a una carpeta nueva de `cuarentena/` con metadatos internos (`.daz_manager_meta.json`), poda directorios vacíos y mantiene sincronizados atómicamente `AssetDatabase` (marca `status: "quarantined"` con `previous_status` y reescribe `Manifest.dsx`), `PRODUCTS` y `BASE`.
  - `restore_quarantine()` y `dir_stats()`: omiten `.daz_manager_meta.json` al contar/restaurar archivos de la librería y, al restaurar una carpeta creada desde Personalizar, re-vinculan automáticamente los archivos a `PRODUCTS`, `AssetDatabase` (restaurando su estado previo) y `BASE`.
- **`ui/asset_customization.py` y `ui/qt_main_window.py`:**
  - Árbol de Personalizar con selección múltiple (`ExtendedSelection`) y resumen de selección múltiple en el panel de detalles.
  - Botón **`Eliminar…`** activado (deshabilitado cuando no hay elementos modificables o si la selección mezcla varios productos). Los botones *Renombrar…*, *Mover…* y *Categorías…* continúan reservados para fases posteriores.
  - Análisis en segundo plano (`_PlanTask`) y diálogo de confirmación `_QuarantinePlanDialog` con los tres bloques: archivos y miniaturas que se moverán, casilla opcional (desmarcada por defecto) para recursos exclusivos huérfanos en `data/` o `Runtime/`, y lista de archivos protegidos con el motivo exacto.
  - Restaurar una cuarentena procedente de Personalizar desde la pestaña **Cuarentena** actualiza automáticamente **Productos** y **Personalizar**.
- **Pruebas:**
  - `tests/test_dson.py`: pruebas de `sidecar_thumbnail_paths` y `plan_product_quarantine` (referencias entre productos, bloqueo de `data/`, miniaturas y cadena de huérfanos `DUF → DSF → Texture`).
  - `tests/test_install_transactions.py`: ciclo completo de `quarantine_product_files` y `restore_quarantine` verificando sincronización de `AssetDatabase`, `Manifest.dsx`, `PRODUCTS` y `BASE`.
  - `tests/test_qt_main_window.py`: actualización de la sección de operaciones y prueba de selección protegida/modificable + diálogo `_QuarantinePlanDialog` con huérfanos.

**Siguiente paso acordado**
- Probar **Personalizar → Eliminar…** y **Cuarentena → Restaurar** en Windows con productos reales (incluyendo Genesis 8 Starter Essentials) y confirmar CI en verde en GitHub Actions.
- Decidir a continuación la siguiente operación de Personalizar (*Renombrar…*, *Mover…* o *Categorías…*) o el bloque de refactorización modular.


### 16.45. Corrección en Personalizar, eliminación segura de morphs `.dsf`, restauración directa y refresco selectivo en DAZ Studio — 15 de diciembre de 2026

**Feedback de prueba real en Windows**
1. Al completar **Personalizar → Eliminar…**, apareció `AttributeError: 'DazManagerWindow' object has no attribute '_report_quarantine_result'` (la cuarentena y la restauración funcionaron, pero fallaba el diálogo de resumen).
2. Los **morphs `.dsf`** bajo `data/.../Morphs/` estaban bloqueados por estar dentro de `data/` y el usuario pidió investigar la documentación oficial de DAZ 3D para poder eliminarlos con seguridad.
3. Restaurar obligaba a cambiar de pestaña a **Cuarentena**, refrescar y volver a **Personalizar**.
4. El refresco en DAZ Studio debía actualizar solo la carpeta afectada del asset en lugar de toda la librería.

**Investigación de documentación oficial de DAZ 3D (`docs.daz3d.com`)**
- Especificación DSON (`object_definitions/modifier/start`, `morph/start`, `formula/start`): los morphs son archivos `.dsf` bajo `data/.../Morphs/...` que definen objetos `modifier` en `modifier_library` y relaciones ERC/JCM/MCM mediante `formulas` (`output` y `operations[*].url`), frecuentemente con prefijo de nodo (`Genesis8Female:/data/.../Morph.dsf#Morph?value`).
- API DAZ Script (`DzContentMgr`, `DzAssetMgr` y `DzContentLibraryPane.updateContainer(aIdPath)`): permite refrescar únicamente los contenedores afectados de Content Library sin recargar toda la biblioteca ni cambiar la navegación activa.

**Cambios implementados**
- **`ui/qt_main_window.py`:**
  - Corregido el `AttributeError` usando `self._report_move(moved, errors, notes=...)` en `_quarantine_customization_files`.
  - Añadido `_extract_daz_content_folders()` y ampliado `_build_daz_content_library_refresh_script()` / `_refresh_daz_content_library()` para enviar `oPane.updateContainer(aIdPath)` **únicamente sobre las carpetas afectadas** (subiendo al ancestro existente si una carpeta quedó vacía y fue podada, y omitiendo `data/` con aviso claro para recargar la figura si solo se tocaron morphs).
  - Conectado el botón **`Restaurar…`** directamente desde **Personalizar** (`_open_personalizar_restore`), manteniendo actualizado el contador de cuarentenas de Personalizar y refrescando DAZ Studio también al restaurar.
- **`core/dson.py`:**
  - `is_daz_morph_path()` e `is_quarantinable_daz_path()`: habilitan la selección y cuarentena segura de morphs `.dsf` y carpetas `Morphs/` bajo `data/`, manteniendo protegidas las geometrías base, `UV Sets` y `Runtime/`.
  - `dson_summary()` y `normalize_dson_reference()`: incorporan `output` y `parent` y admiten prefijos de nodo DSON (`Genesis8Female:/data/...`) para cruzar también **dependencias por fórmulas ERC** entre morphs y personajes de todos los productos registrados.
- **`core/manager.py`:**
  - `list_personalizar_quarantines()`: lista las carpetas en cuarentena creadas desde Personalizar (más recientes primero) para restaurarlas desde el diálogo integrado.
- **`ui/asset_customization.py`:**
  - Nuevo botón **`Restaurar…`** (con contador) y diálogo `PersonalizarRestoreDialog` para restaurar en un clic sin salir de Personalizar.
  - Etiquetado claro de zona DAZ para morphs en `data/…/Morphs/` y habilitación de `Eliminar…` sobre morphs y carpetas `Morphs/`.
- **Pruebas:**
  - Ampliadas en `tests/test_dson.py` (morphs + fórmulas ERC con prefijo de nodo), `tests/test_install_transactions.py` (`list_personalizar_quarantines`) y `tests/test_qt_main_window.py` (`restore_button` y refresco selectivo por carpeta).


### 16.46. Personalizar: Property Cards, prueba en vivo en DAZ, Shaping en vivo, restauración selectiva con miniaturas y árbol persistente — 15 de diciembre de 2026

**Feedback y acuerdos del usuario**
- Confirmado en Windows que la eliminación y restauración (incluidos morphs) funcionan correctamente.
- **Plan futuro registrado:** simplificar y despejar la interfaz general para hacerla más intuitiva y menos sobrecargada de texto informativo.
- Mejoras solicitadas e implementadas en esta fase:
  1. Conservar el árbol de Personalizar expandido (ramas abiertas, selección y scroll) tras eliminar o restaurar.
  2. Restauración **selectiva** archivo por archivo con **vista previa de miniaturas** en el diálogo `Restaurar…`.
  3. **Property Cards** (`presentation.icon_large` / `icon_small` y color de deslizador `presentation.colors`, según `docs.daz3d.com/public/dson_spec/object_definitions/presentation/start`) como miniatura de morphs `.dsf`.
  4. Botón **«Probar en DAZ»** para alternar un morph (`0 % ↔ 100 %`) o aplicar una pose `.duf` sobre la figura seleccionada en DAZ Studio, y retirada en vivo de morphs eliminados en **Shaping** mediante `DzObject.removeModifier(oMod)` (`docs.daz3d.com/.../object_dz`).

**Cambios implementados**
- **`core/dson.py`:**
  - `dson_presentation()` y `find_dson_preview_image()`: extraen `modifier_names`, `label`, `icon_large`, `icon_small` y `colors` de `modifier_library`, y localizan la miniatura lateral o el Property Card real del morph.
  - `dson_summary()` añade `icon_large` e `icon_small` a las referencias rastreadas.
- **`core/manager.py`:**
  - `restore_quarantine(lib, folder, only_rels=None)` admite restauración parcial: devuelve solo los archivos marcados, actualiza `.daz_manager_meta.json`, poda directorios vacíos dentro de la cuarentena y elimina la carpeta únicamente cuando ya no quedan archivos.
- **`ui/asset_customization.py`:**
  - `_capture_tree_state()` y `_restore_tree_state()` conservan carpetas expandidas, selección (o ancestro cercano si el archivo se eliminó) y posición de scroll al recargar.
  - `PersonalizarRestoreDialog` muestra lista de archivos con casillas (*Marcar todo* / *Desmarcar todo*) y panel lateral de miniatura (imágenes, `.duf.png` y Property Cards de morphs `.dsf`).
  - Nuevo botón **`Probar en DAZ`** y soporte de Property Cards + degradado de color de deslizador en la vista previa.
- **`ui/qt_main_window.py`:**
  - `_build_daz_preview_script()` y `_preview_customization_in_daz()`: aplican poses `.duf` (`openFile`) o alternan morphs `.dsf` (`0 % ↔ 100 %`) en la figura seleccionada.
  - `_build_daz_remove_morphs_script()`: retira en vivo de las figuras abiertas los morphs eliminados (`removeModifier`) para actualizar Shaping al instante.
  - `_open_personalizar_restore()` pasa `only_rels=dialog.selected_relatives` a `dm.restore_quarantine()`.
- **Pruebas:** ampliadas en `tests/test_dson.py` (Property Cards y colores), `tests/test_install_transactions.py` (restauración selectiva parcial y completa) y `tests/test_qt_main_window.py` (scripts de prueba en DAZ y `removeModifier`).


### 16.47. Personalizar: recarga en vivo de morphs restaurados, autoselección de figura, estado verde/rojo, tarjeta negra y Restaurar agrupado — 15 de diciembre de 2026

**Feedback del usuario tras probar 16.46 en Windows**
- La eliminación de morphs actualiza **Shaping** en vivo, pero restaurarlos no lo hacía.
- Los morphs `.dsf` sin Property Card propio deben mostrarse con la **tarjeta negra** por defecto en la miniatura (igual que en DAZ Studio Shaping) en vez de «Sin miniatura».
- **«Probar en DAZ»** debería seleccionar automáticamente la figura compatible (ej. *Genesis 8 Female*) sin obligar a seleccionarla manualmente, y mostrar un **estado visual** claro (**verde = Aplicado**, **rojo = Quitado**).
- En **Restaurar…**, múltiples eliminaciones del mismo producto deben **agruparse en una sola fila de producto**, y las miniaturas `.png` ligadas a cada pose no deben aparecer como filas separadas sino emparejadas y restaurarse automáticamente junto con su pose.

**Cambios implementados**
- **`core/dson.py`:** `dson_presentation()` extrae también `channel.presentation` y `channel.label` cuando un morph `.dsf` define ahí su Property Card o etiqueta.
- **`ui/asset_customization.py`:**
  - `_apply_preview_visual(..., is_morph=True)` muestra tarjeta negra (`#000000`) para morphs sin Property Card ni colores propios.
  - `_group_restore_entries()` y `PersonalizarRestoreDialog`: agrupan todas las cuarentenas del mismo producto en una única fila, organizan los elementos por carpeta relativa y emparejan cada `.duf`/`.dsf` con sus miniaturas `.png` ligadas (`selected_batches` permite restaurar de una vez archivos procedentes de varias carpetas de cuarentena del mismo producto).
  - `preview_daz_button` refleja estado visual por archivo: **verde** (`Probar en DAZ: Aplicado`) cuando está aplicado y **rojo** (`Probar en DAZ: Quitado`) cuando está quitado o sin aplicar, enviando `desired_value` explícito (`1.0` / `0.0`).
- **`ui/qt_main_window.py`:**
  - `_infer_daz_figure_hints()` y helper JS `selectBestFigure()` en `_build_daz_preview_script()`: detectan la generación de figura desde la ruta (`Genesis 8 Female`, `Genesis 8 Male`, `Genesis 9`, etc.), prefieren figuras raíz (`DzFigure` sin padre `DzFigure`, evitando pestañas/accesorios) y la seleccionan automáticamente en DAZ Studio antes de aplicar morphs o poses `.duf`.
  - `_build_daz_restore_morphs_script()`: al restaurar morphs `.dsf` (desde **Personalizar** o **Cuarentena**), selecciona la figura compatible y carga el `.dsf` con `openNativeFile(path, true)` / `openFile(path, true)` para actualizar **Shaping** en vivo, restaurando después la selección previa.
  - `_open_personalizar_restore()` restaura todos los lotes (`dialog.selected_batches`) en una sola operación.
- **Pruebas:** ampliadas en `tests/test_dson.py` (`channel.presentation`) y `tests/test_qt_main_window.py` (`selectBestFigure`, `_infer_daz_figure_hints` y `_build_daz_restore_morphs_script`).


### 16.48. Personalizar: reconstrucción limpia de Shaping/Parameters sin filas fantasma y textos pulidos del botón DAZ — 15 de diciembre de 2026

**Diagnóstico**
- Al eliminar un morph con `oObj.removeModifier(oMod)`, `DzShapingPane` mantenía en caché la fila visual y dejaba un hueco gris vacío hasta cambiar la selección de la escena.
- Las etiquetas `Probar en DAZ: Aplicado` / `Quitado` resultaban demasiado largas y poco naturales.

**Cambios implementados**
- **`ui/qt_main_window.py`:**
  - Nuevo helper JS `_DAZ_REFRESH_SHAPING_JS` (`refreshShapingAndParameters`): ejecuta `oObj.update()` / `oNode.update()`, fuerza el ciclo `Scene.selectAllNodes(false)` + `processEvents()` + reselección + `processEvents()` y refresca `DzShapingPane` y `DzParametersPane` si están abiertos.
  - Integrado tanto en `_build_daz_remove_morphs_script()` (elimina las filas fantasma) como en `_build_daz_restore_morphs_script()` (con respaldo `App.getAssetIOMgr().doLoad(path)` si `openNativeFile` no añadió el modificador).
- **`ui/asset_customization.py`:**
  - Etiquetas concisas y profesionales con guía de color: **`DAZ · Inactivo`** (rojo) / **`DAZ · Activo`** (verde) para morphs `.dsf`, **`DAZ · Sin aplicar`** (rojo) / **`DAZ · Aplicado`** (verde) para poses/presets `.duf`, y **`Probar en DAZ`** cuando está deshabilitado.
- **Pruebas:** actualizadas en `tests/test_qt_main_window.py` verificando `refreshShapingAndParameters` y `DzShapingPane` en ambos scripts.


### 16.49. Personalizar: destrucción completa de morphs (`deleteLater` + ocultar canal) e inyección en vivo con `DzMorph`/`DzMorphDeltas` — 15 de diciembre de 2026

**Diagnóstico tras pruebas en Windows**
- Confirmados funcionando en Windows: tarjeta negra en morphs sin Property Card, autoselección de *Genesis 8 Female* + botón verde/rojo (`DAZ · Activo` / `DAZ · Inactivo`), diálogo **Restaurar…** agrupado sin `.png` duplicados y árbol persistente.
- Pendientes diagnosticados:
  1. `DzObject.removeModifier(oMod)` desvincula el modificador sin destruir el `QObject` ni ocultar su `DzProperty`, por lo que `DzShapingPane` mantenía una fila fantasma.
  2. `openNativeFile()` / `doLoad()` no cargan archivos `.dsf` sueltos de `data/.../Morphs/` sobre una figura ya abierta.

**Cambios implementados**
- **`core/dson.py`:** nuevo `dson_morph_payload()` que extrae nombre, etiqueta, grupo de Shaping (`/Actor/...`), rango (`min`/`max`/`clamped`) y `deltas` (`[vert, dx, dy, dz]`) de morphs `.dsf`.
- **`ui/qt_main_window.py`:**
  - `_build_daz_remove_morphs_script()`: pone a `0.0` y oculta el canal (`setHidden(true)` / `setVisible(false)`), lo retira de su `DzPropertyGroup`, limpia propiedades/alias coincidentes en el nodo, llama a `oObj.removeModifier(oMod)` + `oMod.deleteLater()` y fuerza `processEvents()` + `refreshShapingAndParameters()`.
  - `_build_daz_restore_morphs_script()`: escribe el payload de los morphs restaurados en un JSON temporal leído por `DzFile` + `JSON.parse()`, crea `new DzMorphDeltas()` + `new DzMorph(oDeltas)` en su grupo exacto (`oChan.setPath(...)`) y lo añade en vivo con `oObj.addModifier(oMorph)` seguido de `refreshShapingAndParameters()`, borrando el JSON temporal al terminar.
- **Pruebas:** ampliadas en `tests/test_dson.py` (`test_dson_morph_payload_extracts_group_and_deltas`) y `tests/test_qt_main_window.py` (`deleteLater`, `setHidden`, `DzMorphDeltas` y `addModifier`).


### 16.50. Personalizar: solución segura para DAZ Studio 6 — retirar scripts en caliente y añadir «Recargar en DAZ» — 15 de diciembre de 2026

**Diagnóstico definitivo en DAZ Studio 6**
- El crash de `DAZStudio.exe` (`ACCESS_VIOLATION` en `dzcore.dll` / `~DzStyledTimeAsFramesPropertyWgt`) confirmó que destruir o retirar morphs en caliente (`removeModifier` / `deleteLater`) desde un script no es seguro en **DAZ Studio 6** (sin `deleteLater` deja filas fantasma en `Shaping`, y con `deleteLater` provoca cierre fatal).
- Además, DAZ Studio 6 solo carga los morphs `.dsf` completos (con fórmulas ERC, Property Cards y presentación `Modifier/Shape` oficial) al recargar la figura/escena desde disco.

**Cambios implementados**
- **`ui/qt_main_window.py`:**
  - Retirados por completo `_build_daz_remove_morphs_script()`, `_build_daz_restore_morphs_script()` y `_DAZ_REFRESH_SHAPING_JS` (cero manipulación destructiva en caliente de `DzModifier` en DAZ Studio 6).
  - Nuevo `_build_daz_reload_scene_script()` y `_reload_daz_scene()`: obtiene el filtro con `oAssetIOMgr.getFilter(oAssetIOMgr.findFilter("DzSceneAssetFilter"))`, guarda la escena actual en `%TEMP%/DazManager_ReloadScene.duf` en modo silencioso (`RunSilent: true`, con respaldos `oFilter.saveFile` y `Scene.saveScene`) y la reabre con `oContentMgr.openFile(sTempPath, false)` para refrescar **Shaping** de forma 100 % nativa conservando pose, ropa, luces y materiales.
- **`ui/asset_customization.py`:**
  - Nuevo botón **`Recargar en DAZ`** junto a los controles de DAZ en **Personalizar**, conectado mediante `set_daz_reload_callback()`.
- **Pruebas:** actualizadas en `tests/test_qt_main_window.py` cubriendo `_build_daz_reload_scene_script()`.


### 16.51. Personalizar: vuelta al método seguro de 16.46 para eliminar y restaurar morphs en vivo (sin `deleteLater` ni recarga de escena) — 15 de diciembre de 2026

**Decisión del usuario**
- Recargar la escena completa con un `.duf` temporal no convenció porque DAZ Studio marca los morphs recién eliminados como *Missing Files* al reabrir la escena.
- El usuario prefirió retomar el método ligero y directo de **16.46** (sin `deleteLater()`, que fue la causa exacta del crash en `dzcore.dll`) y aplicarlo tanto al **eliminar** como al **restaurar** morphs `.dsf`.

**Cambios implementados**
- **`ui/asset_customization.py`:** retirado el botón `Recargar en DAZ`.
- **`ui/qt_main_window.py`:**
  - `_build_daz_remove_morphs_script()`: vuelve al método seguro de 16.46 (`oChan.setValue(0.0)` + `oObj.removeModifier(oMod)` sin `deleteLater()` ni `removeProperty()`, evitando el `ACCESS_VIOLATION` en `dzcore.dll`).
  - `_build_daz_restore_morphs_script()`: se ejecuta al restaurar morphs desde **Personalizar** o **Cuarentena**; añade el `DzMorph` con `DzMorphDeltas` (con respaldo `new DzMorph()` + `setDeltas()`), asigna `DzPresentation` con `type = "Modifier/Shape"` para que aparezca en **Shaping**, llama a `oObj.addModifier(oMorph)` y registra cualquier error con `print(...)` en el `log.txt` de DAZ Studio.
- **Pruebas:** actualizadas en `tests/test_qt_main_window.py` asegurando la presencia de `oObj.removeModifier(oMod)`, la ausencia de `deleteLater` y la presencia de `Modifier/Shape` + `oObj.addModifier(oMorph)`.


### 16.52. Personalizar: Opción A (limpieza total de scripts de Shaping) y matriz de refresco de DAZ Studio 6 — 16 de diciembre de 2026

**Decisión definitiva (Opción A)**
- La investigación del usuario en **DAZ Studio 6** confirmó que no es posible recargar de forma fiable la ventana **Shaping** en caliente; la única actualización íntegra de `Shaping` ocurre al recargar el personaje o la escena.
- Se elimina por completo todo script/código orientado a modificar o refrescar **Shaping** en caliente (`_build_daz_remove_morphs_script`, `_build_daz_restore_morphs_script`, `dson_morph_payload`), manteniendo únicamente:
  1. El refresco selectivo instantáneo en **Content Library** (`oPane.updateContainer(aIdPath)`) para contenido visible `.duf` y carpetas.
  2. La prueba en vivo **`DAZ · Inactivo / Activo`** y **`DAZ · Sin aplicar / Aplicado`** con autoselección de figura (*Genesis 8*, etc.).
  3. Un aviso claro (`data_only`) cuando los cambios afectan a archivos bajo `data/`, indicando recargar la figura o escena en DAZ Studio.

**Matriz de refresco acordada en DAZ Studio 6 (referencia para `Renombrar…`, `Mover…`, etc.)**
- **Actualización instantánea con Refresh en Content Library:**
  - Personajes, ropa, cabello, escenarios y props (`.duf`).
  - Poses, expresiones y presets de materiales (`.duf`).
  - Carpetas y subcarpetas visibles en la librería.
- **NO se actualizan con Refresh (requieren recargar el personaje/escena):**
  - Morphs de forma y expresión (`.dsf` en `/data/`).
  - Geometría base y mapas UV (`.dsf` en `/data/`).
  - Injertos anatómicos y de geometría (*Geo-Grafts*).
  - Esqueleto (*Rigging*) y mapas de peso (*Weight Maps*).
  - Morphs correctivos de articulaciones (*JCMs*).
- **Requieren comandos especiales o reiniciar DAZ Studio:**
  - Texturas editadas en tiempo real mientras están aplicadas (`Ctrl + I` / *Refresh Images*).
  - Shaders base del motor de render (*Iray / MDL*).
  - Plugins y extensiones del programa (`.dll` / `.dylib`).
- **Ignorables en este flujo:**
  - Metadatos `.dsx` en `Runtime/Support/` (solo los usa Smart Content).


### 17.01. Auditoría y correcciones de cierre en Personalizar y Cuarentena — 16 de diciembre de 2026

**Correcciones tras auditoría integral de la serie 16.44–16.52**
- **Contador `Restaurar… (N)` coherente y sincronizado (`ui/qt_main_window.py`):**
  - `_personalizar_restore_count()` cuenta productos agrupados (`_group_restore_entries`) en lugar de carpetas sueltas de cuarentena, coincidiendo con la lista izquierda de `PersonalizarRestoreDialog`.
  - Al eliminar una cuarentena desde la pestaña **Cuarentena** (`on_q_delete`), ahora se actualiza también `customization_tab.set_restore_count(...)`.
- **Estado visual del botón `DAZ · Activo / Aplicado` (`ui/asset_customization.py`):**
  - `self._daz_applied_states` se limpia al cambiar de biblioteca (`set_library()`) y para los archivos enviados a cuarentena (`clear_daz_applied_states()`), evitando falsos positivos en verde al restaurarlos.
- **Limpieza automática de `.dsa` temporales (`ui/qt_main_window.py`):**
  - `_cleanup_old_daz_temp_scripts()` retira en `%TEMP%` los scripts `DazManager_*.dsa` con más de 10 minutos antes de generar uno nuevo.
- **Aviso `data_only` solo con DAZ abierto (`ui/qt_main_window.py`):**
  - `_refresh_daz_content_library()` comprueba primero si DAZ Studio está ejecutándose; si está cerrado, devuelve `("closed", "")` en lugar de pedir recargar una figura en una sesión cerrada.
- **Desambiguación de duplicados en `PersonalizarRestoreDialog` (`ui/asset_customization.py`):**
  - Si un mismo archivo aparece en dos tandas distintas de cuarentena del mismo producto, se añade la fecha/tanda `[YYYY-MM-DD HH:MM]` junto al nombre.
- **Limpieza de código obsoleto:**
  - Retirados `import sys` sin usar (`core/manager.py`), `QPlainTextEdit` sin usar (`ui/qt_main_window.py`) y `self._filter_active` sin usar (`ui/asset_customization.py`).












