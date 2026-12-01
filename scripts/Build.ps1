[CmdletBinding()]
param([switch]$SinZip)
$ErrorActionPreference='Stop'
$root=(Resolve-Path (Join-Path $PSScriptRoot '..')).Path
if($root -notmatch '^D:\\'){throw 'El empaquetado requiere un proyecto en D:.'}
Set-Location -LiteralPath $root
$temp=(New-Item -ItemType Directory -Path "$root\.tools\tmp" -Force).FullName
$env:TEMP=$temp
$env:TMP=$temp
$env:PYTHONDONTWRITEBYTECODE='1'
$env:PYTHONNOUSERSITE='1'
$env:PYTHONHASHSEED='0'
$python="$root\.venv\Scripts\python.exe"
$version=& $python -c 'from siger_updater import VERSION; print(VERSION)'
if($LASTEXITCODE -or $version -notmatch '^\d+\.\d+\.\d+$'){throw 'Version del actualizador no valida.'}
$stable='7.7.0'
$sha='7c74e03b20a75b59715847439d046a6214b1863ee79b187872980f139bb4a05f'
$zip="$root\.tools\downloads\PowerShell-$stable-win-x64.zip"
if(-not(Test-Path -LiteralPath $zip -PathType Leaf)){
    New-Item -ItemType Directory -Path (Split-Path $zip -Parent) -Force | Out-Null
    $uri="https://github.com/PowerShell/PowerShell/releases/download/v$stable/PowerShell-$stable-win-x64.zip"
    & curl.exe --fail --location --silent --show-error --output $zip $uri
    if($LASTEXITCODE){throw 'Fallo al descargar PowerShell portable.'}
}
if((Get-FileHash -LiteralPath $zip).Hash -ine $sha){throw 'La huella del ZIP de Microsoft no coincide.'}
$tag='build-'+[Guid]::NewGuid().ToString('N').Substring(0,8)
$work=(New-Item -ItemType Directory -Path "$root\build\$tag" -Force).FullName
$dist=(New-Item -ItemType Directory -Path "$root\dist\$tag" -Force).FullName
$env:PYINSTALLER_CONFIG_DIR=Join-Path $work 'pyinstaller-cache'
& $python "$root\scripts\Render-UI.py" --icon "$work\sig.ico"
if($LASTEXITCODE){throw 'Fallo al crear el icono.'}
& $python -m PyInstaller --noconfirm --clean --onedir --windowed --noupx --name 'SIGER Updater' --icon "$work\sig.ico" --workpath "$work\work" --specpath $work --distpath $dist --hidden-import win32timezone --add-data "$root\siger_updater\data:siger_updater\data" "$root\launcher.py"
if($LASTEXITCODE){throw 'PyInstaller fallo.'}
$bundle=Join-Path $dist 'SIGER Updater'
$portable=Join-Path $bundle 'PowerShell7'
Expand-Archive -LiteralPath $zip -DestinationPath $portable
$guides=(New-Item -ItemType Directory -Path "$bundle\Guias").FullName
Copy-Item -LiteralPath "$root\docs" -Destination (Join-Path $guides 'docs') -Recurse
Copy-Item -LiteralPath "$root\README.md","$root\scripts\Aprovisionar-Portable.ps1","$root\requirements-build.txt" -Destination $guides
$notices=(New-Item -ItemType Directory -Path "$guides\Licencias").FullName
foreach($package in @('pyside6_essentials-6.10.2','shiboken6-6.10.2','pyinstaller-6.19.0','pywin32-311')){
    $meta=Join-Path "$root\.venv\Lib\site-packages" ($package+'.dist-info')
    $notice=Join-Path $meta 'licenses'
    if(Test-Path -LiteralPath $notice){Copy-Item -LiteralPath $notice -Destination (Join-Path $notices $package) -Recurse}
    $metaFile=Join-Path $meta 'METADATA'
    if(Test-Path -LiteralPath $metaFile){Copy-Item -LiteralPath $metaFile -Destination (Join-Path $notices ($package+'.txt'))}
}
$pythonHome=& $python -c 'import sys; print(sys.base_prefix)'
if(Test-Path -LiteralPath "$pythonHome\LICENSE.txt"){
    Copy-Item -LiteralPath "$pythonHome\LICENSE.txt" -Destination "$notices\CPython.txt"
}
$signature=Get-AuthenticodeSignature -LiteralPath "$portable\pwsh.exe"
if($signature.Status -ne 'Valid' -or $signature.SignerCertificate.Subject -notmatch 'O=Microsoft Corporation'){throw 'Firma invalida de pwsh.exe.'}
$index=[ordered]@{}
foreach($file in (Get-ChildItem -LiteralPath $bundle -File -Recurse | Sort-Object FullName)){
    $relative=$file.FullName.Substring($bundle.Length+1).Replace('\','/')
    $index[$relative]=(Get-FileHash -LiteralPath $file.FullName).Hash.ToLowerInvariant()
}
[ordered]@{format='SIGER-UPDATER-DIST-1';version=$version;powershell=$stable;files=$index} | ConvertTo-Json -Depth 4 |
    Set-Content -Encoding utf8 -LiteralPath "$bundle\distribucion.json"
$manifest=(Get-FileHash -LiteralPath "$bundle\distribucion.json").Hash.ToLowerInvariant()
$exe=Start-Process -FilePath "$bundle\SIGER Updater.exe" -ArgumentList '--version' -PassThru -WorkingDirectory $bundle -WindowStyle Hidden
if(-not $exe.WaitForExit(30000) -or $exe.ExitCode -ne 0){throw 'El ejecutable portable no supero la prueba de salida.'}
$gui=Start-Process -FilePath "$bundle\SIGER Updater.exe" -ArgumentList '--comprobar-interfaz' -PassThru -WorkingDirectory $bundle -WindowStyle Hidden
if(-not $gui.WaitForExit(30000) -or $gui.ExitCode -ne 0){throw 'La interfaz congelada no supero la prueba de carga.'}
# El ejecutable inicia su supervisor desacoplado y valida la respuesta. Regresion de 1.0.2 (win32timezone).
$check=Join-Path $work 'comprobacion-supervisor'
$sup=Start-Process -FilePath "$bundle\SIGER Updater.exe" -ArgumentList @('--comprobar-supervisor',"`"$check`"") -PassThru -WorkingDirectory $bundle -WindowStyle Hidden
if(-not $sup.WaitForExit(180000) -or $sup.ExitCode -ne 0){throw 'El supervisor congelado no supero la comprobacion de solicitud y respuesta.'}
$supervisor=Get-Content -Raw -LiteralPath "$check\resultado.json" | ConvertFrom-Json
if(-not $supervisor.conforme -or -not $supervisor.congelado -or $supervisor.pidRegistrado -ne $supervisor.pidSupervisor){
    throw 'La respuesta del supervisor congelado no es conforme.'
}
[pscustomobject]@{version=$version;distribucion=$bundle;manifiestoSha256=$manifest;archivos=$index.Count;PowerShell=$stable;
    supervisor=[ordered]@{conforme=$supervisor.conforme;solicitud=$supervisor.solicitud;pid=$supervisor.pidSupervisor;aviso=$supervisor.aviso;comprobacion=$check}}|ConvertTo-Json -Depth 4 |
    Set-Content -Encoding utf8 -LiteralPath "$dist\resultado-build.json"
if(-not $SinZip){
    $artifact="$dist\SIGER-Updater-$version-win-x64.zip"
    Compress-Archive -LiteralPath $bundle -DestinationPath $artifact -CompressionLevel Optimal
    Get-FileHash -LiteralPath $artifact
}
Get-Content -LiteralPath "$dist\resultado-build.json"
