# Inventario de calificación

Fecha local 2026-12-01. Alcance de lectura adicional en validación: descriptor de instancia, manifiesto, JAR, diario, scripts y ACL. Las comprobaciones de conexión y migración se ejecutaron exclusivamente en laboratorios bajo D:\siger-updater\.lab.

## Instancia de validación

| Comprobación | Resultado |
|---|---|
| Host y raíz | DDN-TEST-SIGER, 192.168.100.235, D:\sigervalidacion |
| Propietario | El SID de instance.json coincide con DDN-TEST-SIGER\svc-siger-validacion |
| Propósito y modo | VALIDACION, INSTITUCIONAL |
| Artefacto | Versión 0.8.1 y esquema declarado 24. SHA-256 del JAR coincide con F03 y con el descriptor |
| Journal | COMPLETE |
| Registro de servicios | No se encontró config\service.json |
| Scripts instalados | 44 instalados, 44 en A07, cero diferencias |
| MySQL configurado | D:\Herramientas\mysql-8.4 |
| Bloqueo de ACL de la instancia | La raíz concede FullControl a una cuenta adicional. Se hereda sobre instance.json y Update.ps1. La comprobación rechazó también config, tmp, logs, documents y mysql\data |
| Bloqueo de ACL del motor | mysqld.exe concede Modify heredado a S-1-5-11, Usuarios autenticados. Firma Authenticode válida, Oracle |
| PowerShell portable | Ruta externa D:\Herramientas\PowerShell7 ausente. Copia 7.7.0 incluida y comprobada |

El inventario acredita la versión instalada y el esquema del manifiesto. El esquema de la base activa, HTTPS y DPAPI requieren la verificación autorizada con el propietario. El diagnóstico de ACL no efectuó cambios.

## Evidencia del laboratorio

- .lab\ensayo-e9846f0c1c\evidencia\03-sonda-previa.txt. 0.8.1 / 24, proceso, MySQL 8.4.13.
- .lab\ensayo-e9846f0c1c\restauracion\restore-result.json. completed=true. Esquema siger_a_restore_20261201152157_fc5c91. Datos sintéticos sin originales.
- .lab\ensayo-e9846f0c1c\evidencia\10-sonda-final.txt. 0.9.1 / 26, UP, COMPLETE, 0 errores de Flyway, cotejo de originales 0/0/0/0.
- .lab\ensayo-e9846f0c1c\evidencia\11-cierre-laboratorio.txt. Motor propio detenido.
- Suite local: 73 pruebas aprobadas. Contratos, errores de ZIP, permisos Windows, mutex entre procesos, captura PowerShell, límites de migración, cortes y supervisor desacoplado.

## Revisión independiente pendiente

Revisar los límites de confianza de archivos y dependencias, el aprovisionamiento, los cambios de identidad del usuario final, el modo de servicios y el trato de los cortes de sesión. Calificar esos casos en una VM reservada. La solicitud de aceptación real sigue pendiente de un GO separado.
