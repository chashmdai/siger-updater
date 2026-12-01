# El alias solo existe en el arbol de scripts iniciado por este adaptador.
# MySql-ClientFile oficial conserva la custodia y el formato de las credenciales.
function New-UpdaterMySqlClient($Settings,$Secrets,[string]$Account) {
    $clientSettings=$Settings.PSObject.Copy()
    $clientSettings.root=$ClientRoot
    $ca=(Join-Path $Settings.root 'mysql\data\ca.pem')
    $target=(Join-Path $ClientRoot 'mysql\data\ca.pem')
    [IO.File]::Copy($ca,$target,$true)
    $implementation=Get-Command 'MySql-ClientFile' -CommandType Function -ErrorAction Stop
    return (& $implementation $clientSettings $Secrets $Account)
}
Set-Alias -Name MySql-ClientFile -Value New-UpdaterMySqlClient -Scope Local
