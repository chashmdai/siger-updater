# SIGER Updater 1.0.4 · Entrega

## Fallo observado con 1.0.3

La prueba real superó autenticación, DPAPI, supervisor, inspección y la aceptación de 17 observaciones ACL. En **Verificar precondiciones**, Verify-Targets.ps1 y Test-ServiceIdentity.ps1 terminaron con código 0. Probe.ps1 terminó con código 1 en 0,9 s con 6 líneas fuera del catálogo. La ejecución 96568f0c94c14ae7b7313671d523e6c4 quedó en BLOQUEADA_PREVIA, etapa verificar, a las 20:18:29 UTC. SIGER no se detuvo.

## Causa raíz

- El evento 4100 de Microsoft-Windows-PowerShell/Operational, PID 17076, registró el error: «No se puede ejecutar un documento en medio de una canalización: …\runtime\java25\bin\java.exe», identificador CantActivateDocumentInPipeline. Las 6 líneas corresponden a ese registro de error.
- Require-Java25, de Common.ps1 oficial, ejecuta `& java.exe --version | Out-String`. PowerShell sólo trata un .exe como aplicación si su extensión figura en PATHEXT. El entorno restringido del adaptador no definía PATHEXT.
- La sonda falló antes de MySQL: la copia privada de ca.pem no llegó a crearse. Las otras dos sondas no canalizan ejecutables nativos. El ensayo anterior ejecutaba los scripts con el entorno completo y no pasaba por el adaptador.
- Reproducción local con el entorno del adaptador: el mismo error con un ejecutable del sistema, código 0 al añadir PATHEXT.

## Cambios

- `powershell.py`: PATHEXT fijo con el valor predeterminado de Windows, sin herencia.
- Diagnóstico seguro. Probe.ps1, Run-Official.ps1 y Verify-Targets.ps1 emiten el error terminante como dato estructurado. El diario registra `DIAGNOSTICO · PowerShell · script:línea · mensaje · identificador` y el aviso de bloqueo lo repite. Una sola línea de hasta 300 caracteres, sin controles y con el valor tras password, token, secret o clave omitido. Para Test-ServiceIdentity.ps1 se usa el FullyQualifiedErrorId.
- Reinicio. Una ejecución BLOQUEADA_PREVIA o INTERRUMPIDA_PREVIA en inspección o verificación se releva con una ejecución nueva. La anterior conserva estado, eventos y carpeta, y recibe el evento RELEVADA. Durante la parada o después sigue la revisión manual.
- Los scripts oficiales de SIGER, la arquitectura y el diseño de la interfaz no cambian. La interfaz sólo vuelve a ofrecer la selección del ZIP en el caso reiniciable.

## Pruebas

- Suite completa: 116 aprobadas, más la prueba del binario congelado ejecutada aparte contra el ZIP extraído.
- `test_native_executable_in_pipeline_runs_under_adapter_environment` reproduce el fallo. Sin PATHEXT falla con «Pipeline.ps1 terminó con código 1 · CantActivateDocumentInPipeline».
- Nuevas pruebas del diagnóstico en los tres adaptadores, de la redacción de credenciales, del reinicio en diario, supervisor e interfaz, y de los casos no reiniciables.
- Laboratorio .lab\ensayo-58aa296691 con el adaptador real: Probe, Stop, Backup, sonda del respaldo, Restore-Check con PowerShell 7, Update, Start y sonda final. 0.8.1 / 24 → 0.9.1 / 26, HTTPS UP, diario COMPLETE, 0 errores de Flyway, originales 0/0/0/0, cero temporales client-*.cnf. Se cerró sólo ese laboratorio.

## Paquete

- dist\build-10ca1462\SIGER-Updater-1.0.4-win-x64.zip. 152651792 bytes. SHA-256 140ff41681f2c55c46b788fa252789985afece8fc3ad537e93eb4333969a0155.
- Manifiesto SHA-256 84baff59ea457f04e138a5edc533df3aa78ed39792bc5c4ad26f157280e20f7b. 1.055 archivos; los 7 adicionales son las capturas sintéticas de las guías.
- Los adaptadores empaquetados coinciden byte a byte con los probados.

| Binario | Comprobación del supervisor | Otras comprobaciones |
|---|---|---|
| Build | Conforme · PID 35084 | `--version`, `--comprobar-interfaz` |
| ZIP extraído, entorno sin Python | Conforme · PID 7772 | Manifiesto, prueba congelada, `--version`, `--comprobar-interfaz` |
| Copia protegida | Conforme · PID 38652 · solicitud 501c4cb6… | `verify_installation`, manifiesto, `--version`, `--comprobar-interfaz` |

## Copia protegida

D:\Operaciones-SIGER\Updater-1.0.4\SIGER Updater.exe, propietario Administradores, ACL protegida. Las copias 1.0.2 y 1.0.3 se conservan. Antes y después se cotejaron el descriptor de validación, C:\sigera, los procesos java y mysqld, la ACL de la custodia y el SHA-256 del diario operativo. No hubo cambios.

## Reanudar la prueba

1. Abre 1.0.4 como cuenta propietaria y comprueba **DPAPI acreditada**.
2. La interfaz muestra la ejecución 96568f0c… bloqueada antes de la parada. Selecciona el ZIP oficial y elige **Inspeccionar paquete e instancia**.
3. Se crea una ejecución nueva. Acepta de nuevo las observaciones ACL, que quedan vinculadas a esa ejecución, y verifica precondiciones.

Producción sigue bloqueada. Sin push.
