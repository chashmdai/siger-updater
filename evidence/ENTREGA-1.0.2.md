# SIGER Updater 1.0.2 · Entrega

## Paquete

- Portable x64 en dist\build-b747ac25\SIGER-Updater-1.0.2-win-x64.zip. Tamaño 152247127 bytes. SHA-256 ec4eadf0b39781b9f2a5061bd8386407ca08a8ffb679c9002adac9ddd0b57f12.
- Manifiesto SHA-256 f9b791193a6c7c3ccae01bb4a9d13015e30d39c11dd52ed594c1607af0ceeb85. 1.048 archivos comprobados en el ZIP extraído y en la distribución aprovisionada.
- Copia protegida en D:\Operaciones-SIGER\Updater-1.0.2\SIGER Updater.exe. Se verificaron las ACL de las carpetas existentes y el SHA-256 del descriptor de validación, sin cambios.
- Pruebas del binario extraído y aprovisionado con Windows PATH y PYTHONHOME sin una instalación válida. --version y --comprobar-interfaz pasaron. La prueba de interfaz renderiza la ventana compacta y la principal.

## Flujo de Windows

Los recibos de 1.0.1 registraban una sonda DPAPI satisfactoria y otra solicitud rechazada por el mutex en segundos consecutivos. El diario operativo estaba vacío. En 1.0.2 se confirma el traspaso mediante un evento por intento en la sesión local. La sonda DPAPI usa su propia carpeta privada y no abre el diario de actualización. Se conserva el mutex global de las operaciones.

Corrección funcional en 57bc549. Rediseño en 8fb18db. La suite de Windows aprobó 89 pruebas, incluidos cancelación y reintento, un único lanzamiento automático de la sonda, el evento de Windows y la exclusión operativa entre procesos. El inicio con las credenciales reales del propietario queda para la sesión del operador.

## Capturas revisadas

Los widgets se capturaron con el backend Windows de Qt, la fuente Cabin y estados simulados. Se revisaron escala 100 % y 125 % en escritorio y en ancho compacto.

- [Identificación](ui-1.0.2/01-identificacion.png) y [cancelación](ui-1.0.2/02-identificacion-cancelada.png).
- [Paquete](ui-1.0.2/03-paquete.png) y [vista compacta al 125 %](ui-1.0.2/04-paquete-compacto-125.png).
- [Revisión de ACL](ui-1.0.2/05-revision-de-acl.png) y [detalle de permisos](ui-1.0.2/06-dialogo-de-acl.png).
- [Precondiciones](ui-1.0.2/07-lista-para-parada.png), [confirmación](ui-1.0.2/08-confirmacion-de-parada.png) y [confirmación habilitada](ui-1.0.2/08b-parada-confirmable.png).
- [Evidencias](ui-1.0.2/09-evidencias.png), [consola](ui-1.0.2/10-consola.png) y [resultado](ui-1.0.2/11-resultado.png).

Producción permanece bloqueada. Esta entrega carece de ejecuciones operativas sobre la instancia real de validación.
