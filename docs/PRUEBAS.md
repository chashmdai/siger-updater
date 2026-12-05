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

## Contrato con SIGER (1.0.7)

tests\test_contrato_siger.py contiene 38 casos. Construye entregas sintéticas con el formato oficial y una instancia en disco con ACL reales. Un SIGER simulado reproduce los efectos de Stop, Backup, Restore-Check, Update (copia de la entrega a `releases\update-<tag>` y de sus scripts sin borrar, cambio del JAR activo) y Start. Las comprobaciones del actualizador se ejecutan sin simular: ACL, huellas, descriptor, diario oficial, originales y salud. Cubre el caso UV-0.9.2 (6 scripts modificados y 2 nuevos), scripts alterados, ausentes y sobrantes, las anclas de SHA256SUMS.txt, la sonda instalada y la de la candidata, N → N+1 en todas las etapas con scripts agregados, modificados o eliminados, las rupturas de contrato, Flyway (también Probe.ps1 real con funciones oficiales simuladas), el mensaje de Start.ps1, los valores explícitos y la prueba guardián.

Resultado del 2026-12-04 desde Windows PowerShell elevada: 183 aprobadas y 1 omitida (184 casos; la omitida es la prueba del binario, que se ejecuta con SIGER_UPDATER_DIST). La base 1.0.6 tenía 146 casos; ninguno se eliminó ni se relajó.

### Rojo antes de verde

Cada prueba nueva se ejecutó primero sobre 0cffcc0 (1.0.6), en un worktree aislado: 32 de 38 fallan.

| Prueba | Falla en 0cffcc0 | Clase |
|---|---|---|
| Caso UV-0.9.2: lo instalado igual a la entrega activa pasa inspección y verificación | «Un script instalado difiere de la entrega» | Rojo válido |
| Sobrante registrado sin bloquear | «Un script instalado difiere de la entrega» | Rojo válido |
| Anclas de SHA256SUMS.txt: sin el archivo, línea del JAR distinta, línea del manifiesto distinta (3) | No bloquea | Rojo válido |
| Candidata con otra sonda no bloquea antes de la promoción | «Un script instalado difiere de la entrega» (la base compara con la candidata) | Rojo válido |
| N → N+1 en todas las etapas: agregados, modificados, eliminados y UV-0.9.2 (4) | «Un script instalado difiere» o «El conjunto de scripts instalados difiere» | Rojo válido |
| Tras la promoción, lo instalado coincide con la entrega activa nueva | «Un script instalado difiere de la entrega» | Rojo válido |
| Falta Update.ps1 en la entrega | No bloquea | Rojo válido |
| Estado sin las migraciones de Flyway | No bloquea | Rojo válido |
| Flyway exacto tras Update.ps1 y ninguna migración antes | No bloquea (2) | Rojo válido |
| check_flyway (9 casos) | La función no existe | Rojo válido |
| Probe.ps1 informa las migraciones posteriores | NamedParameterNotFound (-SinceSchema) | Rojo válido |
| Mensaje de Start.ps1 de cualquier versión | No se registra | Rojo válido |
| check_journal sin candidata explícita | Usa los valores de A07 y bloquea por otra razón | Rojo válido |
| Funciones sin valores por defecto | trusted_zip y demás tienen `release=A07` | Rojo válido |
| Prueba guardián | Señala powershell.py, Probe.ps1, files.py, contracts.py, Ensayo-Aislado.ps1 y Render-UI.py | Rojo válido |
| Script alterado frente a la entrega activa bloquea | La base también bloquea, con otro mensaje | Comportamiento existente (decisión 4 del GO) |
| Script de la entrega activa ausente bloquea | La base también bloquea, con otro mensaje | Comportamiento existente |
| Sonda instalada alterada bloquea | La base también bloquea; la prueba usa active_release, que no existe | Comportamiento existente |

Pasan en la base y se declaran: el caso positivo de las anclas, el manifiesto sin schema, estado o salud sin sus campos (healthSchema y running), el diario oficial en otra fase y la autocomprobación de la prueba guardián. Son comportamiento existente que las pruebas fijan para N → N+1.

### Desvíos declarados

Ajustes de firma por decisiones del GO, sin borrar ni relajar afirmaciones y sin bajar el número de pruebas: test_files_runtime y test_contracts pasan la entrega y la candidata explícitas (D5) y `since` en check_status; test_catalog acredita la sonda contra un único hash de la entrega activa (D3), pasa `since` a `_status` y construye su entrega sintética con los scripts del contrato; test_supervisor sustituye la referencia de identidad de la instancia real. En el archivo nuevo, cuatro pruebas de ruptura usan una candidata con los mismos scripts para aislar la comprobación que miden.

### Mutaciones

Parche de una línea con `git apply`, una sola prueba y restauración con `git checkout -- siger_updater/operations.py` y `git diff --exit-code` (código 0 en ambas):

| Mutación | Prueba | Resultado |
|---|---|---|
| M1: comparar lo instalado con la candidata (`installed_scripts(self.root, verify_release(...)[1], ...)`) | Caso UV-0.9.2 | Falla: «scripts/Build.ps1 instalado difiere» |
| M2: omitir la comparación de huella de un script del inventario activo | Script alterado | Falla: no bloquea |

### Verificación previa contra la instancia real

De solo lectura, el 2026-12-04, en D:\sigervalidacion con el catálogo protegido: la entrega activa trae SHA256SUMS.txt anclado al JAR acreditado y a su manifiesto; 44 scripts de su inventario, 0 alterados, 0 ausentes y 0 sobrantes; la sonda instalada coincide con la de la entrega activa. B10 se preparó y verificó en una carpeta del laboratorio con los scripts del contrato: 576 archivos, 46 scripts, 6 modificados, 2 nuevos y ninguno retirado.

## Supervisor congelado

tests\test_frozen_supervisor.py reproduce el fallo de 1.0.2. Tras cargar el lanzador, bloquea toda importación que no provenga de una sentencia import, como ocurre en el ejecutable de PyInstaller, y recorre la ruta nativa de preparar. Sin la corrección falla con «Módulo ausente: win32timezone». Para comprobar una distribución construida:

    $env:SIGER_UPDATER_DIST = 'D:\ruta\SIGER Updater'
    .venv\Scripts\python.exe -m pytest -q --basetemp .lab\pytest-congelado tests\test_frozen_supervisor.py
    & "$env:SIGER_UPDATER_DIST\SIGER Updater.exe" --comprobar-supervisor D:\siger-updater\.lab\comprobacion-nueva

La carpeta indicada no debe existir. Al terminar contiene el diario de comprobación, la constancia respuesta-*.json y resultado.json. Build.ps1 ejecuta la misma comprobación y detiene la entrega si falla.

## Modalidad de servicios

El laboratorio de servicios usa una cuenta local temporal sin privilegios como propietaria. Esa cuenta inicializa la instancia con Init-Server.ps1 y un administrador registra SIGER y SIGERMySQL con Install-Service.ps1. Con la misma cuenta se ejecutan Start.ps1 y la cadena completa a través del adaptador, validada con check_status, check_backup, check_restore, check_journal y check_originals. Requiere un equipo sin servicios SIGER registrados. Al terminar se detiene con Stop.ps1 -AlsoMySql, se retira con Uninstall-Service.ps1 y se eliminan el derecho de inicio como servicio, la cuenta y su perfil. La ejecución del 2026-12-01 está en .lab\servicios-bfbe07ec.

## Ensayo Windows/MySQL aislado

Usa dos entregas oficiales indicadas por su registro (la base A07 o el catálogo protegido) desde C:\sigera\release, un binario MySQL 8.4 en D:\Herramientas\mysql-8.4 y puertos propios 3446/19446. El harness toma del catálogo el nombre, el tamaño, la huella, la versión y el esquema; coteja los ZIP, extrae ambas entregas en su laboratorio y crea un datadir desechable. Inicializa la base con su propio Init-Server.ps1 y, como el actualizador, usa los scripts de la candidata en cada etapa. Comprueba con el código del actualizador (active_release e installed_scripts) los scripts instalados antes y después de la promoción, y exige exactamente las migraciones de Flyway entre ambos esquemas. Si la candidata trae la regla de respaldo vigente de SIGER 0.9.2, comprueba además que Update.ps1 rechaza antes de Flyway un respaldo sin ensayo y uno vencido, sin tocar el diario ni el descriptor. El ensayo conserva los artefactos en .lab\ensayo-* y apaga exclusivamente su motor con Stop.ps1 -AlsoMySql al terminar conforme.

    .\scripts\Ensayo-Aislado.ps1 -Base A07 -Candidata B10

Los archivos .err.txt y .txt del laboratorio son locales. Revisa y entrega sólo resultados aprobados. Si el ensayo se interrumpe, inspecciona la etapa, evita reutilizar ese datadir y, si corresponde, cierra sólo esa instancia aislada con el modificador CerrarEnsayo de dicho guion (`-CerrarEnsayo ensayo-<id>`).

DDN-TEST-SIGER es un equipo físico temporal de validación. El ensayo con servicios registrados requiere un laboratorio reservado. Los scripts oficiales registran nombres fijos y podrían afectar una instancia existente.

## Pendientes de aceptación

- Completar una prueba con la cuenta propietaria no administrativa y su perfil Windows real bajo la utilidad aprovisionada.
- Revisar expresamente las observaciones de ACL de la instancia, Java y MySQL desde la interfaz de validación. El supervisor deja la constancia vinculada a la ejecución.
- Calificar la rama de servicios registrados en un laboratorio autorizado con cuentas y servicios exclusivamente aislados.
- Observar desconexión RDP, cierre de sesión y reinicio real en un Windows de laboratorio. Las clasificaciones y cortes de estado ya tienen cobertura automatizada.
- Revisar el artefacto y el procedimiento de custodia por un auditor independiente. La aceptación real requiere el GO separado.
