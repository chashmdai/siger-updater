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

## Ensayo Windows/MySQL aislado

Usa las dos entregas oficiales desde C:\sigera\release, un binario MySQL 8.4 en D:\Herramientas\mysql-8.4 y puertos propios 3446/19446. El harness coteja las huellas, extrae ambas entregas en su laboratorio y crea un datadir desechable. El flujo ejecuta los scripts oficiales y el adaptador de lectura. El ensayo conserva los artefactos en .lab\ensayo-* y apaga exclusivamente su motor con Stop.ps1 -AlsoMySql al terminar conforme.

    .\scripts\Ensayo-Aislado.ps1

Los archivos .err.txt y .txt del laboratorio son locales. Revisa y entrega sólo resultados aprobados. Si el ensayo se interrumpe, inspecciona la etapa, evita reutilizar ese datadir y, si corresponde, cierra sólo esa instancia aislada con el modificador CerrarEnsayo de dicho guion.

El host actual carece de virtualización anidada disponible. El ensayo con servicios registrados debe usar otra VM reservada. Los scripts oficiales registran nombres fijos, de modo que probarlos en un host compartido puede afectar una instancia existente.

## Pendientes de aceptación

- Completar una prueba con la cuenta propietaria no administrativa y su perfil Windows real bajo la utilidad aprovisionada.
- Resolver la ACL de los binarios del MySQL configurado en validación. La comprobación de sólo lectura rechazó mysqld.exe por una ACE de escritura para usuarios autenticados.
- Calificar la rama de servicios registrados en un laboratorio autorizado con cuentas y servicios exclusivamente aislados.
- Observar desconexión RDP, cierre de sesión y reinicio real en un Windows de laboratorio. Las clasificaciones y cortes de estado ya tienen cobertura automatizada.
- Revisar el artefacto y el procedimiento de custodia por un auditor independiente. La aceptación real requiere el GO separado.
