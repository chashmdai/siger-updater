[CmdletBinding()]
param(
    [Parameter(Mandatory=$true)][string]$Root,
    [Parameter(Mandatory=$true)][string]$Official,
    [Parameter(Mandatory=$true)][string]$ClientRoot,
    [Parameter(Mandatory=$true)][ValidateSet('Stop','Backup','Restore-Check','Update','Start')][string]$Operation,
    [string]$Release,
    [string]$Destination,
    [string]$BackupDirectory
)
$ErrorActionPreference='Stop'
[Console]::OutputEncoding=[Text.UTF8Encoding]::new($false)
# Error terminante como dato estructurado para el diagnostico del actualizador. Conserva el codigo de salida 1.
trap {Write-Output ('SIGER_UPDATER_ERROR:'+(@{message=[string]$_.Exception.Message;id=[string]$_.FullyQualifiedErrorId;script=[IO.Path]::GetFileName([string]$_.InvocationInfo.ScriptName);line=[int]$_.InvocationInfo.ScriptLineNumber}|ConvertTo-Json -Compress));exit 1}
. (Join-Path $PSScriptRoot 'PrivateClient.ps1')
$options=@{Root=$Root}
switch ($Operation) {
    'Backup' {$options.Destination=$Destination}
    'Restore-Check' {$options.BackupDirectory=$BackupDirectory;$options.Destination=$Destination}
    'Update' {$options.BackupDirectory=$BackupDirectory;$options.Release=$Release}
}
& (Join-Path $Official ($Operation+'.ps1')) @options
