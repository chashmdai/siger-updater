#requires -Version 7.3
[CmdletBinding()]
param(
    [Parameter(Mandatory=$true)][string]$Distribucion,
    [Parameter(Mandatory=$true)][ValidatePattern('^[a-fA-F0-9]{64}$')][string]$HuellaManifiesto,
    [switch]$SoloVerificar
)
$ErrorActionPreference='Stop'
$source=(Resolve-Path -LiteralPath $Distribucion).Path
$ops='D:\Operaciones-SIGER'
$version='1.0.5'
$target=Join-Path $ops "Updater-$version"
$data='D:\SIGER-Updater-Datos'
$sidType=[System.Security.Principal.SecurityIdentifier]
$admins=$sidType::new('S-1-5-32-544')
$system=$sidType::new('S-1-5-18')
$users=$sidType::new('S-1-5-32-545')
function NoReparse([string]$Path){
    for($node=Get-Item -LiteralPath $Path -Force; $node; $node=$node.Parent){
        if($node.Attributes -band [IO.FileAttributes]::ReparsePoint){throw 'Ruta de aprovisionamiento con enlace.'}
    }
}
function Test-Distribution([string]$Root){
    NoReparse $Root
    $manifest=Join-Path $Root 'distribucion.json'
    NoReparse $manifest
    if((Get-FileHash -LiteralPath $manifest).Hash -ine $HuellaManifiesto){throw 'La huella de distribucion no coincide.'}
    $metadata=Get-Content -Raw -LiteralPath $manifest | ConvertFrom-Json -AsHashtable
    if($metadata.version -cne $version){throw 'El manifiesto corresponde a otra version del actualizador.'}
    $expected=$metadata.files
    if(-not $expected -or -not $expected.Contains('SIGER Updater.exe') -or -not $expected.Contains('PowerShell7/pwsh.exe')){
        throw 'Inventario de distribucion incompleto.'
    }
    $unlisted=@(Get-ChildItem -LiteralPath $Root -Force | Where-Object { $_.Name -notin @('SIGER Updater.exe','_internal','PowerShell7','Guias','distribucion.json') })
    if($unlisted.Count){throw 'Hay elementos fuera del manifiesto en la distribucion.'}
    $number=0
    foreach($item in Get-ChildItem -LiteralPath $Root -Recurse -Force){
        if($item.Attributes -band [IO.FileAttributes]::ReparsePoint){throw 'El inventario contiene un enlace.'}
        if($item.PSIsContainer -or $item.FullName -ieq $manifest){continue}
        $relative=$item.FullName.Substring($Root.Length+1).Replace('\','/')
        if(-not $expected.Contains($relative) -or (Get-FileHash -LiteralPath $item.FullName).Hash -ine $expected[$relative]){
            throw 'Un archivo no corresponde al manifiesto.'
        }
        $number++
    }
    if($number -ne $expected.Count){throw 'La distribucion no tiene todos los archivos esperados.'}
    return $number
}
function New-ProtectedDirectory([string]$Path,$Readers,$Writer){
    if(Test-Path -LiteralPath $Path){throw 'El directorio protegido ya existe. No se reemplaza.'}
    $acl=[Security.AccessControl.DirectorySecurity]::new()
    $acl.SetOwner($admins)
    $acl.SetAccessRuleProtection($true,$false)
    $inherits=[Security.AccessControl.InheritanceFlags]'ContainerInherit,ObjectInherit'
    foreach($principal in @($admins,$system,$Writer)){
        if($principal){$acl.AddAccessRule([Security.AccessControl.FileSystemAccessRule]::new($principal,'FullControl',$inherits,'None','Allow'))}
    }
    if($Readers){$acl.AddAccessRule([Security.AccessControl.FileSystemAccessRule]::new($Readers,'ReadAndExecute',$inherits,'None','Allow'))}
    [IO.FileSystemAclExtensions]::Create([IO.DirectoryInfo]::new($Path),$acl)
    NoReparse $Path
    $actual=Get-Acl -LiteralPath $Path
    if(-not $actual.AreAccessRulesProtected -or $actual.GetOwner($sidType).Value -ne $admins.Value){
        throw 'Windows no acredito el propietario y la ACL protegida.'
    }
}
function Test-InstalledAcls([string]$Root,[switch]$SoloRaiz,[string]$PrivadoSid){
    NoReparse $Root
    $nodes=@(Get-Item -LiteralPath $Root -Force)
    if(-not $SoloRaiz){$nodes+=@(Get-ChildItem -LiteralPath $Root -Force -Recurse)}
    $writers=@($admins.Value,$system.Value,$PrivadoSid)
    foreach($node in $nodes){
        $acl=Get-Acl -LiteralPath $node.FullName
        if($acl.GetOwner($sidType).Value -ne $admins.Value){throw 'Un componente de la distribucion tiene otro propietario.'}
        foreach($ace in $acl.GetAccessRules($true,$true,$sidType)){
            if($ace.AccessControlType -eq 'Allow' -and -not ($ace.PropagationFlags -band 'InheritOnly') -and
                $ace.IdentityReference.Value -notin $writers -and
                ($PrivadoSid -or ([long]$ace.FileSystemRights -band 0x500D0156))){
                throw 'Un componente permite escritura fuera de las identidades de administracion.'
            }
        }
    }
}
if($source -notmatch '^D:\\'){throw 'La distribucion debe estar en D:.'}
$count=Test-Distribution $source
if($SoloVerificar){Write-Output "Manifiesto verificado y $count archivos conformes.";return}
$owners=@{'DDN-TEST-SIGER'='DDN-TEST-SIGER\svc-siger-validacion';'DDN-SIGER'='DDN-SIGER\svc-siger'}
if(-not $owners.ContainsKey($env:COMPUTERNAME)){throw 'El aprovisionamiento esta reservado a los equipos de validacion y produccion.'}
$identity=[Security.Principal.WindowsIdentity]::GetCurrent()
if(-not [Security.Principal.WindowsPrincipal]::new($identity).IsInRole($admins)){throw 'Ejecuta el aprovisionamiento como administrador.'}
if(Test-Path -LiteralPath $target){throw 'Esta version ya esta instalada. Se preserva intacta.'}
$owner=[Security.Principal.NTAccount]::new($owners[$env:COMPUTERNAME]).Translate($sidType)
if(Test-Path -LiteralPath $ops){Test-InstalledAcls $ops -SoloRaiz}
else {New-ProtectedDirectory $ops $users $null}
if(Test-Path -LiteralPath $data){Test-InstalledAcls $data -SoloRaiz -PrivadoSid $owner.Value}
New-ProtectedDirectory $target $users $null
Get-ChildItem -LiteralPath $source -Force | ForEach-Object {Copy-Item -LiteralPath $_.FullName -Destination $target -Recurse}
& "$env:SystemRoot\System32\icacls.exe" $target /setowner ('*'+$admins.Value) /T /Q
if($LASTEXITCODE){throw 'No se pudo establecer la propiedad de la distribucion.'}
$count=Test-Distribution $target
Test-InstalledAcls $target
if(-not(Test-Path -LiteralPath $data)){New-ProtectedDirectory $data $null $owner}
Write-Output "Instalacion protegida verificada. $count archivos. Autorizacion de ventana pendiente."
