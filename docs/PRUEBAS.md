# Pruebas reproducibles

Ejecuta en Windows x64 desde el proyecto en D:. Mantén la instancia activa fuera de la ejecución.

## Preparar el entorno

Instala CPython 3.13.14 x64 en D: con un gestor portable, crea .venv y usa requirements-build.txt. La implementación se verificó con PySide6 Essentials 6.10.2, pywin32 311, PyInstaller 6.19.0 y pytest 9.0.2. Configura los directorios de caché y temporales del gestor en D:.

    $env:TEMP = 'D:\siger-updater\.tools\tmp'
    $env:TMP = $env:TEMP
    $env:PYTHONDONTWRITEBYTECODE = '1'
    .venv\Scripts\python.exe -m pytest -q --basetemp .lab\pytest-local
    .venv\Scripts\python.exe scripts\Render-UI.py --screenshots evidence\ui
    .\scripts\Build.ps1

El build descarga, si hace falta, el ZIP de PowerShell 7.7.0 x64 y exige la huella 7c74e03b20a75b59715847439d046a6214b1863ee79b187872980f139bb4a05f publicada para el recurso. El ensayo busca el mismo runtime previamente extraído en .tools\PowerShell7.

Ejecuta la suite desde Windows PowerShell elevada. Git Bash (MSYS) cambia el propietario predeterminado de los archivos que crea a la cuenta del usuario; con él fallan las pruebas del catálogo, que esperan el propietario Administradores de un proceso elevado.

## Supervisor congelado

tests\test_frozen_supervisor.py reproduce el fallo de 1.0.2. Tras cargar el lanzador, bloquea toda importación que no provenga de una sentencia import, como ocurre en el ejecutable de PyInstaller, y recorre la ruta nativa de preparar. Sin la corrección falla con «Módulo ausente: win32timezone». Para comprobar una distribución construida:

    $env:SIGER_UPDATER_DIST = 'D:\ruta\SIGER Updater'
    .venv\Scripts\python.exe -m pytest -q --basetemp .lab\pytest-congelado tests\test_frozen_supervisor.py
    & "$env:SIGER_UPDATER_DIST\SIGER Updater.exe" --comprobar-supervisor D:\siger-updater\.lab\comprobacion-nueva

La carpeta indicada no debe existir. Al terminar contiene el diario de comprobación, la constancia respuesta-*.json y resultado.json. Build.ps1 ejecuta la misma comprobación y detiene la entrega si falla.

## Modalidad de servicios

El laboratorio de servicios usa una cuenta local temporal sin privilegios como propietaria. Esa cuenta inicializa la instancia con Init-Server.ps1 y un administrador registra SIGER y SIGERMySQL con Install-Service.ps1. Con la misma cuenta se ejecutan Start.ps1 y la cadena completa a través del adaptador, validada con check_status, check_backup, check_restore, check_journal y check_originals. Requiere un equipo sin servicios SIGER registrados. Al terminar se detiene con Stop.ps1 -AlsoMySql, se retira con Uninstall-Service.ps1 y se eliminan el derecho de inicio como servicio, la cuenta y su perfil. La ejecución del 2026-12-01 está en .lab\servicios-bfbe07ec.

## Ensayo Windows/MySQL aislado

Usa las dos entregas oficiales desde C:\sigera\release, un binario MySQL 8.4 en D:\Herramientas\mysql-8.4 y puertos propios 3446/19446. El harness coteja las huellas, extrae ambas entregas en su laboratorio y crea un datadir desechable. El flujo ejecuta los scripts oficiales y el adaptador de lectura. El ensayo conserva los artefactos en .lab\ensayo-* y apaga exclusivamente su motor con Stop.ps1 -AlsoMySql al terminar conforme.

    .\scripts\Ensayo-Aislado.ps1

Los archivos .err.txt y .txt del laboratorio son locales. Revisa y entrega sólo resultados aprobados. Si el ensayo se interrumpe, inspecciona la etapa, evita reutilizar ese datadir y, si corresponde, cierra sólo esa instancia aislada con el modificador CerrarEnsayo de dicho guion.

DDN-TEST-SIGER es un equipo físico temporal de validación. El ensayo con servicios registrados requiere un laboratorio reservado. Los scripts oficiales registran nombres fijos y podrían afectar una instancia existente.

## Pendientes de aceptación

- Completar una prueba con la cuenta propietaria no administrativa y su perfil Windows real bajo la utilidad aprovisionada.
- Revisar expresamente las observaciones de ACL de la instancia, Java y MySQL desde la interfaz de validación. El supervisor deja la constancia vinculada a la ejecución.
- Calificar la rama de servicios registrados en un laboratorio autorizado con cuentas y servicios exclusivamente aislados.
- Observar desconexión RDP, cierre de sesión y reinicio real en un Windows de laboratorio. Las clasificaciones y cortes de estado ya tienen cobertura automatizada.
- Revisar el artefacto y el procedimiento de custodia por un auditor independiente. La aceptación real requiere el GO separado.
