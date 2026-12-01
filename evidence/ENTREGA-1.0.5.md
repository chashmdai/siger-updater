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

## Pendientes antes de operar

1. **Validación, custodia.** `D:\SIGER-Updater-Datos` recibió después de la entrega 1.0.4 una concesión de control total para DEFENSORIANINEZ\nexbyte.proveedor, propagada a 667 elementos (rastro típico de abrir la carpeta con el Explorador y elegir Continuar). Las reglas de 1.0.4 y 1.0.5 rechazan esa custodia y Aprovisionar-Portable.ps1 se detuvo sin instalar la copia 1.0.5. No se modificó. Corrección propuesta, por un administrador:

        icacls "D:\SIGER-Updater-Datos" /remove:g "DEFENSORIANINEZ\nexbyte.proveedor" /T /C

2. **Producción, motor MySQL.** Corrección propuesta para TI, probada en una réplica con la regla estricta del actualizador. Conserva lectura y ejecución para Usuarios:

        icacls "D:\Herramientas\mysql-8.4" /inheritance:d
        icacls "D:\Herramientas\mysql-8.4" /remove:g "*S-1-5-32-545"
        icacls "D:\Herramientas\mysql-8.4" /grant "*S-1-5-32-545:(OI)(CI)RX"

3. **Producción, entrega.** Registrar una entrega posterior a 0.9.1 con su SHA-256 oficial y obtener el GO de la ventana.

Producción no fue modificada ni contactada. SIGER 0.9.1 no se reinstaló. Sin push.
