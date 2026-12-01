# SIGER Updater 1.0.5 · Entrega

Un único ejecutable para DDN-TEST-SIGER (validación) y DDN-SIGER (producción), con catálogo protegido de entregas.

## Evidencia de producción (solo lectura, 2026-12-01)

| Ámbito | Resultado | Efecto en el actualizador |
|---|---|---|
| Equipo y cuenta | Windows Server 2022 en dominio. Cuenta local DDN-SIGER\svc-siger, sin privilegios y dueña de la instancia. IPv4 192.168.100.9 | Perfil de producción habilitado con estos datos |
| DPAPI | Test-ServiceIdentity.ps1 oficial: 5 de 5 CLIXML, Defender NO_CONFIGURADO | Compatible |
| SIGER | 0.9.1 / 26 (A07), diario COMPLETE, HTTPS UP | A07 no aplica; requiere una entrega posterior registrada |
| MySQL | 8.4.13 en D:\Herramientas\mysql-8.4, firma Oracle | Rama 8.4 en el perfil; no hay migración a 8.0 prevista |
| Servicios | SIGER y SIGERMySQL con .\svc-siger. El descriptor concede a la cuenta consultar, iniciar y detener | Compatible |
| Error 123 | Lo causó el comando de diagnóstico: PowerShell pasa $null como cadena vacía a OpenSCManager | Sin efecto. Se acreditaron los derechos con la API correcta en el laboratorio |
| Visibilidad WMI | La cuenta no ve ruta ni argumentos de java y mysqld lanzados por el SCM | Los scripts oficiales acreditan por la cadena del servicio. El código Python no inspecciona esos procesos |
| Scripts | 44 de 44 idénticos a A07 | Compatible |
| Integraciones | PULL AUTOMATICO y Graph activos, archivos de credenciales privados | Compatible |
| Espacio y enlaces | 993 GiB libres, instancia de 1,61 GiB, sin enlaces | Compatible |
| ACL | Toda la instancia cumple la regla estricta. Usuarios hereda 0x2 y 0x4 (crear archivos y carpetas) en D:\Herramientas\mysql-8.4, bin y 12 subcarpetas de lib | **Bloquea.** Permite colocar una DLL junto a mysqld.exe, que corre como svc-siger |

## Cambios

- Perfil de producción habilitado. Propósito, rama de MySQL y nombre del mutex por perfil. Validación conserva `Global\SIGER-Updater-DDN-TEST-SIGER-sigervalidacion`.
- Las observaciones de ACL sólo se aceptan en validación. Producción no tiene informe: la primera concesión amplia bloquea.
- Registro `Release` y catálogo protegido `D:\Operaciones-SIGER\Catalogo\entregas.json` (propietario Administradores; escriben sólo Administradores y SYSTEM; se valida en cada lectura).
- Registro desde la interfaz: **Registrar entrega…** aparece si el ZIP no está en el catálogo. Windows pide autorización administrativa (UAC). El proceso elevado verifica la distribución, cada huella interna y el manifiesto, y exige el SHA-256 del registro oficial. Sólo agrega entradas.
- Cada ejecución guarda la entrega y la huella del catálogo, y en cada etapa vuelve a cotejar la entrega. La instancia debe tener un JAR conocido y la candidata debe ser posterior.
- Textos de versión, esquema, entorno y prefijo de ventana (VAL o PRD) tomados de la entrega y del perfil. El provisionamiento admite ambos equipos.
- `inspect_release` verifica todas las huellas internas antes de registrar. Las pruebas cierran sus ventanas Qt (`tests\conftest.py`).

## Pruebas

- Suite: 140 aprobadas, más la prueba del binario congelado contra el ZIP extraído. Tres corridas completas consecutivas sin fallas.
- Nuevas: catálogo y registro (huella oficial, sólo agrega, administrador elevado, ACL abierta, entradas alteradas), entrega sintética 0.9.2 preparada y verificada como A07, versiones admitidas (validación antes de A07, producción hoy y después), estado por propósito y rama de MySQL, sonda de identidad por entrega, mutex, interfaz de registro y confirmación de producción.
- **Modalidad de servicios** (.lab\servicios-bfbe07ec): cuenta local temporal sin privilegios, instancia inicializada con ella e Install-Service.ps1 oficial, con el mismo descriptor de servicio de producción. Probe, Stop, Backup, sonda del respaldo, Restore-Check (PowerShell 7), Update, Start y sonda final recorrieron el adaptador real con esa cuenta. Los contratos del actualizador validaron Running/Running, Stopped/Running, PENDING_START y COMPLETE (0.9.1 / 26, HTTPS UP, originales 0/0/0/0, cero temporales client-*.cnf). Se reprodujo la ocultación WMI de producción y la cuenta tuvo consultar, iniciar y detener en ambos servicios.
- Limpieza del laboratorio: Stop.ps1 -AlsoMySql, Uninstall-Service.ps1, retiro de SeServiceLogonRight, cuenta y credencial eliminadas. Queda la carpeta de perfil C:\Users\siger-lab-svc, cuyo hive Windows mantiene cargado; se elimina tras el próximo reinicio.

## Paquete

- dist\build-d21a42f0\SIGER-Updater-1.0.5-win-x64.zip. 152672690 bytes. SHA-256 6c053a5e9dddf3f5a818b2a60c9d094289702702d7fa0974a55f429340302a8a.
- Manifiesto SHA-256 669d0f5448a2313829e1c03872044a78d51f17af2f226bca0c8b69af3d2dec3c. 1.055 archivos.
- Build con supervisor congelado conforme (PID 2148). ZIP extraído: manifiesto, prueba congelada, entorno sin Python (PID 14444), `--version` y `--comprobar-interfaz` conformes. Adaptadores idénticos a los probados.

## Custodia de validación (GO del 2026-12-01)

Después de la entrega 1.0.4, `D:\SIGER-Updater-Datos` recibió control total para DEFENSORIANINEZ\nexbyte.proveedor: explícito en la raíz y en la carpeta de la ejecución de aceptación 8b90e3fd…, y heredado en otros 665 elementos. Es el rastro típico de abrir la carpeta con el Explorador y elegir Continuar. Las reglas de 1.0.4 y 1.0.5 rechazaban esa custodia y el aprovisionamiento de 1.0.5 se detuvo sin instalar.

- Respaldo previo en `.lab\custodia-acl-20261201-185227`: `icacls /save` de los 1.762 elementos (SHA-256 a17187e963d12b06b81ed13f9fe37f0bd4b12f2b8ed37c3ab1b9c584e6f6e9de), SDDL de la raíz e inventario de 1.545 archivos con tamaño y SHA-256.
- Corrección acotada: `icacls D:\SIGER-Updater-Datos /remove:g *S-1-5-21-4157705831-2083893209-2917438436-2793 /T /C`. 1.762 elementos procesados, sin errores; quedan cero concesiones a esa cuenta. La raíz vuelve a SYSTEM, Administradores y svc-siger-validacion.
- Evidencias intactas: 1.545 archivos antes y después, sin diferencias de tamaño ni SHA-256 y sin archivos nuevos. Se excluyó del cotejo `hsperfdata_svc-siger-validacion\38996`, el archivo de rendimiento que la JVM de SIGER mantiene abierto mientras corre. El diario sigue legible: tres ejecuciones; la última, 8b90e3fd…, COMPLETA con 111 eventos. La custodia cumple las reglas del actualizador.
- Observación sin cambio: la JVM de SIGER crea `temp\hsperfdata_svc-siger-validacion` con lectura para Todos dentro de la carpeta temporal de la ejecución. Contiene contadores de rendimiento, no credenciales, y queda fuera del GO.

## Instalación en validación

- `D:\Operaciones-SIGER\Updater-1.0.5\SIGER Updater.exe`: 1.055 archivos conformes con el manifiesto 669d0f54…ec3c. ACL y huellas acreditadas por `verify_installation`.
- Supervisor congelado desde la copia protegida: conforme, solicitud 07c87f32b1b845288f8e2ad660a17fe1, PID 13888. `--version` y `--comprobar-interfaz` conformes.
- No cambiaron el descriptor de validación, C:\sigera, los procesos java y mysqld, la ACL de la custodia ni el diario.

## Detección de la instancia actual (solo lectura, mismo código del paquete)

| Comprobación | Resultado |
|---|---|
| Perfil del equipo | Validación, habilitado, acepta observaciones de ACL. Dirección presente y mutex sin cambios respecto de 1.0.4 |
| Cuenta propietaria | DDN-TEST-SIGER\svc-siger-validacion, igual al ownerSid del descriptor |
| Catálogo | Aún no existe. Entregas acreditadas: A07 0.9.1/26. `D:\Operaciones-SIGER` cumple las ACL para alojarlo |
| Instancia | INSTITUCIONAL / VALIDACION, 0.9.1 / esquema 26, JAR de A07, diario oficial COMPLETE, scripts idénticos a A07, 178 binarios inventariados, 17 observaciones de ACL agrupadas |
| A07 | Rechazada: «La entrega A07 (0.9.1) no es posterior a la instalada (0.9.1).» |

La autenticación con runas y DPAPI requiere la contraseña de la cuenta propietaria y queda para la prueba del operador.

## Producción: procedimiento de ACL del motor

Procedimiento en `docs\PROCEDIMIENTO-ACL-MYSQL.md` y guion `scripts\Corregir-ACL-MySQL.ps1` (SHA-256 0e04c3e5cca3e723af594b7d96ec13f4865215f84f803f1af3a6fb3e23a3263b). Comprobación previa, respaldo `icacls /save` con inventario, modificación acotada a la carpeta del motor, verificación posterior y vuelta atrás. Se ensayó en réplicas con el patrón de producción; queda para que el responsable lo ejecute en DDN-SIGER.

## Pendientes

1. Prueba del operador en validación con 1.0.5: autenticación, DPAPI y vista de la instancia. Inspeccionar con A07 crearía una ejecución que la verificación bloquearía por versión; no es necesario.
2. Producción: ejecutar el procedimiento de ACL, registrar una entrega posterior a 0.9.1 con su SHA-256 oficial y obtener el GO de la ventana.
3. Laboratorio: la carpeta de perfil `C:\Users\siger-lab-svc` se elimina tras el próximo reinicio, cuando Windows libere su hive.

El alcance funcional queda congelado en 1.0.5. Producción no fue modificada ni contactada. SIGER no se reinstaló ni se repitió A07. Sin push.
