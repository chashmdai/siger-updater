# Aprovisionamiento de SIGER Updater 1.0.6 en producción

Instalación protegida desde cero en el equipo de producción, solo en D:. La ejecuta el responsable en Windows PowerShell elevada. Ningún paso detiene SIGER.

## Archivos

| Archivo | Bytes | SHA-256 |
|---|---|---|
| `SIGER-Updater-1.0.6-win-x64.zip` | 152675857 | `909B475D323A5AE046EE76D5A140EE11F86D3C354C9F40D129F761235ED21E97` |
| `Corregir-ACL-MySQL.ps1` | 8010 | `0E04C3E5CCA3E723AF594B7D96EC13F4865215F84F803F1AF3A6FB3E23A3263B` |

El ZIP incluye el instalador (`Guias\Aprovisionar-Portable.ps1`), las guías y PowerShell 7.7.0 firmado por Microsoft. El guion de ACL de MySQL se transfiere aparte. Huella del manifiesto de la distribución: `0d0a4a71b9e0d9870f7a44db0254eb05307ac0e04ddb3a2b80f4fb5c3431bf8c`.

No abras `D:\SIGER-Updater-Datos` con el Explorador: elegir «Continuar» agrega la cuenta a la ACL y el actualizador deja de operar. No inspecciones con A07: producción ya está en 0.9.1.

## 0. Prerrequisitos (solo lectura)

```powershell
"Equipo: $env:COMPUTERNAME"
"Elevada: " + ([Security.Principal.WindowsPrincipal][Security.Principal.WindowsIdentity]::GetCurrent()).IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)
foreach($p in 'D:\Operaciones-SIGER','D:\SIGER-Updater-Datos','D:\Transferencia-SIGER-Updater'){ '{0,-32} existe={1}' -f $p,(Test-Path -LiteralPath $p) }
"svc-siger: " + (New-Object Security.Principal.NTAccount('DDN-SIGER\svc-siger')).Translate([Security.Principal.SecurityIdentifier]).Value
"nodefaultadminowner: [" + (Get-ItemProperty 'HKLM:\SYSTEM\CurrentControlSet\Control\Lsa' -Name nodefaultadminowner -ErrorAction SilentlyContinue).nodefaultadminowner + "]"
'Libre en D: {0:N1} GiB' -f ((Get-Volume -DriveLetter D).SizeRemaining/1GB)
```

Esperado: equipo DDN-SIGER, sesión elevada (`True`), las tres carpetas con `existe=False`, el SID de svc-siger y `nodefaultadminowner` vacío o 1. Con 0, revisar antes de registrar entregas.

## 1. Carpeta de transferencia

```powershell
New-Item -ItemType Directory -Path 'D:\Transferencia-SIGER-Updater' | Out-Null
```

Copia allí los dos archivos.

## 2. Huellas

```powershell
$T='D:\Transferencia-SIGER-Updater'
$esperado=@{
  'SIGER-Updater-1.0.6-win-x64.zip'='909B475D323A5AE046EE76D5A140EE11F86D3C354C9F40D129F761235ED21E97'
  'Corregir-ACL-MySQL.ps1'='0E04C3E5CCA3E723AF594B7D96EC13F4865215F84F803F1AF3A6FB3E23A3263B'
}
foreach($n in $esperado.Keys){
  $h=(Get-FileHash -LiteralPath (Join-Path $T $n) -Algorithm SHA256).Hash
  '{0}  {1}  {2}' -f $(if($h -eq $esperado[$n]){'OK '}else{'MAL'}),$n,$h
}
foreach($n in $esperado.Keys){ if(Get-Item -LiteralPath (Join-Path $T $n) -Stream Zone.Identifier -ErrorAction SilentlyContinue){ "Marca de Internet en $n" } }
```

Ambos archivos deben mostrar `OK`. Ante un `MAL`, detente. Si aparece una marca de Internet, aplica `Unblock-File` a ese archivo después de confirmar su huella.

## 3. Extracción y PowerShell 7 separado

```powershell
$T='D:\Transferencia-SIGER-Updater'
Expand-Archive -LiteralPath "$T\SIGER-Updater-1.0.6-win-x64.zip" -DestinationPath "$T\extraida"
Copy-Item -LiteralPath "$T\extraida\SIGER Updater\PowerShell7" -Destination "$T\pwsh-aprovisionamiento" -Recurse
$f=Get-AuthenticodeSignature -LiteralPath "$T\pwsh-aprovisionamiento\pwsh.exe"; "pwsh: $($f.Status) - $($f.SignerCertificate.Subject)"
```

Esperado: `pwsh: Valid`, firmado por Microsoft Corporation. El instalador requiere PowerShell 7.3; la copia separada deja intacta la distribución extraída.

## 4. Verificación del manifiesto

```powershell
$T='D:\Transferencia-SIGER-Updater'; $H='0d0a4a71b9e0d9870f7a44db0254eb05307ac0e04ddb3a2b80f4fb5c3431bf8c'
& "$T\pwsh-aprovisionamiento\pwsh.exe" -NoLogo -NoProfile -ExecutionPolicy Bypass -File "$T\extraida\SIGER Updater\Guias\Aprovisionar-Portable.ps1" -Distribucion "$T\extraida\SIGER Updater" -HuellaManifiesto $H -SoloVerificar
```

Esperado: `Manifiesto verificado y 1056 archivos conformes.`

## 5. Aprovisionamiento

```powershell
$T='D:\Transferencia-SIGER-Updater'; $H='0d0a4a71b9e0d9870f7a44db0254eb05307ac0e04ddb3a2b80f4fb5c3431bf8c'
& "$T\pwsh-aprovisionamiento\pwsh.exe" -NoLogo -NoProfile -ExecutionPolicy Bypass -File "$T\extraida\SIGER Updater\Guias\Aprovisionar-Portable.ps1" -Distribucion "$T\extraida\SIGER Updater" -HuellaManifiesto $H
```

Esperado: `Instalacion protegida verificada. 1056 archivos. Autorizacion de ventana pendiente.` El paso crea:

- `D:\Operaciones-SIGER`: propietario Administradores; SYSTEM y Administradores con control total; Usuarios con lectura.
- `D:\Operaciones-SIGER\Updater-1.0.6`: la instalación protegida.
- `D:\SIGER-Updater-Datos`: la custodia, solo con SYSTEM, Administradores y svc-siger.

El catálogo `D:\Operaciones-SIGER\Catalogo` no se crea aquí. Lo crea el actualizador la primera vez que se registra una entrega desde la interfaz, con autorización administrativa. Hasta entonces, la única entrega acreditada es A07.

## 6. Comprobación de la instalación

```powershell
$T='D:\Transferencia-SIGER-Updater'; $H='0d0a4a71b9e0d9870f7a44db0254eb05307ac0e04ddb3a2b80f4fb5c3431bf8c'
$I='D:\Operaciones-SIGER\Updater-1.0.6'; $exe=Join-Path $I 'SIGER Updater.exe'
& "$T\pwsh-aprovisionamiento\pwsh.exe" -NoLogo -NoProfile -ExecutionPolicy Bypass -File "$T\extraida\SIGER Updater\Guias\Aprovisionar-Portable.ps1" -Distribucion $I -HuellaManifiesto $H -SoloVerificar
foreach($p in 'D:\Operaciones-SIGER',$I,'D:\SIGER-Updater-Datos'){
  $a=Get-Acl -LiteralPath $p
  "== $p  propietario=$($a.Owner)  protegida=$($a.AreAccessRulesProtected)"
  $a.Access | ForEach-Object { "   $($_.IdentityReference)  $($_.FileSystemRights)  heredada=$($_.IsInherited)" }
}
foreach($arg in '--version','--comprobar-interfaz'){
  $p=Start-Process -FilePath $exe -ArgumentList $arg -WorkingDirectory $I -WindowStyle Hidden -PassThru
  $null=$p.WaitForExit(60000); "$arg -> codigo $($p.ExitCode)"
}
$C='D:\Diagnostico-SIGER-Updater\comprobacion-supervisor-1.0.6'
$p=Start-Process -FilePath $exe -ArgumentList @('--comprobar-supervisor',$C) -WorkingDirectory $I -WindowStyle Hidden -PassThru
$null=$p.WaitForExit(180000); "--comprobar-supervisor -> codigo $($p.ExitCode)"
Get-Content -LiteralPath "$C\resultado.json" -Raw -Encoding UTF8 | ConvertFrom-Json | Select-Object conforme,congelado,pidSupervisor,pidRegistrado,aviso | Format-List
"Catalogo presente: " + (Test-Path -LiteralPath 'D:\Operaciones-SIGER\Catalogo')
```

Esperado:

- 1056 archivos conformes y `protegida=True` en las tres carpetas, solo con las identidades indicadas.
- Los tres códigos en 0.
- `conforme : True`, con el mismo PID en el supervisor y en el diario.
- `Catalogo presente: False`.

## 7. ACL del motor MySQL

Detalle y vuelta atrás en [PROCEDIMIENTO-ACL-MYSQL.md](PROCEDIMIENTO-ACL-MYSQL.md). Ejecuta las líneas una a una:

```powershell
$T='D:\Transferencia-SIGER-Updater'
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "$T\Corregir-ACL-MySQL.ps1" -Modo Verificar; "codigo $LASTEXITCODE"
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "$T\Corregir-ACL-MySQL.ps1" -Modo Corregir; "codigo $LASTEXITCODE"
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "$T\Corregir-ACL-MySQL.ps1" -Modo Verificar; "codigo $LASTEXITCODE"
```

Esperado:

1. Primera verificación: hallazgos solo de `BUILTIN\Usuarios` con 0x00000002 y 0x00000004, y código 1.
2. Corrección: la carpeta de respaldo `D:\Diagnostico-SIGER-Updater\acl-mysql-<fecha>` con su SHA-256, `Correccion conforme.` y código 0. Anota esa carpeta.
3. Segunda verificación: 0 hallazgos y código 0.

## 8. Autenticación y DPAPI

```powershell
Start-Process -FilePath 'D:\Operaciones-SIGER\Updater-1.0.6\SIGER Updater.exe' -WorkingDirectory 'D:\Operaciones-SIGER\Updater-1.0.6'
```

1. La ventana de identificación muestra «Producción · DDN-SIGER» y la cuenta DDN-SIGER\svc-siger.
2. Elige **Abrir como cuenta propietaria** y escribe la contraseña de svc-siger en la consola de Windows.
3. La ventana principal muestra:
   - la franja «Producción · DDN-SIGER»;
   - la etiqueta «Instancia de producción»;
   - el usuario svc-siger y la insignia **DPAPI acreditada**;
   - en la consola, «DPAPI acreditada · perfil Windows cargado · 5 de 5 archivos CLIXML descifrados.»
4. Cierra la ventana sin seleccionar ningún ZIP.

## 9. Comprobación de la autenticación (solo lectura)

```powershell
$D='D:\SIGER-Updater-Datos'
Get-ChildItem -LiteralPath $D -Filter 'respuesta-*.json' | Sort-Object LastWriteTime | ForEach-Object { '{0}  {1}' -f $_.Name,(Get-Content -LiteralPath $_.FullName -Raw -Encoding UTF8) }
"Carpetas de la sonda de identidad: " + @(Get-ChildItem -LiteralPath $D -Directory -Filter 'identidad-*').Count
"Diario operativo presente: " + (Test-Path -LiteralPath (Join-Path $D 'operaciones.sqlite3'))
"Identidades en la custodia: " + ((Get-Acl -LiteralPath $D).Access | ForEach-Object { $_.IdentityReference.Value } | Sort-Object -Unique | Out-String).Trim().Replace("`r`n", ', ')
```

Esperado:

- Respuestas con `"codigo": 0` y el aviso de DPAPI 5 de 5.
- Al menos una carpeta de la sonda de identidad.
- `Diario operativo presente: False`: la identificación no crea ejecuciones.
- En la custodia, solo Administradores, DDN-SIGER\svc-siger y SYSTEM.

Conserva `D:\Transferencia-SIGER-Updater` y el respaldo de ACL con la bitácora de producción.

## Ensayo

Se ensayaron en DDN-TEST-SIGER:

- los pasos 2 a 4;
- las comprobaciones de los pasos 6 y 9, sobre la instalación 1.0.6 de validación;
- el paso 7, en réplicas.

Todos los bloques se analizan sin errores en Windows PowerShell 5.1. Los pasos 5 y 7 solo operan en DDN-SIGER por diseño.
