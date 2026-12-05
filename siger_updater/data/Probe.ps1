[CmdletBinding()]
param(
    [Parameter(Mandatory=$true)][string]$Root,
    [Parameter(Mandatory=$true)][string]$Official,
    [ValidateSet('Status','Backup')][string]$Operation='Status',
    [string]$BackupDirectory='',
    [string]$ClientRoot,
    [ValidatePattern('^siger_a_restore_[0-9]{14}_[0-9a-f]{6}$')][string]$RestoreSchema,
    [ValidateRange(-1,100000)][int]$SinceSchema=-1
)
# Adaptador de solo lectura. Las operaciones pertenecen a scripts de SIGER.
$ErrorActionPreference='Stop'
[Console]::OutputEncoding=[Text.UTF8Encoding]::new($false)
# Error terminante como dato estructurado para el diagnostico del actualizador. Conserva el codigo de salida 1.
trap {Write-Output ('SIGER_UPDATER_ERROR:'+(@{message=[string]$_.Exception.Message;id=[string]$_.FullyQualifiedErrorId;script=[IO.Path]::GetFileName([string]$_.InvocationInfo.ScriptName);line=[int]$_.InvocationInfo.ScriptLineNumber}|ConvertTo-Json -Compress));exit 1}
. (Join-Path $Official 'Environment.ps1')
if($ClientRoot){. (Join-Path $PSScriptRoot 'PrivateClient.ps1')}
$s=Read-Settings $Root
Assert-InstanceOwner $s 'SIGER Updater'
if($Operation -eq 'Backup'){
    $result=Test-SigerBackup $BackupDirectory
} else {
    Require-Java25 $s.javaHome
    $mode=Get-InstanceMode $s
    $purpose=Get-InstancePurpose $s
    $null=Get-FormularioPullConfig $s
    $null=Get-GraphMailConfig $s

    $result=@{}
    $services=Get-SigerServices $s
    $result.mode='Proceso'
    if($services){
        $result.mode='Servicios'
        $result.appServiceState=[string]$services.App.Status
        $result.mysqlServiceState=[string]$services.MySql.Status
        $result.serviceNames=@()
        foreach($name in @($services.Info.serviceName,$services.Info.mysqlServiceName)){
            if([string]$name -notmatch '^[A-Za-z0-9_.-]{1,80}$'){throw 'Nombre de servicio no admitido.'}
            $service=Get-CimInstance Win32_Service -Filter "Name='$name'"
            $registered=ConvertTo-ServiceAccountName $service.StartName $env:COMPUTERNAME
            $serviceSid=Resolve-AccountSid $registered $env:COMPUTERNAME
            if(-not $serviceSid -or $serviceSid -cne $s.ownerSid -or $serviceSid -cne $services.Info.accountSid){
                throw 'La cuenta registrada del servicio no corresponde al propietario.'
            }
            $result.serviceNames+=@([string]$name)
        }
        foreach($kind in @('APP','MYSQL')){
            $facts=Get-ServiceProcessFacts $s $null $kind
            if(-not $facts.Service -or ([string]$facts.Service.PathName).Replace('"','').Trim() -ine $facts.ExpectedPath){
                throw 'El comando registrado del servicio difiere de su constancia.'
            }
        }
        $hostHash=(Get-SigerFileHash (Join-Path $Root 'service\SigerService.exe') -Algorithm SHA256).Hash
        if($hostHash -ine $services.Info.hostSha256){throw 'El ejecutable anfitrion del servicio fue alterado.'}
    } else {
        $other=@(Get-CimInstance Win32_Service | Where-Object {
            $_.PathName -and ([string]$_.PathName).Replace('"','').IndexOf(($s.root+'\'),[StringComparison]::OrdinalIgnoreCase) -ge 0
        })
        if($other.Count -gt 0){throw 'Hay servicios registrados para esta ruta sin descriptor local.'}
    }

    $running=App-Running $s
    $state=@(& (Join-Path $Official 'Estado.ps1') -Root $Root 3>$null 6>$null |
        Where-Object { $_.PSObject.Properties['AppRunning'] -and $_.PSObject.Properties['JarSha256Matches'] })
    if($state.Count -ne 1 -or $state[0].Root -ne $s.root -or $state[0].AppRunning -ne $running -or
        $state[0].Service -eq 'INCONSISTENTE'){throw 'Estado oficial discrepante.'}

    $secret=Import-Clixml (Join-Path $Root 'config\secrets.clixml')
    $client=$null
    try {
        $client=MySql-ClientFile $s $secret 'owner'
        Require-OwnMySql $s $client
        $mysql=Invoke-SigerSql $s $client 'SELECT VERSION()'
        $schema=Invoke-SigerSql $s $client 'SELECT version FROM flyway_schema_history WHERE success=TRUE AND version IS NOT NULL ORDER BY installed_rank DESC LIMIT 1' $s.database
        $failed=Invoke-SigerSql $s $client 'SELECT COUNT(*) FROM flyway_schema_history WHERE success=FALSE' $s.database
        if([string]$schema -notmatch '^[1-9][0-9]*$' -or [string]$failed -notmatch '^[0-9]+$'){throw 'Flyway indeterminado.'}
        if($RestoreSchema){
            $compare=Invoke-SigerSql $s $client "SELECT (SELECT COUNT(*) FROM communication_original), (SELECT COUNT(*) FROM ``$RestoreSchema``.communication_original), (SELECT COUNT(*) FROM communication_original a LEFT JOIN ``$RestoreSchema``.communication_original b ON b.id=a.id AND b.document_sha256=a.document_sha256 WHERE b.id IS NULL), (SELECT COUNT(*) FROM ``$RestoreSchema``.communication_original b LEFT JOIN communication_original a ON a.id=b.id AND a.document_sha256=b.document_sha256 WHERE a.id IS NULL)" $s.database
            $parts=([string]$compare).Split([char]9)
            if($parts.Count -ne 4 -or @($parts | Where-Object { $_ -notmatch '^[0-9]+$' }).Count -gt 0){throw 'Comparacion de originales indeterminada.'}
            $result.originals=@($parts | ForEach-Object { [long]$_ })
        }
        if($SinceSchema -ge 0){
            # Migraciones exitosas posteriores al esquema de partida, en orden de instalacion. Las versiones no enteras
            # se informan tal cual para que el actualizador las rechace (contrato: la siguiente Vn__ entera).
            $versions=@(Invoke-SigerSql $s $client 'SELECT version FROM flyway_schema_history WHERE success=TRUE AND version IS NOT NULL ORDER BY installed_rank' $s.database)
            $result.flywayApplied=@($versions | ForEach-Object {([string]$_).Trim()} | Where-Object {
                $_ -and ($_ -notmatch '^[0-9]{1,9}$' -or [int]$_ -gt $SinceSchema)
            })
        }
    } finally {Remove-SecretFile $client}

    $manifest=Get-Content -LiteralPath (Join-Path (Split-Path (Split-Path $s.activeJar -Parent) -Parent) 'manifest.json') -Raw | ConvertFrom-Json
    $result.running=[bool]$running
    $result.mysqlOwn=$true
    $result.mysqlVersion=[string]$mysql
    $result.namespace=[string]$s.namespace
    $result.root=[string]$s.root
    $result.ownerSid=[string]$s.ownerSid
    $result.purpose=$purpose
    $result.database=[string]$s.database
    $result.activeJar=[string]$s.activeJar
    $result.jarHash=([string]$s.jarSha256).ToLowerInvariant()
    $result.jarMatches=$state[0].JarSha256Matches -eq $true -and $manifest.jarSha256 -ieq $s.jarSha256
    $result.manifestVersion=[string]$manifest.version
    $result.manifestSchema=[int]$manifest.schema
    $result.dbSchema=[int]$schema
    $result.flywayFailed=[int]$failed
    $result.health=[string]$state[0].Health
    $result.journal=$null
    if($state[0].PSObject.Properties['Update']){$result.journal=[string]$state[0].Update}
    if($state[0].PSObject.Properties['Version']){$result.healthVersion=[string]$state[0].Version}
    if($state[0].PSObject.Properties['Migration']){$result.healthSchema=[int]$state[0].Migration}
    if($state[0].PSObject.Properties['Formulario']){$result.formulario=[string]$state[0].Formulario}
    if($state[0].PSObject.Properties['Correo']){$result.correo=[string]$state[0].Correo}
}
Write-Output ('SIGER_UPDATER_FACTS:' + ($result | ConvertTo-Json -Compress -Depth 6))
