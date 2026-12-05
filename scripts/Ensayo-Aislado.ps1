[CmdletBinding()]
param(
    # Registros de entrega: la base instalada y la candidata. Por ejemplo, -Base <registro N> -Candidata <registro N+1>.
    [ValidatePattern('^[A-Za-z0-9][A-Za-z0-9 ._/-]{1,79}$')][string]$Base,
    [ValidatePattern('^[A-Za-z0-9][A-Za-z0-9 ._/-]{1,79}$')][string]$Candidata,
    [switch]$SoloPreparar,
    [ValidatePattern('^ensayo-[a-f0-9]{10}$')][string]$CerrarEnsayo
)
# Ensayo aislado N -> N+1 con los scripts oficiales de SIGER y los adaptadores del actualizador. Las dos entregas se
# toman por su registro (la base A07 incorporada o el catalogo protegido): nombre, huella, version y esquema no se
# escriben aqui. Como el actualizador, cada etapa usa los scripts de la candidata verificada.
$ErrorActionPreference='Stop'
$project=(Resolve-Path (Join-Path $PSScriptRoot '..')).Path
if($project -ine 'D:\siger-updater' -or $env:COMPUTERNAME -ne 'DDN-TEST-SIGER'){throw 'Equipo o proyecto fuera del laboratorio autorizado.'}
$id=if($CerrarEnsayo){$CerrarEnsayo}else{'ensayo-'+[Guid]::NewGuid().ToString('N').Substring(0,10)}
$lab=Join-Path $project ".lab\$id"
$root=Join-Path $lab 'instancia'
$src='C:\sigera\release'
$mysql='D:\Herramientas\mysql-8.4'
$ps51="$env:SystemRoot\System32\WindowsPowerShell\v1.0\powershell.exe"
$ps7=Join-Path $project '.tools\PowerShell7\pwsh.exe'
$python=Join-Path $project '.venv\Scripts\python.exe'
New-Item -ItemType Directory -Path "$lab\tmp","$lab\entregas","$lab\evidencia" -Force | Out-Null
$env:TEMP="$lab\tmp"
$env:TMP=$env:TEMP
$env:POWERSHELL_UPDATECHECK='Off'
$env:POWERSHELL_TELEMETRY_OPTOUT='1'
$env:PSModuleAnalysisCachePath="$lab\tmp\ModuleAnalysisCache"
function Start-Lab([string]$Exe,[string]$Script,[string]$Log,[string[]]$Arguments){
    $command=@('-NoLogo','-NoProfile','-NonInteractive','-ExecutionPolicy','Bypass','-File',$Script)+$Arguments
    $command=($command | ForEach-Object {'"'+$_+'"'}) -join ' '
    $modules=Join-Path (Split-Path $Exe -Parent) 'Modules'
    $env:PSModulePath=if($Exe -eq $ps7){$modules+[IO.Path]::PathSeparator+(Join-Path (Split-Path $ps51 -Parent) 'Modules')}else{$modules}
    $env:PSModuleAnalysisCachePath=Join-Path $env:TEMP ((Split-Path $Exe -Leaf)+'.module-cache')
    $process=Start-Process -FilePath $Exe -ArgumentList $command -WindowStyle Hidden -PassThru -WorkingDirectory $lab -RedirectStandardOutput "$lab\evidencia\$Log.txt" -RedirectStandardError "$lab\evidencia\$Log.err.txt"
    # Sin retener el handle, ExitCode puede quedar vacio al terminar el proceso y se confundiria con una falla.
    $null=$process.Handle
    $process.WaitForExit()
    if($null -eq $process.ExitCode){throw "Sin codigo de salida de $Log. Laboratorio conservado en $lab."}
    return $process.ExitCode
}
function Run([string]$Exe,[string]$Script,[string]$Log,[string[]]$Arguments){
    $exit=Start-Lab $Exe $Script $Log $Arguments
    if($exit -ne 0){throw "Fallo de $Log (codigo $exit). Laboratorio conservado en $lab."}
}
function Invoke-Updater([string]$Log,[string]$Code,[string[]]$Arguments){
    # Codigo del actualizador sobre el laboratorio. La ultima linea es un objeto JSON.
    $previous=$ErrorActionPreference
    $ErrorActionPreference='Continue'
    try {
        $output=@($Code | & $python - $project @Arguments 2>&1 | ForEach-Object {[string]$_})
        $exit=$LASTEXITCODE
    } finally {$ErrorActionPreference=$previous}
    $output | Set-Content -LiteralPath "$lab\evidencia\$Log.txt" -Encoding UTF8
    if($exit -ne 0){throw "Fallo de $Log. Laboratorio conservado en $lab."}
    return ($output[-1] | ConvertFrom-Json)
}
function Read-Facts([string]$Log){
    $prefix='SIGER_UPDATER_FACTS:'
    $line=Get-Content -LiteralPath "$lab\evidencia\$Log.txt" | Where-Object { $_.StartsWith($prefix) }
    return ($line.Substring($prefix.Length) | ConvertFrom-Json)
}
$releasesCode=@'
import json, sys
sys.path.insert(0, sys.argv[1])
from dataclasses import asdict
from siger_updater.catalog import trusted
releases, _ = trusted()
result = {}
for key, record in (("base", sys.argv[2]), ("candidata", sys.argv[3])):
    release = next((item for item in releases if item.record == record), None)
    if release is None:
        raise SystemExit("Entrega no acreditada: " + record)
    result[key] = asdict(release)
print(json.dumps(result))
'@
$scriptsCode=@'
import json, sys
from pathlib import Path
sys.path.insert(0, sys.argv[1])
from siger_updater.catalog import known_jars, trusted
from siger_updater.files import read_json
from siger_updater.operations import active_release, installed_scripts
from siger_updater.runtime import OPERATING_SYSTEM
root = Path(sys.argv[2])
descriptor = read_json(root / "config" / "instance.json")
writer = OPERATING_SYSTEM | {descriptor["ownerSid"]}
observed = []
report = lambda path, sid, mask, flags: observed.append(sid)
folder, inventory = active_release(root, descriptor, known_jars(trusted()[0]), writer, report)
extras = installed_scripts(root, inventory, writer, report)
print(json.dumps({"activa": folder.name, "scripts": sum(key.startswith("scripts/") for key in inventory),
                  "sobrantes": extras, "observacionesAcl": len(observed)}))
'@
if($CerrarEnsayo){
    if(-not(Test-Path -LiteralPath "$root\config\initialized.marker")){throw 'No se encontro la instancia aislada.'}
    Run $ps51 "$root\scripts\Stop.ps1" 'cierre-manual-laboratorio' @('-Root',$root,'-AlsoMySql')
    Write-Host "Se detuvo el laboratorio $lab"
    return
}
if(-not $Base -or -not $Candidata){throw 'Indica -Base y -Candidata con sus registros de entrega.'}
$catalog=Invoke-Updater '00-entregas' $releasesCode @($Base,$Candidata)
$folders=@{}
foreach($key in @('base','candidata')){
    $item=$catalog.$key
    $zip=Join-Path $src $item.zip_name
    if((Get-Item -LiteralPath $zip).Length -ne $item.zip_size -or (Get-FileHash -LiteralPath $zip).Hash -ine $item.zip_hash){
        throw "Paquete de laboratorio no autentico: $($item.record)."
    }
    Expand-Archive -LiteralPath $zip -DestinationPath "$lab\entregas"
    $folders[$key]=Join-Path "$lab\entregas" ($item.zip_name -replace '\.zip$','')
}
$n=$catalog.base
$next=$catalog.candidata
$baseDir=$folders.base
$candidateDir=$folders.candidata
$official="$candidateDir\scripts"
$sinceSchema=[string]$n.schema
$expectedFlyway=(($n.schema+1)..$next.schema | ForEach-Object {[string]$_}) -join ','
$probe=Join-Path $project 'siger_updater\data\Probe.ps1'
$wrapper=Join-Path $project 'siger_updater\data\Run-Official.ps1'
. (Join-Path $baseDir 'scripts\Common.ps1')
$clientRoot=Join-Path $lab 'custodia'
Private-Directory $clientRoot
New-Item -ItemType Directory -Path "$clientRoot\tmp","$clientRoot\mysql\data" | Out-Null
$backup=Join-Path $lab 'respaldo'
$restore=Join-Path $lab 'restauracion'
$passed=$false
try {
    Run $ps51 "$baseDir\scripts\Init-Server.ps1" '01-inicializar' @('-Root',$root,'-Release',$baseDir,'-MySqlHome',$mysql,'-MySqlPort','3446','-WebPort','19446','-Mode','Pruebas')
    Run $ps51 $wrapper '02-arranque-previo' @('-Root',$root,'-Official',"$baseDir\scripts",'-ClientRoot',$clientRoot,'-Operation','Start')
    Run $ps51 $probe '03-sonda-previa' @('-Root',$root,'-Official',$official,'-ClientRoot',$clientRoot,'-SinceSchema',$sinceSchema)
    $start=Read-Facts '03-sonda-previa'
    if($start.manifestVersion -cne $n.version -or $start.dbSchema -ne $n.schema -or @($start.flywayApplied).Count -ne 0){throw 'La instancia base no corresponde a su entrega.'}
    $before=Invoke-Updater '03b-scripts-previos' $scriptsCode @($root)
    if($before.activa -notlike 'initial-*' -or @($before.sobrantes).Count -ne 0){throw 'Los scripts instalados no corresponden a la entrega activa.'}
    if($SoloPreparar){return}
    Run $ps51 $wrapper '04-detener' @('-Root',$root,'-Official',$official,'-ClientRoot',$clientRoot,'-Operation','Stop')
    Run $ps51 $wrapper '05-respaldo' @('-Root',$root,'-Official',$official,'-ClientRoot',$clientRoot,'-Operation','Backup','-Destination',$backup)
    Run $ps51 $probe '06-confirmar-respaldo' @('-Root',$root,'-Official',$official,'-Operation','Backup','-BackupDirectory',$backup)
    # Rechazo previo a Flyway (CONTRATO-SIGER.md): sin constancia de Restore-Check, o con un respaldo de mas de 24 h,
    # Update.ps1 de la candidata se detiene sin escribir el diario ni el descriptor. Solo si la candidata trae la regla.
    $rejection='no aplica'
    if(Select-String -LiteralPath "$official\Common.ps1" -Pattern '^function Assert-SigerBackupReady' -Quiet){
        $descriptorHash=(Get-FileHash -LiteralPath "$root\config\instance.json").Hash
        $releaseCount=@(Get-ChildItem -LiteralPath "$root\releases" -Directory).Count
        if((Start-Lab $ps51 $wrapper '07a-actualizar-sin-ensayo' @('-Root',$root,'-Official',$official,'-ClientRoot',$clientRoot,'-Operation','Update','-Release',$candidateDir,'-BackupDirectory',$backup)) -eq 0){throw 'Update.ps1 acepto un respaldo sin ensayo.'}
        if((Test-Path -LiteralPath "$root\config\update-state.json") -or (Get-FileHash -LiteralPath "$root\config\instance.json").Hash -ne $descriptorHash -or
            @(Get-ChildItem -LiteralPath "$root\releases" -Directory).Count -ne $releaseCount){throw 'El rechazo previo modifico la instancia.'}
        $aged=& {
            . (Join-Path $official 'Common.ps1')
            try {Assert-SigerBackupReady (Read-Settings $root) $backup 24 ([DateTimeOffset]::UtcNow.AddHours(25));'aceptado'} catch {$_.Exception.Message}
        }
        if($aged -notlike '*antiguedad del respaldo supera 24 horas*'){throw 'La regla de antiguedad del respaldo no rechazo el respaldo vencido.'}
        $rejection='sin ensayo y respaldo vencido rechazados antes de Flyway; diario y descriptor intactos'
    }
    Run $ps7 $wrapper '07-restaurar' @('-Root',$root,'-Official',$official,'-ClientRoot',$clientRoot,'-Operation','Restore-Check','-BackupDirectory',$backup,'-Destination',$restore)
    $result=Get-Content -Raw -LiteralPath "$restore\restore-result.json" | ConvertFrom-Json
    if($result.completed -ne $true -or $result.sourceBackup -ine $backup){throw 'Constancia del ensayo no conforme.'}
    Run $ps51 $wrapper '08-actualizar' @('-Root',$root,'-Official',$official,'-ClientRoot',$clientRoot,'-Operation','Update','-Release',$candidateDir,'-BackupDirectory',$backup)
    $journal=Get-Content -Raw -LiteralPath "$root\config\update-state.json" | ConvertFrom-Json
    if($journal.phase -cne 'PENDING_START' -or $journal.candidateVersion -cne $next.version -or $journal.candidateSha256 -ine $next.jar_hash){throw 'La migracion no quedo pendiente de arranque.'}
    $after=Invoke-Updater '08b-scripts-promovidos' $scriptsCode @($root)
    if($after.activa -notlike 'update-*' -or @($after.sobrantes).Count -ne 0){throw 'Los scripts instalados no corresponden a la entrega promovida.'}
    Run $ps51 $wrapper '09-arranque-final' @('-Root',$root,'-Official',$official,'-ClientRoot',$clientRoot,'-Operation','Start')
    Run $ps51 $probe '10-sonda-final' @('-Root',$root,'-Official',$official,'-ClientRoot',$clientRoot,'-RestoreSchema',$result.schema,'-SinceSchema',$sinceSchema)
    $end=Read-Facts '10-sonda-final'
    if($end.health -cne 'UP' -or $end.healthVersion -cne $next.version -or $end.healthSchema -ne $next.schema -or
        $end.dbSchema -ne $next.schema -or $end.manifestVersion -cne $next.version -or $end.jarHash -ine $next.jar_hash -or
        -not $end.jarMatches -or $end.journal -cne 'COMPLETE' -or $end.flywayFailed -ne 0 -or $end.mode -cne 'Proceso' -or
        (@($end.flywayApplied) -join ',') -ne $expectedFlyway -or ($end.originals -join ',') -ne '0,0,0,0'){throw 'Evidencia final no conforme.'}
    $passed=$true
    if(@(Get-ChildItem -LiteralPath "$clientRoot\tmp","$root\tmp" -Filter 'client-*.cnf' -File).Count){throw 'Temporales de MySQL sin eliminar.'}
    [pscustomobject]@{lab=$lab;base="$($n.record) $($n.version)/$($n.schema)";candidata="$($next.record) $($next.version)/$($next.schema)";
        scriptsPrevios=[pscustomobject]@{activa=$before.activa;scripts=$before.scripts;sobrantes=@($before.sobrantes).Count};
        scriptsPromovidos=[pscustomobject]@{activa=$after.activa;scripts=$after.scripts;sobrantes=@($after.sobrantes).Count};
        rechazoPrevio=$rejection;restauracion=$result.completed;esquemaRestaurado=$result.schema;documentos=$result.documentsVerified;
        version=$end.healthVersion;esquema=$end.dbSchema;flyway=(@($end.flywayApplied) -join ',');estado=$end.health;fase=$end.journal;
        mysql=$end.mysqlVersion;modo=$end.mode}|ConvertTo-Json -Depth 4
} finally {
    if($passed){Run $ps51 "$root\scripts\Stop.ps1" '11-cierre-laboratorio' @('-Root',$root,'-AlsoMySql')}
    Write-Host "Evidencia de laboratorio en $lab"
}
