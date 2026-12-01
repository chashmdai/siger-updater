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
. (Join-Path $PSScriptRoot 'PrivateClient.ps1')
$options=@{Root=$Root}
switch ($Operation) {
    'Backup' {$options.Destination=$Destination}
    'Restore-Check' {$options.BackupDirectory=$BackupDirectory;$options.Destination=$Destination}
    'Update' {$options.BackupDirectory=$BackupDirectory;$options.Release=$Release}
}
& (Join-Path $Official ($Operation+'.ps1')) @options
