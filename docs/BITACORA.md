# Bitácora de implementación

## 2026-12-01 · Alcance y fuentes

- Equipo local DDN-TEST-SIGER. Validación declarada en `D:\sigervalidacion`, bajo `DDN-TEST-SIGER\svc-siger-validacion`. El responsable confirma `runas /profile` para acceder al descriptor.
- A07 acredita el ZIP `SIGER-20261201-091441.zip`, 168638524 bytes, versión 0.9.1 y esquema 26. La inspección previa verificó los 550 hashes internos de la entrega y el ZIP completo. Fuente `C:\sigera\docs\BITACORA_0_9_1.md`.
- `D:\Herramientas\PowerShell7\pwsh.exe` está ausente. El equipo dispone de PowerShell 7.4.6 instalado en Program Files. Se prepara un intérprete portable oficial para el ensayo y la entrega.
- Las ejecuciones de laboratorio usarán exclusivamente instancias aisladas bajo el proyecto. La instancia activa de validación queda fuera de la ejecución.

## 2026-12-01 · Calificación

- PowerShell 7.7.0 x64 se obtuvo de la publicación oficial de Microsoft. SHA-256 del ZIP 7c74e03b20a75b59715847439d046a6214b1863ee79b187872980f139bb4a05f. Authenticode de pwsh.exe válido, Microsoft Corporation.
- El laboratorio reprodujo 0.8.1 / 24 a 0.9.1 / 26 con MySQL 8.4.13. El arranque y el ensayo corrieron con scripts oficiales. PowerShell 7 portable se usó en Restore-Check.ps1. Después del ensayo el script oficial apagó sólo el motor aislado.
- El ensayo final de referencia está en .lab\ensayo-e9846f0c1c. Respaldo conforme y esquema de ensayo siger_a_restore_20261201152157_fc5c91. HTTPS UP, diario COMPLETE, 0 errores de Flyway, JAR conforme y cotejo de originales 0/0/0/0 en el conjunto sintético.
- El adaptador separa la terminación del intérprete del EOF de la consola. Un arranque mediante procesos puede conservar un descriptor de salida heredado. Cada intérprete usa su propio catálogo y caché de módulos.
- Inventario pasivo de validación. El descriptor institucional identifica el SID del propietario, propósito VALIDACION y MySQL en D:\Herramientas\mysql-8.4. El JAR corresponde a F03, 0.8.1 y esquema 24 declarado. Diario previo COMPLETE, sin descriptor de servicios. El esquema efectivo por MySQL y el contexto de DPAPI no se sondearon en esta instancia.
- Bloqueo previo a la aceptación. La ACL de D:\Herramientas\mysql-8.4\bin\mysqld.exe concede modificación a usuarios autenticados. El supervisor verifica esa situación y se detiene. La revisión y regularización corresponden a TI en la próxima etapa autorizada.

## 2026-12-01 · Corrección 1.0.3 del supervisor congelado

- Síntoma en la prueba del portable 1.0.2 con la cuenta propietaria: runas, DPAPI y la huella A07 conformes; **Inspeccionar paquete e instancia** respondió «El supervisor se bloqueó (ModuleNotFoundError)».
- Causa raíz. `preparar` es la primera etapa que llama a `process_stamp()` al crear la ejecución en el diario. `win32process.GetProcessTimes` entrega una fecha con zona horaria y pywintypes la construye importando `win32timezone` desde código C. PyInstaller sólo ve importaciones del bytecode, por lo que el módulo no quedó en el PYZ de 1.0.2. La sonda DPAPI nunca llama a `process_stamp()` y por eso funcionaba.
- Sin filas en el diario. El argumento `process_stamp()` se evalúa antes de `Journal.create`, así que el intento fallido sólo dejó carpetas privadas vacías de trabajo en la custodia. La inspección puede repetirse.
- Corrección. `runtime.py` importa `win32timezone` explícitamente y el build añade `--hidden-import win32timezone`. La interfaz, los controles de seguridad y el flujo operativo no cambian.
- Regresión. Una congelación de control sin la corrección reprodujo en el ejecutable real «El supervisor se bloqueó (ModuleNotFoundError). Módulo ausente: win32timezone.». El build 1.0.3 exige que el ejecutable inicie su supervisor desacoplado y valide la respuesta (`--comprobar-supervisor`).

## 2026-12-01 · Corrección 1.0.4 de la sonda de precondiciones

- Síntoma en la prueba real de 1.0.3: autenticación, DPAPI, supervisor, inspección y aceptación de 17 observaciones ACL conformes. En **Verificar precondiciones**, Verify-Targets.ps1 y Test-ServiceIdentity.ps1 terminaron con código 0 y Probe.ps1 con código 1 en 0,9 s y 6 líneas fuera del catálogo. El diario quedó en BLOQUEADA_PREVIA a las 20:18:29 UTC.
- Evidencia. El diario y la custodia no conservaban las líneas omitidas. El registro Microsoft-Windows-PowerShell/Operational guardó el evento 4100 del PID 17076: «No se puede ejecutar un documento en medio de una canalización: …\runtime\java25\bin\java.exe», identificador CantActivateDocumentInPipeline. La copia de ca.pem del cliente privado no se creó, de modo que la sonda falló antes de MySQL.
- Causa raíz. Require-Java25 de Common.ps1 ejecuta `& java.exe --version | Out-String`. PowerShell sólo trata un .exe como aplicación si su extensión figura en PATHEXT. El entorno restringido del adaptador no incluía PATHEXT, así que java.exe se trató como documento. Verify-Targets y Test-ServiceIdentity no canalizan ejecutables nativos. El ensayo de laboratorio ejecutaba los scripts con el entorno completo y no recorría el adaptador.
- Corrección. El adaptador fija PATHEXT con el valor predeterminado de Windows, sin heredarlo. Los scripts oficiales no cambian.
- Diagnóstico. Probe.ps1, Run-Official.ps1 y Verify-Targets.ps1 entregan un error terminante como dato estructurado. El diario registra script, línea, mensaje e identificador en un evento DIAGNOSTICO y el aviso de bloqueo los incluye. El texto se reduce a una línea de 300 caracteres como máximo, sin caracteres de control y sin el valor que sigue a claves como password, token o secret. Para un script sin ese adaptador se informa el FullyQualifiedErrorId.
- Reinicio. Una ejecución BLOQUEADA_PREVIA o INTERRUMPIDA_PREVIA en inspección o verificación puede relevarse con una ejecución nueva desde la interfaz. La anterior conserva estado, eventos y carpeta, y recibe el evento RELEVADA. Un bloqueo durante la parada o después sigue exigiendo revisión manual.
- Laboratorio con el adaptador real (.lab\ensayo-58aa296691). Probe, Stop, Backup, Restore-Check con PowerShell 7, Update y Start recorrieron el entorno restringido. 0.8.1 / 24 → 0.9.1 / 26, HTTPS UP, diario COMPLETE, 0 errores de Flyway, originales 0/0/0/0 y cero temporales client-*.cnf. Sólo se detuvo el motor del laboratorio.

## 2026-12-01 · Versión 1.0.5 para validación y producción

- Aceptación real de 1.0.4 en DDN-TEST-SIGER: 0.8.1 / 24 → 0.9.1 / 26, respaldo íntegro, 195 documentos verificados en el ensayo, HTTPS UP y diario COMPLETE.
- Diagnóstico de solo lectura de DDN-SIGER (siete archivos). Windows Server 2022 en dominio con cuenta local DDN-SIGER\svc-siger, sin privilegios y dueña de la instancia. DPAPI 5 de 5. IPv4 192.168.100.9. SIGER 0.9.1 / 26 en servicios SIGER y SIGERMySQL. MySQL 8.4.13 en D:\Herramientas\mysql-8.4, como en validación; no hay una migración a 8.0 prevista. Los 44 scripts instalados coinciden con A07. Integraciones PULL automática y Graph activas con archivos privados. 993 GiB libres y ningún enlace en la instancia.
- El error 123 de OpenSCManager del bloque G provenía del diagnóstico: PowerShell entrega $null como cadena vacía a un parámetro string de P/Invoke. El descriptor de ambos servicios concede a la cuenta iniciar y detener, y Estado.ps1 los leyó con esa cuenta.
- Visibilidad WMI. Con la cuenta propietaria, WMI oculta ruta y argumentos de java y mysqld iniciados por el SCM. Los scripts oficiales acreditan el proceso por la cadena del servicio (Estado.ps1: AppRunning True). El código Python del actualizador no inspecciona procesos de SIGER.
- ACL. Las reglas de assert_acl aplicadas al inventario E aceptan toda la instancia. Sólo D:\Herramientas\mysql-8.4, bin y doce subcarpetas heredan para Usuarios la creación de archivos y carpetas (0x2 y 0x4), lo que permite colocar una DLL junto a mysqld.exe. Producción no acepta observaciones: TI debe retirar esa concesión antes de la primera ejecución.
- Cambios: perfil de producción habilitado con su evidencia; propósito, rama de MySQL y mutex por perfil (validación conserva el nombre del mutex); aceptación de ACL sólo en validación; registro Release y catálogo protegido de entregas con registro desde la interfaz mediante UAC; textos de versión y entorno tomados de la entrega y del perfil.
- Laboratorio de servicios .lab\servicios-bfbe07ec. Cuenta local temporal sin privilegios, instancia inicializada con ella e Install-Service.ps1 oficial. La cadena Probe, Stop, Backup, Restore-Check, Update, Start y sonda final recorrió el adaptador real con esa cuenta, y los contratos del actualizador la validaron en modalidad de servicios. Se reprodujo la ocultación WMI de producción. Se retiraron servicios, derecho, cuenta y credencial.

## 2026-12-01 · Instalación de 1.0.5 en validación y procedimiento de ACL de producción

- GO para retirar de D:\SIGER-Updater-Datos la concesión a la cuenta administrativa compartida. Se respaldaron las ACL de 1.762 elementos y el inventario de 1.545 archivos. Se retiró solo esa concesión. Las evidencias quedaron idénticas y la custodia volvió a cumplir las reglas del actualizador.
- Copia protegida 1.0.5 instalada y verificada. La detección de solo lectura reconoce el perfil, la cuenta, el catálogo (solo A07) y la instancia 0.9.1 / 26, y rechaza repetir A07.
- Procedimiento y guion de corrección de la ACL de MySQL en producción, ensayados en réplicas, incluida la vuelta atrás. Alcance funcional congelado en 1.0.5.

## 2026-12-01 · Versión 1.0.6

- Prueba del operador con 1.0.5 en validación: autenticación conforme y DPAPI 1 de 1.
- Defecto: con la última ejecución COMPLETA, la interfaz ocultaba el botón principal y la selección del ZIP, y no ofrecía ninguna acción. El diario y el supervisor ya admitían una ejecución nueva después de una COMPLETA. Corrección: en ese estado el botón principal ofrece «Nueva actualización». Al pulsarlo prepara la selección de una entrega, incluido su registro, sin modificar el diario. La ejecución nueva se crea al inspeccionar y la anterior conserva estado, eventos y carpeta.
- Defecto: la etiqueta inferior decía «Producción bloqueada» en validación aunque desde 1.0.5 el binario opera ambos perfiles. Ahora nombra el entorno: «Instancia de validación» o «Instancia de producción».
- Dos defectos de la corrección, detectados en la revisión: la versión instalada de la ejecución anterior seguía visible y el aviso de bloqueo previo aparecía en la preparación nueva. Ambos quedaron corregidos y cubiertos por la prueba de regresión.
- El generador de capturas usaba el contexto simulado de 1.0.3 y mostraba versiones vacías. Se completó; las capturas del README se regeneraron con identidad sintética.

## 2026-12-04 · Versión 1.0.7: contrato con SIGER

- UV-0.9.2 (validación, 0.9.1 / 26 → 0.9.2 / 29 con B10) quedó bloqueado por 1.0.6 en la inspección, antes de detener SIGER: «Un script instalado difiere de la entrega». Causa confirmada: lo instalado se comparaba con la candidata, y B10 modifica 6 scripts y agrega 2. La ejecución 97f60197… se conserva como evidencia y puede relevarse.
- Encargo extraordinario y GO del responsable (D1-D7 en DECISIONES D10). Lo instalado se acredita contra la entrega activa, anclada al JAR acreditado y a su manifiesto; la candidata, contra su registro. Sobrantes observados sin bloquear. Sonda de identidad contra la entrega activa. Mensaje de Start.ps1 por patrón. Candidata explícita en check_journal y sin valores por defecto de A07. Flyway generalizado (V25 y V26 fijos pasan a «exactamente las consecutivas»). Scripts del contrato exigidos al registrar y al preparar. CONTRATO-SIGER.md reúne cada exigencia con su dueño y archivo:línea.
- Revisión integral: los acoplamientos de versión fuera de la base A07 y BASE_JARS eran el conjunto de scripts y la sonda de la candidata, el mensaje de Start.ps1, los valores por defecto de check_journal y files.py, el control de V25 y V26 en Probe.ps1, el esquema 26 del resultado en la interfaz, Render-UI y el ensayo aislado. La prueba guardián impide reintroducirlos.
- Suite: 183 aprobadas y 1 omitida (184 casos). 32 de las 38 pruebas nuevas fallan sobre 0cffcc0; las mutaciones M1 y M2 hacen fallar sus pruebas y se restauraron. Ensayo aislado A07 0.9.1 / 26 → B10 0.9.2 / 29 conforme hasta COMPLETE, salud UP y Flyway V27 a V29, con los scripts conformes antes y después de la promoción y el rechazo previo a Flyway de un respaldo sin ensayo o vencido. Verificación previa de solo lectura contra la instancia real de validación: 0 alterados, 0 ausentes y 0 sobrantes.
- Defecto del ensayo corregido: sin retener el handle del proceso, Start-Process podía devolver un código de salida vacío y el ensayo lo trataba como una falla.
