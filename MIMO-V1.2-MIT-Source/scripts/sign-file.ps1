[CmdletBinding()]
param([Parameter(Mandatory)][string]$Path,[Parameter(Mandatory)][string]$CertificateThumbprint,[string]$SignToolPath)
$ErrorActionPreference='Stop'
if(!$SignToolPath){$tool=Get-Command signtool.exe -ErrorAction SilentlyContinue;if(!$tool){throw '需要 Windows SDK 的 SignTool。请传入 -SignToolPath；本脚本不创建自签名证书。'};$SignToolPath=$tool.Source}
& $SignToolPath sign /sha1 $CertificateThumbprint /fd SHA256 /tr https://timestamp.digicert.com /td SHA256 $Path
if($LASTEXITCODE){throw 'Authenticode 签名失败'}
& $SignToolPath verify /pa $Path
if($LASTEXITCODE){throw '签名验证失败'}
