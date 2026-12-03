# Executado somente pela opcao explicita --provisionar-iis. Sem elevacao automatica.
param([Parameter(Mandatory=$true)][string]$Site,[Parameter(Mandatory=$true)][string]$DnsName,[Parameter(Mandatory=$true)][int]$HttpsPort,[Parameter(Mandatory=$true)][string]$WebRoot,[Parameter(Mandatory=$true)][string]$Thumbprint,[switch]$Preflight)
$ErrorActionPreference='Stop'
if (-not ([Security.Principal.WindowsPrincipal][Security.Principal.WindowsIdentity]::GetCurrent()).IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)) { throw 'Execute o terminal como administrador.' }
Import-Module WebAdministration -ErrorAction Stop
Import-Module IISAdministration -ErrorAction Stop
$machine='MACHINE/WEBROOT/APPHOST'
$appcmd=Join-Path $env:windir 'System32\inetsrv\appcmd.exe'
if (!(Test-Path $appcmd)) {throw 'IIS nao instalado.'}
# Reading these sections fails if the required native extensions are not installed.
$proxy=Get-WebConfigurationProperty -PSPath $machine -Filter 'system.webServer/proxy' -Name enabled
$vars=Get-WebConfigurationProperty -PSPath $machine -Filter 'system.webServer/rewrite/allowedServerVariables' -Name '.'
$cert=Get-Item -LiteralPath "Cert:\LocalMachine\My\$Thumbprint"
if (!$cert.HasPrivateKey -or $cert.NotAfter -le (Get-Date) -or $cert.NotBefore -gt (Get-Date)) {throw 'Certificado LocalMachine/My invalido ou sem chave privada.'}
# Windows certificate DNS name list; accepts exact name or single-label wildcard.
$names=@($cert.DnsNameList | ForEach-Object {$_.Unicode})
$match=$false
foreach ($n in $names) {if ($n -ieq $DnsName -or ($n.StartsWith('*.') -and $DnsName.EndsWith($n.Substring(1),[StringComparison]::OrdinalIgnoreCase) -and ($DnsName.Split('.').Count -eq $n.Split('.').Count))) {$match=$true}}
if (!$match) {throw 'Nome DNS nao consta no certificado.'}
if ($cert.EnhancedKeyUsageList.Count -gt 0 -and !(@($cert.EnhancedKeyUsageList | ForEach-Object {$_.ObjectId.Value}) -contains '1.3.6.1.5.5.7.3.1')) {throw 'Certificado nao permite autenticacao de servidor.'}
if (Test-Path "IIS:\Sites\$Site") {throw 'Ja existe site com esse nome. Nenhum site existente sera alterado; use a configuracao manual para reaproveita-lo.'}
if (Test-Path "IIS:\AppPools\$Site") {throw 'Ja existe application pool com esse nome.'}
$binding="*:${HttpsPort}:$DnsName"
foreach ($b in @(Get-WebBinding -Protocol https)) {
    $s=$b.bindingInformation.Split(':')
    if ($s.Count -ge 3 -and $s[-2] -eq "$HttpsPort" -and ($s[-1] -ieq $DnsName -or !$s[-1])) {throw 'Vinculo HTTPS existente pode conflitar. Revise o IIS antes de continuar.'}
}
if ($Preflight) {Write-Output 'Preflight IIS OK'; exit 0}
if (!(Test-Path (Join-Path $WebRoot 'web.config'))) {throw 'web.config nao preparado.'}
$backup='PCM-antes-'+(Get-Date -Format 'yyyyMMdd-HHmmss')+'-'+[Guid]::NewGuid().ToString('N').Substring(0,8)
& $appcmd add backup $backup
if ($LASTEXITCODE -ne 0) {throw 'Nao foi possivel criar backup da configuracao IIS.'}
Write-Output "Backup IIS: $backup"
# These two settings are server-level. No existing site, binding, certificate or firewall is changed.
Set-WebConfigurationProperty -PSPath $machine -Filter 'system.webServer/proxy' -Name enabled -Value $true
$existing=@((Get-WebConfigurationProperty -PSPath $machine -Filter 'system.webServer/rewrite/allowedServerVariables' -Name '.').Collection | ForEach-Object {$_.name})
if ($existing -notcontains 'HTTP_X_PCM_CLIENT_IP') {Add-WebConfigurationProperty -PSPath $machine -Filter 'system.webServer/rewrite/allowedServerVariables' -Name '.' -Value @{name='HTTP_X_PCM_CLIENT_IP'}}
try {
    New-WebAppPool -Name $Site | Out-Null
    Set-ItemProperty "IIS:\AppPools\$Site" -Name managedRuntimeVersion -Value ''
    New-IISSite -Name $Site -PhysicalPath $WebRoot -BindingInformation $binding -Protocol https -SslFlag Sni -CertificateThumbPrint $Thumbprint -CertStoreLocation 'Cert:\LocalMachine\My' | Out-Null
    Set-ItemProperty "IIS:\Sites\$Site" -Name applicationPool -Value $Site
    Set-WebConfigurationProperty -PSPath $machine -Location $Site -Filter 'system.webServer/security/authentication/anonymousAuthentication' -Name enabled -Value $true
    # The dedicated directory contains only web.config; grant the app pool read/execute.
    & icacls.exe $WebRoot /grant "IIS AppPool\${Site}:(OI)(CI)RX" | Out-Null
    if ($LASTEXITCODE -ne 0) {throw 'Falha na ACL da pasta dedicada.'}
    Start-WebSite -Name $Site
    Write-Output 'Site HTTPS dedicado criado. Teste /healthz com o backend PCM ativo.'
} catch {
    # Never restore global IIS backup automatically: concurrent changes could be lost.
    if (Test-Path "IIS:\Sites\$Site") {Remove-WebSite -Name $Site -Confirm:$false -ErrorAction SilentlyContinue}
    if (Test-Path "IIS:\AppPools\$Site") {Remove-WebAppPool -Name $Site -Confirm:$false -ErrorAction SilentlyContinue}
    Write-Warning "Revise configuracao global do ARR e o backup $backup. Nenhum restore global automatico."
    throw
}
