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
