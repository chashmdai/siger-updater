# Contrato del actualizador con SIGER

Este documento reúne todo lo que SIGER Updater exige de SIGER. Desde la versión 1.0.7, una entrega nueva de SIGER no
necesita una versión nueva del actualizador si respeta estas cláusulas: puede agregar, cambiar o eliminar scripts y
subir la versión y el esquema. Solo un cambio de alguna cláusula exige una versión nueva del actualizador.

Los datos propios de cada versión (ZIP, huellas, versión, esquema y sonda) viven en el catálogo protegido y en la
base incorporada (A07 y BASE_JARS de `siger_updater/contracts.py`). La prueba guardián
(`tests/test_contrato_siger.py`) impide escribirlos en otro lugar del código.

**Dueños.** *SIGER* es el repositorio chashmdai/siger-a (referencias a la etiqueta v0.9.2). *Actualizador* es este
repositorio (referencias a 1.0.7). Las referencias apuntan a la línea donde se produce o se exige cada dato.

## Principio de acreditación (D1)

| Objeto | Se acredita contra | Actualizador |
|---|---|---|
| Candidata (ZIP, inventario, JAR, manifiesto y sonda) | Su registro en el catálogo o la base A07 | `files.py:206` (stage_zip), `files.py:183` (inspect_release) |
| JAR activo | Huellas conocidas: BASE_JARS y entregas acreditadas | `operations.py:89` (active_release), `catalog.py:73` |
| Scripts instalados y sonda de identidad instalada | Inventario `SHA256SUMS.txt` de la entrega activa | `operations.py:115` (installed_scripts), `operations.py:191` (probe_identity) |

Nunca se cruzan: lo instalado no se compara con la candidata, y la candidata no se compara con lo instalado.

## 1. Formato de la entrega

| Exigencia | Dueño | Actualizador | SIGER v0.9.2 |
|---|---|---|---|
| Nombre `SIGER-AAAAMMDD-HHMMSS.zip` | SIGER | `contracts.py:53` | `scripts/Build.ps1:89,106` |
| Una raíz con el nombre del ZIP sin extensión; rutas sin alias, enlaces ni colisiones | SIGER | `files.py:104` (_index) | `scripts/Build.ps1:89-106` |
| `SHA256SUMS.txt` con una línea `<sha256>  <ruta>` por cada archivo, sin él mismo | SIGER | `files.py:143` (parse_sums), `files.py:168` | `scripts/Build.ps1:104` |
| `manifest.json` con `version` (x.y.z), `schema` (entero), `jarSha256` igual a la línea de `app/siger-a.jar` y `automatedTestsExecuted=true` | SIGER | `files.py:198`, `files.py:227` | `scripts/Build.ps1:101` |
| `app/siger-a.jar` | SIGER | `files.py:162` (require_contract) | `scripts/Build.ps1:90` |
| Scripts del contrato en `scripts/`: Stop, Backup, Restore-Check, Update, Start, Estado, Environment, Common y Test-ServiceIdentity | SIGER | `contracts.py:56-58`, `files.py:162` (al registrar y al preparar) | `scripts/Build.ps1:92` |
| Versión posterior a la instalada y esquema igual o mayor | Ambos | `catalog.py:64` (require_upgrade) | `scripts/Update.ps1:7` |
| Límites: hasta 20.000 archivos, 2.000 MB comprimido y 350 MB expandido | Actualizador | `contracts.py` (check_release), `files.py:14-15` | — |

## 2. Scripts que el actualizador invoca

Todos se ejecutan **desde la candidata preparada y verificada** (`operations.py:391-414`), con `-Root` de la
instancia, a través de `siger_updater/data/Run-Official.ps1:6-22`. Por eso los scripts de N+1 deben poder operar
una instancia N.

| Script | Parámetros | Motor | Actualizador | SIGER v0.9.2 |
|---|---|---|---|---|
| Stop.ps1 | `-Root` | PowerShell 5.1 | `operations.py:391` | `scripts/Stop.ps1:2` |
| Backup.ps1 | `-Root -Destination` | PowerShell 5.1 | `operations.py:395`, `Run-Official.ps1:18` | `scripts/Backup.ps1:2` |
| Restore-Check.ps1 | `-Root -BackupDirectory -Destination` | PowerShell 7 | `operations.py:402`, `Run-Official.ps1:19` | `scripts/Restore-Check.ps1:2` |
| Update.ps1 | `-Root -Release -BackupDirectory` | PowerShell 5.1 | `operations.py:411`, `Run-Official.ps1:20` | `scripts/Update.ps1:2` |
| Start.ps1 | `-Root` | PowerShell 5.1 | `operations.py:414` | `scripts/Start.ps1:2` |
| Estado.ps1 | `-Root` (desde Probe.ps1) | PowerShell 5.1 | `data/Probe.ps1:63` | `scripts/Estado.ps1:3` |
| Environment.ps1 | Se carga con punto (carga Common.ps1 y Hash.ps1) | PowerShell 5.1 | `data/Probe.ps1:16` | `scripts/Environment.ps1:2`, `scripts/Common.ps1:1` |
| Test-ServiceIdentity.ps1 (instalado) | `-Root` | PowerShell 5.1 | `operations.py:191` | `scripts/Test-ServiceIdentity.ps1:2` |

### Funciones que usa Probe.ps1

| Función | Actualizador | SIGER v0.9.2 |
|---|---|---|
| Read-Settings | `data/Probe.ps1:18` | `scripts/Common.ps1:11` |
| Assert-InstanceOwner | `data/Probe.ps1:19` | `scripts/Common.ps1:257` |
| Test-SigerBackup | `data/Probe.ps1:21` | `scripts/Common.ps1:182` |
| Require-Java25 | `data/Probe.ps1:23` | `scripts/Common.ps1:68` |
| Get-InstanceMode, Get-InstancePurpose | `data/Probe.ps1:24-25` | `scripts/Environment.ps1:48,61` |
| Get-FormularioPullConfig, Get-GraphMailConfig | `data/Probe.ps1:26-27` | `scripts/Environment.ps1:148,198` |
| Get-SigerServices | `data/Probe.ps1:30` | `scripts/Common.ps1:236` |
| ConvertTo-ServiceAccountName, Resolve-AccountSid | `data/Probe.ps1:40-41` | `scripts/Common.ps1:99,317` |
| Get-ServiceProcessFacts | `data/Probe.ps1:48` | `scripts/Common.ps1:106` |
| Get-SigerFileHash | `data/Probe.ps1:53` | `scripts/Hash.ps1:2` |
| App-Running | `data/Probe.ps1:62` | `scripts/Common.ps1:133` |
| MySql-ClientFile (con alias privado), Require-OwnMySql | `data/Probe.ps1:71-72`, `data/PrivateClient.ps1:3-12` | `scripts/Common.ps1:51,161` |
| Invoke-SigerSql | `data/Probe.ps1:73-86` | `scripts/Common.ps1:152` |
| Remove-SecretFile | `data/Probe.ps1:91` | `scripts/Common.ps1:63` |

Un cambio de nombre o de parámetros de estas funciones rompe el contrato.

### Mensajes de consola

Solo se registra la parte reconocida de cada línea (`powershell.py:21-28`). Ningún patrón fija versión ni esquema
(D4). Un mensaje ausente no bloquea: la línea se cuenta como fuera del catálogo.

| Script | Patrón | SIGER v0.9.2 |
|---|---|---|
| Backup.ps1 | `Respaldo coherente e integridad verificada.` | `scripts/Backup.ps1:27` |
| Restore-Check.ps1 | `Restauracion comprobada en` | `scripts/Restore-Check.ps1:56` |
| Update.ps1 | `Candidata migrada y seleccionada.` | `scripts/Update.ps1:47` |
| Start.ps1 | `SIGER <x.y.z> disponible; esquema <n>.` (sin el resto de la línea, que incluye el puerto local) | `scripts/Start.ps1:54` |

El aviso de Stop.ps1 «No termino en el plazo; se detiene el proceso» **sí controla el flujo**: bloquea porque la
parada no fue ordenada (`powershell.py:181`, SIGER `scripts/Stop.ps1:18`). Los diagnósticos de `powershell.py:36`
traducen textos de Backup, Restore-Check, Migrate y Start sin bloquear por sí mismos.

## 3. Salidas que el actualizador lee

| Salida | Campos exigidos | Actualizador | SIGER v0.9.2 |
|---|---|---|---|
| `backup.json` | `namespace=SIGER-A-2026`, `complete=true`, `sourceRoot`, `database`, `jarSha256` del JAR activo y `manifestSha256` | `contracts.py:174` | `scripts/Backup.ps1:25` |
| `restore-result.json` | `namespace=SIGER-A-RESTORE-CHECK`, `completed=true`, `sourceBackup`, `sourceJarSha256`, `schema` (`siger_a_restore_<14 dígitos>_<6 hex>`) y `documentsVerified` | `contracts.py:163` | `scripts/Restore-Check.ps1:52` |
| `config/update-state.json` | `phase` (PENDING_START tras Update; COMPLETE tras Start), `backup`, `previousJar`, `previousSha256`, `candidateJar`, `candidateSha256` y `candidateVersion` | `contracts.py:182`, `operations.py:273` | `scripts/Update.ps1:37-46`, `scripts/Start.ps1:53` |
| `config/instance-<tag>.previous.json` | Copia del descriptor anterior | `operations.py:284` | `scripts/Update.ps1:36` |
| Estado.ps1 | Objeto con `Root`, `AppRunning`, `JarSha256Matches`, `Service`; si hay salud: `Health`, `Version`, `Migration`, `Formulario`, `Correo`; si hay diario: `Update` | `data/Probe.ps1:63-66,111-115` | `scripts/Estado.ps1:6-9` |
| Salud HTTPS | `Health=UP`, versión y esquema iguales a la entrega activa | `contracts.py:141` (check_status) | `scripts/Estado.ps1:8` |
| Flyway (`flyway_schema_history`) | Última versión exitosa igual al esquema del manifiesto; ninguna fallida; **versiones enteras consecutivas**: antes de Update.ps1 ninguna posterior al esquema de partida y después exactamente V(partida+1) … V(destino) | `data/Probe.ps1:74-90`, `contracts.py:130` (check_flyway) | AGENTS.md:15 («la siguiente `Vn__`») |
| Sonda de identidad | Una línea JSON: `sid`, `account`, `administrator=false`, `instanceOwner=true`, `dpapi=true`, `clixmlTotal = clixmlDecrypted > 0`, `defender` | `contracts.py:115` | `scripts/Test-ServiceIdentity.ps1:43-44` |
| Originales | Conteo en vivo y restaurado de `communication_original` | `data/Probe.ps1:77-81`, `contracts.py:196` | Esquema de la base |

## 4. Disposición de la instancia

| Exigencia | Actualizador | SIGER v0.9.2 |
|---|---|---|
| `config/instance.json` con `namespace=SIGER-A-2026`, `root`, `ownerSid` (cuenta propietaria), `purpose`, `mode=INSTITUCIONAL`, `database` (`siger_a_*`), puertos locales, `activeJar`, `jarSha256`, `javaHome` (bajo `releases\`) y `mysqlHome` | `operations.py:146-160` | `scripts/Init-Server.ps1:67` |
| Carpetas `config`, `data`, `data\documents`, `logs`, `tmp`, `run`, `mysql`, `mysql\data` y `releases`, con las ACL de la instancia | `operations.py:134-139` | `scripts/Init-Server.ps1` |
| Entrega activa: `releases\<carpeta>\app\siger-a.jar`, con `manifest.json` y `SHA256SUMS.txt` en `<carpeta>`. La carpeta es `initial-<fecha>` (instalación) o `update-<fecha>` (actualización) y contiene la entrega completa | `operations.py:89` (active_release), `operations.py:283` | `scripts/Init-Server.ps1:54-55`, `scripts/Update.ps1:29,35` |
| `SHA256SUMS.txt` de la entrega activa: línea de `app/siger-a.jar` igual al JAR activo acreditado y línea de `manifest.json` igual al archivo (D2) | `operations.py:105-111` | `scripts/Build.ps1:104` |
| `scripts\` instalado: cada script del inventario activo, idéntico. Lo que no figura en el inventario es un **sobrante**: se registra con su SHA-256 (`SCRIPTS_SOBRANTES`) y no bloquea | `operations.py:115-127` | `scripts/Init-Server.ps1:85`, `scripts/Update.ps1:40` (copia sin borrar) |
| Sin escrituras interrumpidas (`*.json.new`), temporales `client-*.cnf` ni `config\piloto-cerrado.json` | `operations.py:140-143` | `scripts/Common.ps1` (Save-InstanceJson) |
| Servicios: si existe `config\service.json`, `service\SigerService.exe` con las ACL de la instancia | `operations.py:177` | `scripts/Install-Service.ps1` |

## 5. Comportamientos de SIGER que el actualizador no replica

- **Copia de scripts sin borrar.** Update.ps1 copia los scripts de la candidata sobre `scripts\` con `-Force` y no
  elimina los que la candidata ya no trae (`scripts/Update.ps1:40`). Tras la promoción, esos quedan como sobrantes
  observados. Además la copia ocurre **antes** de Migrate: si la migración falla, los scripts nuevos conviven con el
  JAR anterior y el actualizador bloquea cualquier ejecución posterior hasta la revisión manual (`MIGRATION_FAILED`).
- **Respaldo vigente.** Desde 0.9.2, Update.ps1 exige un respaldo de 24 horas como máximo y la constancia de
  Restore-Check en `run\restore-evidence\<sha256 de backup.json>.json` (`scripts/Common.ps1:203`). El actualizador no
  copia ese límite. Si Update.ps1 rechaza el respaldo, lo hace antes de escribir el diario oficial y antes de Flyway:
  la instancia queda detenida en la versión anterior, con el descriptor y el diario intactos. Como el actualizador
  registró el límite de migración antes de invocar Update.ps1, la ejecución queda **BLOQUEADA_TRAS_LIMITE** y exige
  revisión manual (U5). El camino de reintento es el de SIGER: un respaldo nuevo, su Restore-Check con el paquete
  candidato y Update.ps1 (DESPLIEGUE_VM.md §8, vía manual). Si el rechazo lo emitió Migrate.ps1 antes de Flyway
  (`MIGRATION_FAILED` y `run\update-backup-rejected.json`), corresponde `Update.ps1 -RetryBackupRejected`
  (`scripts/Update.ps1:17-27`). Para evitarlo, respaldar, ensayar y actualizar en la misma ventana. El ensayo aislado
  comprueba el rechazo y que la instancia queda intacta.

## 6. Riesgos residuales

1. El inventario de la entrega activa se ancla por las líneas del JAR y del manifiesto. Quien pueda escribir en la
   instancia podría alterar a la vez una línea de un script y el script. Es el mismo límite de confianza que protege
   `scripts\`: propietario, SYSTEM y Administradores.
2. Una migración fallida deja los scripts nuevos con el JAR anterior (sección 5) y el actualizador bloquea.
3. Agregar `SHA256SUMS.txt` a la revisión de ACL puede cambiar la huella de las observaciones de una instancia. Solo
   afecta a ejecuciones nuevas; en «arrancar» la carpeta promovida se revisa igual que el JAR y su manifiesto.
4. La regla de versiones de Flyway consecutivas proviene de la práctica de SIGER. Si cambia, el actualizador bloquea
   con un mensaje claro hasta una versión nueva del contrato.

## 7. Cómo verificar una entrega nueva contra este contrato

1. Registrar la entrega en el catálogo (exige los scripts del contrato).
2. Ejecutar el ensayo aislado con la entrega instalada y la nueva:
   `.\scripts\Ensayo-Aislado.ps1 -Base <registro N> -Candidata <registro N+1>`.
3. Ejecutar la suite: `tests\test_contrato_siger.py` cubre N → N+1 con scripts agregados, modificados y eliminados,
   y las rupturas de contrato.
