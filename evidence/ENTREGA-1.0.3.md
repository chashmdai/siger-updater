# SIGER Updater 1.0.3 · Entrega

## Corrección

En la prueba del portable 1.0.2 con la cuenta propietaria, **Inspeccionar paquete e instancia** respondió «El supervisor se bloqueó (ModuleNotFoundError)». El módulo ausente era `win32timezone`.

- `preparar` es la primera etapa que llama a `process_stamp()` (argumento `worker=` de `Journal.create`). `win32process.GetProcessTimes` devuelve una fecha con zona horaria y pywintypes importa `win32timezone` desde código C para construirla. PyInstaller no ve esa importación y el módulo faltaba en el PYZ de 1.0.2. La sonda DPAPI no usa `process_stamp()` y por eso funcionó.
- El intento fallido no escribió ninguna ejecución en el diario, porque el argumento se evalúa antes de `Journal.create`. Sólo quedaron carpetas privadas de trabajo vacías en D:\SIGER-Updater-Datos.
- Corrección en siger_updater\runtime.py con la importación explícita de `win32timezone`. Build.ps1 añade `--hidden-import win32timezone`. La interfaz, los controles de seguridad y el flujo operativo no cambian. El supervisor operativo conserva su mensaje y su formato de constancia.

## Reproducción y regresión

- Congelación de control con el mismo código sin la corrección (.lab\repro-sin-correccion). `--comprobar-supervisor` respondió «El supervisor se bloqueó (ModuleNotFoundError). Módulo ausente: win32timezone.». `win32timezone` no figuraba en su PYZ.
- tests\test_frozen_supervisor.py falla sin la corrección con el mismo mensaje y pasa con ella. La suite completa aprobó 99 pruebas. Una prueba se omite porque requiere SIGER_UPDATER_DIST y se ejecutó aparte contra el binario extraído.

## Paquete

- Portable x64 en dist\build-f966f16e\SIGER-Updater-1.0.3-win-x64.zip. Tamaño 152272799 bytes. SHA-256 8e5b59d1b2a04a5a027fe1c1f77fa307dc70248892cda31a4542cd1a2f961be2.
- Manifiesto SHA-256 3c35849028f40e772f18c905c61204258904fc177b3d362eada9b78a6a09a72e. 1.048 archivos comprobados en el ZIP extraído y en la copia protegida. `win32timezone` figura en el PYZ.
- El build exigió la comprobación del supervisor congelado: solicitud d2ccf9b8d963455999ec99752705dd26, PID 31192, constancia conforme.

## Ejecutable final

Cada comprobación inició el supervisor desacoplado desde el ejecutable, validó su constancia, el diario de comprobación y la secuencia CREADA, INICIO, COMPROBACION, CONFORME. El PID registrado coincidió con el del proceso iniciado.

| Binario | Solicitud | PID | Resultado |
|---|---|---|---|
| ZIP extraído, PATH sólo de Windows y PYTHONHOME inválido | — | 41660 | Conforme |
| Copia protegida D:\Operaciones-SIGER\Updater-1.0.3 | 157657bab8f24918b026cf0afb4b9462 | 34176 | Conforme |

En ambos binarios `--version` y `--comprobar-interfaz` terminaron con 0. En la copia protegida, `verify_installation` acreditó ACL y huellas con el manifiesto 3c35849…a72e, y Aprovisionar-Portable.ps1 -SoloVerificar confirmó 1.048 archivos sin elementos ajenos.

## Copia protegida

D:\Operaciones-SIGER\Updater-1.0.3\SIGER Updater.exe, propietario Administradores, ACL protegida (SYSTEM y Administradores con control total, Usuarios con lectura y ejecución). La copia 1.0.2 se conserva intacta. La custodia D:\SIGER-Updater-Datos se reutiliza sin cambios en su ACL.

Antes y después del aprovisionamiento se cotejaron el SHA-256 del descriptor de D:\sigervalidacion, el inventario de C:\sigera (14.206 archivos) y su última escritura, y los procesos java y mysqld con su PID y hora de inicio. No hubo cambios. Producción sigue deshabilitada en contracts.py.

## Pendiente

La inspección real de paquete e instancia con la cuenta propietaria queda para la prueba del operador. Las guías incluidas en el paquete se generaron antes de añadir estas notas a BITACORA, DECISIONES y PRUEBAS.
