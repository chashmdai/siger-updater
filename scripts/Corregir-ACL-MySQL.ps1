#requires -Version 5.1
<#
Correccion acotada de la ACL del motor MySQL de produccion (hallazgo de la entrega 1.0.5 de SIGER Updater).

Usuarios (S-1-5-32-545) hereda en D:\Herramientas\mysql-8.4 la creacion de archivos y carpetas. Este guion deja a
Usuarios solo lectura y ejecucion en esa carpeta y su arbol. No cambia D:\, D:\Herramientas, otras herramientas,
la instancia de SIGER ni los servicios. Se ejecuta en Windows PowerShell elevada.

  Verificar  Solo lectura. Informa concesiones de escritura fuera de SYSTEM, Administradores y TrustedInstaller.
  Corregir   Comprueba, respalda la ACL completa (icacls /save) y el inventario, aplica la correccion y verifica.
  Restaurar  Devuelve la ACL respaldada (icacls /restore) y comprueba que el inventario siga igual.
#>
[CmdletBinding()]
param(
    [ValidateSet('Verificar','Corregir','Restaurar')][string]$Modo='Verificar',
    [string]$Motor='D:\Herramientas\mysql-8.4',
    [string]$Respaldo='',
    [switch]$Ensayo
)
$ErrorActionPreference='Stop'
$Users='S-1-5-32-545'
$Trusted=@('S-1-5-18','S-1-5-32-544','S-1-5-80-956008885-3418522649-1831038044-1853292631-2271478464')
$Write=0x500D0156

function Assert-Context {
    $me=[Security.Principal.WindowsIdentity]::GetCurrent()
    if(-not ([Security.Principal.WindowsPrincipal]$me).IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)){
        throw 'Ejecuta este guion en PowerShell elevada (administrador).'
    }
    if(-not $Ensayo -and ($env:COMPUTERNAME -cne 'DDN-SIGER' -or $Motor -ne 'D:\Herramientas\mysql-8.4')){
        throw 'Este guion solo corrige D:\Herramientas\mysql-8.4 en DDN-SIGER.'
    }
    if($Motor -notmatch '^D:\\' -or -not (Test-Path -LiteralPath $Motor -PathType Container)){throw 'La carpeta del motor no existe en D:.'}
    for($node=Get-Item -LiteralPath $Motor -Force; $node; $node=$node.Parent){
        if($node.Attributes -band [IO.FileAttributes]::ReparsePoint){throw 'La ruta del motor contiene un enlace.'}
    }
    if(-not $Ensayo){
        $signature=Get-AuthenticodeSignature -LiteralPath (Join-Path $Motor 'bin\mysqld.exe')
        if($signature.Status -ne 'Valid' -or $signature.SignerCertificate.Subject -notmatch 'O="?Oracle'){throw 'mysqld.exe no tiene la firma valida de Oracle.'}
    }
}

function Get-Nodes { @(Get-Item -LiteralPath $Motor -Force) + @(Get-ChildItem -LiteralPath $Motor -Recurse -Force) }

function Get-Findings {
    foreach($node in Get-Nodes){
        if($node.Attributes -band [IO.FileAttributes]::ReparsePoint){throw "Enlace dentro del motor: $($node.FullName)"}
        foreach($rule in (Get-Acl -LiteralPath $node.FullName).GetAccessRules($true,$true,[Security.Principal.SecurityIdentifier])){
            $sid=$rule.IdentityReference.Value
            if($rule.AccessControlType -ne 'Allow' -or ($rule.PropagationFlags -band 'InheritOnly') -or $Trusted -contains $sid){continue}
            if(([long]$rule.FileSystemRights -band $Write) -ne 0){
                [pscustomobject]@{Ruta=$node.FullName; Sid=$sid; Mascara=('0x{0:X8}' -f [long]$rule.FileSystemRights); Heredada=$rule.IsInherited}
            }
        }
    }
}

function Get-Inventory {
    Get-ChildItem -LiteralPath $Motor -Recurse -File -Force | Sort-Object FullName | ForEach-Object {
        $hash=if($_.Extension -in '.exe','.dll'){(Get-FileHash -LiteralPath $_.FullName).Hash}else{''}
        '{0}|{1}|{2}|{3}' -f $_.FullName.Substring($Motor.Length+1),$_.Length,$_.LastWriteTimeUtc.ToString('o'),$hash
    }
}

function Write-State([string]$Title,$Findings){
    "== $Title"
    "Concesiones de escritura fuera de SYSTEM, Administradores y TrustedInstaller: $(@($Findings).Count)"
    @($Findings) | Group-Object Sid,Mascara | ForEach-Object {
        $first=$_.Group[0]
        $name=try{(New-Object Security.Principal.SecurityIdentifier($first.Sid)).Translate([Security.Principal.NTAccount]).Value}catch{$first.Sid}
        '   {0} {1} en {2} elementos (primero: {3})' -f $name,$first.Mascara,$_.Count,$first.Ruta
    }
    '   Raiz: ' + (Get-Acl -LiteralPath $Motor).Sddl
}

Assert-Context
$service=Get-Service -Name 'SIGERMySQL' -ErrorAction SilentlyContinue
"Equipo $env:COMPUTERNAME - motor $Motor - modo $Modo - SIGERMySQL: $(if($service){$service.Status}else{'no registrado'})"

if($Modo -eq 'Verificar'){
    $findings=@(Get-Findings)
    Write-State 'Estado actual (solo lectura)' $findings
    if($findings.Count){exit 1}else{exit 0}
}

if($Modo -eq 'Corregir'){
    $findings=@(Get-Findings)
    Write-State 'Comprobacion previa' $findings
    if(-not $findings.Count){'Nada que corregir. No se modifico la ACL.'; exit 0}
    $others=@($findings | Where-Object {$_.Sid -ne $Users} | ForEach-Object {$_.Sid} | Sort-Object -Unique)
    if($others.Count){throw "Hay concesiones de otras identidades ($($others -join ', ')). Fuera del alcance; no se modifico nada."}
    if(-not $Respaldo){$Respaldo='D:\Diagnostico-SIGER-Updater\acl-mysql-'+(Get-Date).ToString('yyyyMMdd-HHmmss')}
    if(Test-Path -LiteralPath $Respaldo){throw 'La carpeta de respaldo ya existe. Indica una nueva.'}
    New-Item -ItemType Directory -Path $Respaldo | Out-Null
    $saveFile=Join-Path $Respaldo 'acl-original.txt'
    & icacls.exe $Motor /save $saveFile /T /C /Q | Out-Null
    if($LASTEXITCODE){throw 'icacls no pudo respaldar la ACL. No se modifico nada.'}
    (Get-Acl -LiteralPath $Motor).Sddl | Set-Content -LiteralPath (Join-Path $Respaldo 'raiz-original.sddl')
    $before=@(Get-Inventory); $before | Set-Content -LiteralPath (Join-Path $Respaldo 'inventario.txt')
    $saved=@(Get-Content -LiteralPath $saveFile -Encoding Unicode).Count / 2
    $total=@(Get-Nodes).Count
    if($saved -ne $total){throw "El respaldo cubre $saved de $total elementos. No se modifico nada."}
    "Respaldo: $Respaldo - $saved elementos - SHA-256 " + (Get-FileHash -LiteralPath $saveFile).Hash.ToLower()
    & icacls.exe $Motor /inheritance:d /Q | Out-Null
    if($LASTEXITCODE){throw "No se pudo fijar la herencia. Restaura con -Modo Restaurar -Respaldo $Respaldo."}
    & icacls.exe $Motor /remove:g "*$Users" /Q | Out-Null
    if($LASTEXITCODE){throw "No se pudo retirar a Usuarios. Restaura con -Modo Restaurar -Respaldo $Respaldo."}
    & icacls.exe $Motor /grant "*${Users}:(OI)(CI)RX" /Q | Out-Null
    if($LASTEXITCODE){throw "No se pudo conceder lectura a Usuarios. Restaura con -Modo Restaurar -Respaldo $Respaldo."}
    $after=@(Get-Findings)
    Write-State 'Verificacion posterior' $after
    $read=@((Get-Acl -LiteralPath $Motor).GetAccessRules($true,$true,[Security.Principal.SecurityIdentifier]) | Where-Object {
        $_.IdentityReference.Value -eq $Users -and $_.AccessControlType -eq 'Allow' -and
        ([long]$_.FileSystemRights -band 0x1200A9) -eq 0x1200A9 -and $_.InheritanceFlags -eq 'ContainerInherit, ObjectInherit'})
    $same=-not (Compare-Object $before @(Get-Inventory))
    "Usuarios conserva lectura y ejecucion heredable: $([bool]$read.Count) - inventario sin cambios: $same"
    if($service){"SIGERMySQL: $((Get-Service -Name 'SIGERMySQL').Status) (antes $($service.Status))"}
    if($after.Count -or -not $read.Count -or -not $same){throw "La verificacion no es conforme. Restaura con -Modo Restaurar -Respaldo $Respaldo."}
    'Correccion conforme.'
    exit 0
}

if($Modo -eq 'Restaurar'){
    $saveFile=Join-Path $Respaldo 'acl-original.txt'
    if(-not $Respaldo -or -not (Test-Path -LiteralPath $saveFile)){throw 'Indica la carpeta de respaldo creada por -Modo Corregir.'}
    & icacls.exe (Split-Path $Motor -Parent) /restore $saveFile /C /Q | Out-Null
    if($LASTEXITCODE){throw 'icacls no pudo restaurar la ACL completa.'}
    $original=(Get-Content -LiteralPath (Join-Path $Respaldo 'raiz-original.sddl') -Raw).Trim()
    $same=-not (Compare-Object @(Get-Content -LiteralPath (Join-Path $Respaldo 'inventario.txt')) @(Get-Inventory))
    Write-State 'Despues de restaurar' @(Get-Findings)
    "Raiz igual al respaldo: $((Get-Acl -LiteralPath $Motor).Sddl -eq $original) - inventario sin cambios: $same"
    exit 0
}
