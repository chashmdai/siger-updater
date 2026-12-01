# Manual de operación

## Preparar el equipo

1. TI verifica las huellas del ZIP portable y de distribucion.json contra la evidencia de entrega. Extrae en D: y ejecuta Guias\Aprovisionar-Portable.ps1 con PowerShell 7, la carpeta extraída y la huella recibida. El modificador SoloVerificar valida la distribución sin aprovisionarla.
2. La aplicación se inicia desde D:\Operaciones-SIGER\Updater\SIGER Updater.exe. El aprovisionamiento crea D:\SIGER-Updater-Datos y conserva intacta la instancia de SIGER.
3. Con el GO separado de la prueba real, TI crea validacion-autorizada.json en la carpeta protegida del ejecutable. El archivo debe contener exactamente referencia, host, root, zipSha256, distribucionSha256, desdeUtc y hastaUtc. Usa DDN-TEST-SIGER, D:\sigervalidacion, la huella A07 y la huella distribuida. Usa fecha/hora UTC ISO 8601 con sufijo Z. Registra la ventana y la persona autorizada en la bitácora institucional.

Ejemplo de forma, pendiente de completar y aprobar. Los marcadores entre llaves son valores de referencia.

    {
      "referencia": "VENTANA-APROBADA",
      "host": "DDN-TEST-SIGER",
      "root": "D:\\sigervalidacion",
      "zipSha256": "97c0b0416898e482ac1f6d946ebb4ba2edefe6687312c6055ea35867adf10bc7",
      "distribucionSha256": "{SHA-256 acordado}",
      "desdeUtc": "{Inicio UTC con Z}",
      "hastaUtc": "{Fin UTC con Z}"
    }

## Ejecutar la actualización

1. Desde la ventana de validación, elige **Abrir como cuenta propietaria**. Completa la autenticación en la consola de Windows. En la nueva ventana confirma la cuenta DDN-TEST-SIGER\svc-siger-validacion.
2. Arrastra SIGER-20261201-091441.zip o usa **Seleccionar ZIP**. Comprueba que la interfaz muestre **Huella A07 conforme**.
3. Elige **Verificar precondiciones**. Confirma la línea base 0.8.1 / 24, motor propio, modalidad de operación, acceso a DPAPI y espacio libre.
4. Con la ventana vigente y sin usuarios, confirma **Autorizar parada**. Después de la comprobación, genera el respaldo y ejecuta su ensayo.
5. Comprueba la constancia de ensayo y confirma **Autorizar actualización**. La etapa espera el esquema 26 y el diario oficial PENDING_START.
6. Confirma **Autorizar arranque**. Exige HTTPS UP, versión 0.9.1, esquema 26, diario COMPLETE y la modalidad original. TI registra la revisión funcional de U091-5. Exporta la bitácora.
7. Conserva el respaldo privado, el esquema de ensayo, el descriptor anterior y los logs. Coordina su retención según el procedimiento del responsable.

## Atender un bloqueo

Registra el número de ejecución y genera la bitácora. Conserva D:\SIGER-Updater-Datos, el diario config\update-state.json si existe y los logs nativos. Mantén los dumps y la configuración privada bajo custodia. Un temporal client-*.cnf remanente se trata como material privado. El actualizador lo identifica por nombre y no lo abre ni lo elimina.

**Antes de Update.ps1.** El responsable verifica que el diario oficial y el esquema corresponden a la línea base. Si es aplicable al fallo, U4 documenta el arranque del JAR previo mediante Start.ps1 como la cuenta propietaria. El actualizador deja esta acción física al responsable y conserva la ejecución anterior.

**Desde la frontera de Update.ps1.** Trata el esquema como posiblemente modificado hasta que las evidencias lo determinen. La regla de U5 exige conservar diario, respaldo, descriptor previo y logs, y suspender la operación. El actualizador no ofrece reparar Flyway, borrar el diario, seleccionar el JAR previo ni reintentar.

**Interrupción.** El cierre de interfaz deja el supervisor separado. Cerrar sesión, reiniciar o terminar el supervisor puede interrumpir la ejecución. Al regresar, permite que se clasifique y conserva la evidencia. Cuando hay hijos supervivientes, TI verifica sus PID y estado primero. El actualizador evita declarar éxito, terminar hijos o repetir una etapa automáticamente.
