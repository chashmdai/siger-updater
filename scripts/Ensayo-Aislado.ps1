[CmdletBinding()]
param([switch]$SoloPreparar,[ValidatePattern('^ensayo-[a-f0-9]{10}$')][string]$CerrarEnsayo)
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
New-Item -ItemType Directory -Path "$lab\tmp","$lab\entregas","$lab\evidencia" -Force | Out-Null
$env:TEMP="$lab\tmp"
$env:TMP=$env:TEMP
$env:POWERSHELL_UPDATECHECK='Off'
$env:POWERSHELL_TELEMETRY_OPTOUT='1'
$env:PSModuleAnalysisCachePath="$lab\tmp\ModuleAnalysisCache"
function Run([string]$Exe,[string]$Script,[string]$Log,[string[]]$Arguments){
    $command=@('-NoLogo','-NoProfile','-NonInteractive','-ExecutionPolicy','Bypass','-File',$Script)+$Arguments
    $command=($command | ForEach-Object {'"'+$_+'"'}) -join ' '
    $modules=Join-Path (Split-Path $Exe -Parent) 'Modules'
    $env:PSModulePath=if($Exe -eq $ps7){$modules+[IO.Path]::PathSeparator+(Join-Path (Split-Path $ps51 -Parent) 'Modules')}else{$modules}
    $env:PSModuleAnalysisCachePath=Join-Path $env:TEMP ((Split-Path $Exe -Leaf)+'.module-cache')
    $process=Start-Process -FilePath $Exe -ArgumentList $command -WindowStyle Hidden -PassThru -WorkingDirectory $lab -RedirectStandardOutput "$lab\evidencia\$Log.txt" -RedirectStandardError "$lab\evidencia\$Log.err.txt"
    while(-not $process.HasExited){Start-Sleep -Milliseconds 200}
    if($process.ExitCode -ne 0){throw "Fallo de $Log. Laboratorio conservado en $lab."}
}
if($CerrarEnsayo){
    if(-not(Test-Path -LiteralPath "$root\config\initialized.marker")){throw 'No se encontro la instancia aislada.'}
    Run $ps51 "$root\scripts\Stop.ps1" 'cierre-manual-laboratorio' @('-Root',$root,'-AlsoMySql')
    Write-Host "Se detuvo el laboratorio $lab"
    return
}
foreach($item in @(
    @('SIGER-20261127-122505','c6b2edd1b6e6ab9c94aa6ad8a7ce57e6fb8db0beae47d5580178022d6182805d'),
    @('SIGER-20261201-091441','97c0b0416898e482ac1f6d946ebb4ba2edefe6687312c6055ea35867adf10bc7')
)){
    $zip=Join-Path $src ($item[0]+'.zip')
    if((Get-FileHash -LiteralPath $zip).Hash -ine $item[1]){throw 'Paquete oficial de laboratorio no autentico.'}
    Expand-Archive -LiteralPath $zip -DestinationPath "$lab\entregas"
}
$base=Join-Path "$lab\entregas" 'SIGER-20261127-122505'
$candidate=Join-Path "$lab\entregas" 'SIGER-20261201-091441'
$probe=Join-Path $project 'siger_updater\data\Probe.ps1'
$wrapper=Join-Path $project 'siger_updater\data\Run-Official.ps1'
. (Join-Path $base 'scripts\Common.ps1')
$clientRoot=Join-Path $lab 'custodia'
Private-Directory $clientRoot
New-Item -ItemType Directory -Path "$clientRoot\tmp","$clientRoot\mysql\data" | Out-Null
$backup=Join-Path $lab 'respaldo'
$restore=Join-Path $lab 'restauracion'
$passed=$false
try {
    Run $ps51 "$base\scripts\Init-Server.ps1" '01-inicializar' @('-Root',$root,'-Release',$base,'-MySqlHome',$mysql,'-MySqlPort','3446','-WebPort','19446','-Mode','Pruebas')
    Run $ps51 $wrapper '02-arranque-previo' @('-Root',$root,'-Official',"$base\scripts",'-ClientRoot',$clientRoot,'-Operation','Start')
    Run $ps51 $probe '03-sonda-previa' @('-Root',$root,'-Official',"$base\scripts",'-ClientRoot',$clientRoot)
    if($SoloPreparar){return}
    Run $ps51 $wrapper '04-detener' @('-Root',$root,'-Official',"$base\scripts",'-ClientRoot',$clientRoot,'-Operation','Stop')
    Run $ps51 $wrapper '05-respaldo' @('-Root',$root,'-Official',"$base\scripts",'-ClientRoot',$clientRoot,'-Operation','Backup','-Destination',$backup)
    Run $ps51 $probe '06-confirmar-respaldo' @('-Root',$root,'-Official',"$root\scripts",'-Operation','Backup','-BackupDirectory',$backup)
    Run $ps7 $wrapper '07-restaurar' @('-Root',$root,'-Official',"$candidate\scripts",'-ClientRoot',$clientRoot,'-Operation','Restore-Check','-BackupDirectory',$backup,'-Destination',$restore)
    $result=Get-Content -Raw -LiteralPath "$restore\restore-result.json" | ConvertFrom-Json
    if($result.completed -ne $true -or $result.sourceBackup -ine $backup){throw 'Constancia del ensayo no conforme.'}
    Run $ps51 $wrapper '08-actualizar' @('-Root',$root,'-Official',"$base\scripts",'-ClientRoot',$clientRoot,'-Operation','Update','-Release',$candidate,'-BackupDirectory',$backup)
    $journal=Get-Content -Raw -LiteralPath "$root\config\update-state.json" | ConvertFrom-Json
    if($journal.phase -cne 'PENDING_START' -or $journal.candidateVersion -cne '0.9.1'){throw 'La migracion no quedo pendiente de arranque.'}
    Run $ps51 $wrapper '09-arranque-final' @('-Root',$root,'-Official',"$candidate\scripts",'-ClientRoot',$clientRoot,'-Operation','Start')
    Run $ps51 $probe '10-sonda-final' @('-Root',$root,'-Official',"$candidate\scripts",'-ClientRoot',$clientRoot,'-RestoreSchema',$result.schema)
    $prefix='SIGER_UPDATER_FACTS:'
    $line=Get-Content -LiteralPath "$lab\evidencia\10-sonda-final.txt" | Where-Object { $_.StartsWith($prefix) }
    $end=$line.Substring($prefix.Length) | ConvertFrom-Json
    if($end.health -cne 'UP' -or $end.healthVersion -cne '0.9.1' -or $end.healthSchema -ne 26 -or
        $end.dbSchema -ne 26 -or -not $end.jarMatches -or $end.journal -cne 'COMPLETE' -or
        $end.flywayFailed -ne 0 -or $end.mode -cne 'Proceso' -or ($end.originals -join ',') -ne '0,0,0,0'){throw 'Evidencia final no conforme.'}
    $passed=$true
    if(@(Get-ChildItem -LiteralPath "$clientRoot\tmp","$root\tmp" -Filter 'client-*.cnf' -File).Count){throw 'Temporales de MySQL sin eliminar.'}
    [pscustomobject]@{lab=$lab;restauracion=$result.completed;esquemaRestaurado=$result.schema;documentos=$result.documentsVerified;version=$end.healthVersion;esquema=$end.dbSchema;estado=$end.health;fase=$end.journal;mysql=$end.mysqlVersion;modo=$end.mode}|ConvertTo-Json
} finally {
    if($passed){Run $ps51 "$root\scripts\Stop.ps1" '11-cierre-laboratorio' @('-Root',$root,'-AlsoMySql')}
    Write-Host "Evidencia de laboratorio en $lab"
}
