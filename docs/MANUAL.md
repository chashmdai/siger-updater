# Manual de operación

## Preparar el equipo

1. TI verifica las huellas del ZIP portable y de distribucion.json contra la evidencia de entrega. Extrae en D: y ejecuta Guias\Aprovisionar-Portable.ps1 con PowerShell 7, la carpeta extraída y la huella recibida. El modificador SoloVerificar valida la distribución sin aprovisionarla.
2. La aplicación 1.0.6 se inicia desde D:\Operaciones-SIGER\Updater-1.0.6\SIGER Updater.exe. El aprovisionamiento reutiliza la custodia protegida D:\SIGER-Updater-Datos cuando existe. Cada versión dispone de su carpeta para preservar el ejecutable anterior.
3. El mismo ejecutable opera en DDN-TEST-SIGER (validación) y en DDN-SIGER (producción). Reconoce el equipo, la cuenta propietaria, la raíz y la dirección de cada perfil, y nunca opera una instancia ajena. La autorización de ventana se registra en la interfaz al confirmar la parada. Usa la referencia acordada y verifica la fecha y hora de término. Registra la persona autorizada en la bitácora institucional.
4. En producción no se aceptan observaciones de ACL: toda concesión amplia detiene la inspección. Antes de la primera ejecución, TI retira a Usuarios la creación de archivos y carpetas en D:\Herramientas\mysql-8.4, conservando lectura y ejecución, como indica la evidencia de entrega 1.0.5.

## Registrar una entrega oficial

A07 viene incorporada. Una entrega nueva se registra una sola vez por equipo en el catálogo protegido D:\Operaciones-SIGER\Catalogo\entregas.json, que sólo pueden escribir Administradores y SYSTEM.

1. Copia el ZIP oficial a una unidad local, selecciónalo en la interfaz y elige **Registrar entrega…**.
2. Windows solicita la autorización de un administrador. El proceso elevado verifica la distribución protegida, la estructura de la entrega y cada huella interna.
3. El administrador copia en **Huella oficial** el SHA-256 del registro oficial de entrega, indica su referencia (por ejemplo, A08) y confirma el cotejo. Si la huella no coincide con el ZIP, no se registra nada.
4. Selecciona de nuevo el ZIP. La interfaz muestra la versión y el esquema de la candidata.

El catálogo sólo agrega entradas. La entrega debe ser posterior a la versión instalada, cuyo JAR tiene que corresponder a A07, a la línea base 0.8.1 o a otra entrega registrada. Cada ejecución guarda la entrega y la huella del catálogo en el diario y vuelve a cotejarlas en todas las etapas. Una entrega que cambie los scripts oficiales respecto de los instalados, o que requiera pasos adicionales, necesita una versión nueva del actualizador.

## Ejecutar la actualización

1. En la ventana compacta de identificación, elige **Abrir como cuenta propietaria** y completa la autenticación en la consola de Windows. La ventana de identificación se cerrará cuando la aplicación principal se abra con DDN-TEST-SIGER\svc-siger-validacion. Comprueba el resultado automático **DPAPI acreditada**. Si Windows cancela el acceso, el botón se habilita de nuevo.
2. Arrastra SIGER-20261201-091441.zip o usa **Seleccionar ZIP**. Comprueba que la interfaz muestre **Huella A07 conforme**.
3. Elige **Inspeccionar paquete e instancia**. Revisa las ACL por identidad, SID, máscara, alcance y herencia. Si las aceptas en el equipo temporal de validación, confirma **Aceptar observaciones**. Esto registra los permisos observados y permite comprobar las precondiciones de consulta.
4. Elige **Verificar precondiciones**. Comprueba 0.8.1 / 24, motor propio, modalidad de operación, DPAPI y espacio libre. Para una prueba visual, abre **Autorizar parada** y elige **Volver**. Para la operación real, confirma con la ventana vigente y sin usuarios. Después de la parada, genera el respaldo y ejecuta su ensayo.
5. Comprueba la constancia de ensayo y confirma **Autorizar actualización**. La etapa espera el esquema 26 y el diario oficial PENDING_START.
6. Confirma **Autorizar arranque**. Exige HTTPS UP, versión 0.9.1, esquema 26, diario COMPLETE y la modalidad original. TI registra la revisión funcional de U091-5. Exporta la bitácora.
7. Conserva el respaldo privado, el esquema de ensayo, el descriptor anterior y los logs. Coordina su retención según el procedimiento del responsable.

## Atender un bloqueo

Registra el número de ejecución y genera la bitácora. Conserva D:\SIGER-Updater-Datos, el diario config\update-state.json si existe y los logs nativos. Mantén los dumps y la configuración privada bajo custodia. Un temporal client-*.cnf remanente se trata como material privado. El actualizador lo identifica por nombre y no lo abre ni lo elimina.

**Antes de la parada.** Si la ejecución se bloqueó al inspeccionar o al verificar precondiciones, SIGER no se detuvo. La consola muestra el diagnóstico técnico del script (archivo, línea y mensaje, sin credenciales). Corrige la causa, vuelve a seleccionar el ZIP oficial y elige **Inspeccionar paquete e instancia**. Se crea una ejecución nueva. La bloqueada conserva su estado, sus eventos y su carpeta, y recibe el evento RELEVADA con el número de la nueva. No borres ni edites el diario. Un bloqueo durante la parada o en una etapa posterior no admite este reinicio y requiere revisión manual.

**Antes de Update.ps1.** El responsable verifica que el diario oficial y el esquema corresponden a la línea base. Si es aplicable al fallo, U4 documenta el arranque del JAR previo mediante Start.ps1 como la cuenta propietaria. El actualizador deja esta acción física al responsable y conserva la ejecución anterior.

**Desde la frontera de Update.ps1.** Trata el esquema como posiblemente modificado hasta que las evidencias lo determinen. La regla de U5 exige conservar diario, respaldo, descriptor previo y logs, y suspender la operación. El actualizador no ofrece reparar Flyway, borrar el diario, seleccionar el JAR previo ni reintentar.

**Interrupción.** El cierre de interfaz deja el supervisor separado. Cerrar sesión, reiniciar o terminar el supervisor puede interrumpir la ejecución. Al regresar, permite que se clasifique y conserva la evidencia. Cuando hay hijos supervivientes, TI verifica sus PID y estado primero. El actualizador evita declarar éxito, terminar hijos o repetir una etapa automáticamente.
