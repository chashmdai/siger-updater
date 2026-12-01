# SIGER Updater 1.0.6 · Entrega

Corrección de dos defectos observados por el operador en 1.0.5. El alcance funcional sigue congelado: no hay funciones nuevas, refactorizaciones ni otros cambios visuales.

## Defectos

| Defecto | Causa | Corrección |
|---|---|---|
| Tras una ejecución COMPLETA la interfaz quedaba en «Actualización verificada» sin ninguna acción | `render()` ocultaba el botón principal y la selección del ZIP, y `current_stage()` no devolvía etapa. El diario y el supervisor ya admitían una ejecución nueva | En ese estado el botón principal muestra «Nueva actualización». Al pulsarlo prepara la selección y, si corresponde, el registro de la entrega, sin modificar el diario. La ejecución nueva se crea al inspeccionar; la anterior conserva estado, eventos y carpeta |
| Etiqueta inferior «Producción bloqueada» | Texto fijo; desde 1.0.5 el binario opera validación y producción | La etiqueta nombra el entorno: «Instancia de validación» o «Instancia de producción» |

La revisión visual detectó dos defectos en la primera versión de la corrección. Se mantenía la versión instalada de la ejecución anterior y aparecía el aviso de bloqueo previo a la parada. Ambos quedaron corregidos y forman parte de la prueba de regresión.

## Pruebas

- Regresión de la interfaz:
  - En el estado COMPLETA el botón es visible y está habilitado.
  - Pulsarlo no lanza el supervisor ni altera la ejecución.
  - La selección del ZIP aparece, la versión instalada vuelve a «Por verificar» y el aviso no menciona un bloqueo.
  - Con la entrega seleccionada se lanza `preparar`. Cuando existe la ejecución nueva, la interfaz la muestra normalmente.
- Etiqueta por entorno en validación y producción.
- Diario y supervisor: una ejecución nueva tras una COMPLETA deja intactos estado, eventos y carpeta de la anterior.
- Suite: 145 aprobadas, más la prueba del binario congelado contra el ZIP extraído, en ejecuciones repetidas desde Windows PowerShell. Desde Git Bash fallan cuatro pruebas del catálogo porque MSYS cambia el propietario predeterminado de los archivos (ver docs\PRUEBAS.md).
- La última ejecución real de validación (8b90e3fd…, COMPLETA) contiene versión y esquema de origen y la huella de A07. La interfaz la muestra como 0.8.1 → 0.9.1 y ofrece la nueva actualización.
- El generador de capturas usaba un contexto simulado de 1.0.3. Se completó y las capturas del README se regeneraron con identidad sintética.

## Paquete

- dist\build-8a67a8ed\SIGER-Updater-1.0.6-win-x64.zip. 152675857 bytes. SHA-256 909b475d323a5ae046ee76d5a140ee11f86d3c354c9f40d129f761235ed21e97.
- Manifiesto SHA-256 0d0a4a71b9e0d9870f7a44db0254eb05307ac0e04ddb3a2b80f4fb5c3431bf8c. 1.056 archivos; el adicional es docs\PROCEDIMIENTO-ACL-MYSQL.md en las guías.
- Supervisor congelado conforme en el build (PID 35936), en el ZIP extraído con un entorno sin Python (PID 25028) y en la copia protegida (PID 17604, solicitud 6ebe8a032f68423ca0df9e8446de4915). Adaptadores idénticos a los probados.

## Copia protegida

D:\Operaciones-SIGER\Updater-1.0.6\SIGER Updater.exe. 1.056 archivos conformes. `verify_installation`, `--version` y `--comprobar-interfaz` conformes. Antes y después no cambiaron el descriptor de validación, C:\sigera, los procesos de SIGER, la ACL de la custodia, el diario ni el catálogo. Las copias anteriores se conservan.

SIGER no fue modificado y A07 no se repitió. Sin push.
