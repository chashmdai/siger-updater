[CmdletBinding()]
param([string]$Root,[string]$JavaHome,[string]$MySqlHome)
$ErrorActionPreference='Stop'
[Console]::OutputEncoding=[Text.UTF8Encoding]::new($false)
# Error terminante como dato estructurado para el diagnostico del actualizador. Conserva el codigo de salida 1.
trap {Write-Output ('SIGER_UPDATER_ERROR:'+(@{message=[string]$_.Exception.Message;id=[string]$_.FullyQualifiedErrorId;script=[IO.Path]::GetFileName([string]$_.InvocationInfo.ScriptName);line=[int]$_.InvocationInfo.ScriptLineNumber}|ConvertTo-Json -Compress));exit 1}
foreach($item in @(
    @((Join-Path $JavaHome 'bin\java.exe'),'Eclipse Foundation|Oracle America|Microsoft Corporation|Azul Systems'),
    @((Join-Path $MySqlHome 'bin\mysqld.exe'),'Oracle America|Oracle Corporation'),
    @((Join-Path $MySqlHome 'bin\mysql.exe'),'Oracle America|Oracle Corporation'),
    @((Join-Path $MySqlHome 'bin\mysqldump.exe'),'Oracle America|Oracle Corporation')
)){
    $signature=Get-AuthenticodeSignature -LiteralPath $item[0]
    if($signature.Status -ne 'Valid' -or $signature.SignerCertificate.Subject -notmatch ('(?:^|,\s*)O="?('+$item[1]+')')){
        throw 'Firma de un ejecutable de la instancia no acreditada.'
    }
}
