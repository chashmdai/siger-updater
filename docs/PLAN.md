# Plan de SIGER Updater

GO de implementación del 1 de diciembre de 2026. La aceptación real requiere un GO separado. Desde 1.0.5 el ejecutable reconoce validación y producción; cada ejecución en producción requiere su propio GO.

| Hito | Entregable | Evidencia |
|---|---|---|
| 1 | Contratos para A07, perfiles, identidad y PowerShell | Inventario y decisiones |
| 2 | Instalación protegida, supervisor, diario y adaptador | Pruebas unitarias y simulaciones |
| 3 | Pantalla operativa en español y consola | Capturas y recorrido automatizado |
| 4 | Ensayo Windows/MySQL aislado y distribución x64 | Resultados del ensayo y huellas del build |
| 5 | Revisión independiente y aceptación real | Pendientes de autorización y revisión |

## 1.0.7 · Contrato con SIGER

Encargo extraordinario del responsable y GO de implementación del 4 de diciembre de 2026, tras el bloqueo de UV-0.9.2 con 1.0.6. La acreditación real en validación y la instalación en producción requieren autorizaciones separadas.

| Paso | Entregable | Evidencia |
|---|---|---|
| 1 | Scripts y sonda instalados acreditados contra la entrega activa (D1-D3) | Regresión del caso UV-0.9.2, anclas de SHA256SUMS.txt, sobrantes y mutaciones M1 y M2 |
| 2 | Mensaje de Start.ps1 por patrón y candidata explícita (D4-D5) | Pruebas de consola y de firmas sin valores por defecto |
| 3 | Flyway generalizado y datos de la UI derivados | Probe.ps1 real con funciones simuladas y check_flyway |
| 4 | Scripts del contrato y compatibilidad N → N+1 | Etapas simuladas completas y rupturas de contrato |
| 5 | Ensayo aislado por registro y prueba guardián | Ensayo 0.9.1/26 → 0.9.2/29 con el ZIP real de B10 |
| 6 | Versión 1.0.7, [contrato](CONTRATO-SIGER.md), decisiones y documentación | Suite completa y build del portable |
| 7 | Acreditación real UV-0.9.2 en validación | evidence/ENTREGA-1.0.7.md, con autorización expresa |
