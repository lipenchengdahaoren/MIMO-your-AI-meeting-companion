[CmdletBinding()]
param(
 [ValidatePattern('^[0-9]+\.[0-9]+$')][string]$Version='1.2',
 [string]$Publisher='MIMO 项目组',
 [switch]$ReuseStage,
 [switch]$TestBuild,
 [string]$OutputDirectory,
 [string]$CertificateThumbprint,
 [string]$SignToolPath
)
$ErrorActionPreference='Stop'
$root=$PSScriptRoot
$stage=Join-Path $root 'work\stage'
if(!$OutputDirectory){$OutputDirectory=Join-Path $root 'dist'}
New-Item -ItemType Directory -Path (Join-Path $root 'work'),$OutputDirectory -Force | Out-Null
$lock=Get-Content -Raw -Encoding utf8 (Join-Path $root 'release-lock.json') | ConvertFrom-Json
foreach($inputFile in $lock.inputs.PSObject.Properties){
 $inputPath=Join-Path $root $inputFile.Name
 if((Get-FileHash -LiteralPath $inputPath -Algorithm SHA256).Hash -ne $inputFile.Value.sha256){throw "输入文件校验失败：$($inputFile.Name)"}
}
Add-Type -AssemblyName System.IO.Compression.FileSystem
$compilerDir=Join-Path $root 'work\tools'
if(!(Test-Path (Join-Path $compilerDir 'nsis-3.13\makensis.exe'))){
 New-Item -ItemType Directory -Path $compilerDir -Force | Out-Null
 [IO.Compression.ZipFile]::ExtractToDirectory((Join-Path $root 'tools\nsis-3.13.zip'),$compilerDir)
}
if(!$ReuseStage -or !(Test-Path (Join-Path $stage 'MIMO.exe.config'))){
 if(Test-Path -LiteralPath $stage){
  $resolvedStage=(Resolve-Path -LiteralPath $stage).Path
  $safeWork=[IO.Path]::GetFullPath((Join-Path $root 'work'))+[IO.Path]::DirectorySeparatorChar
  if(!$resolvedStage.StartsWith($safeWork,[StringComparison]::OrdinalIgnoreCase)){throw '拒绝清理工作目录之外的路径'}
  Remove-Item -LiteralPath $resolvedStage -Recurse -Force
 }
 Write-Host '解压固定版本的程序、运行环境和模型…'
 [IO.Compression.ZipFile]::ExtractToDirectory((Join-Path $root 'inputs\payload-base.zip'),$stage)
}
foreach($file in Get-ChildItem -LiteralPath $stage -File){if($file.Name -notin @('MIMO.exe','MIMO.exe.config','requirements-lock.txt')){Remove-Item -LiteralPath $file.FullName -Force}}
Get-ChildItem -LiteralPath (Join-Path $stage 'src') -File | Where-Object { $_.Extension -eq '.cs' -or $_.Name -eq 'app.manifest' } | ForEach-Object {Remove-Item -LiteralPath $_.FullName -Force}
Copy-Item -Path (Join-Path $root 'app-src\backend\*') -Destination (Join-Path $stage 'backend') -Recurse -Force
Get-ChildItem -LiteralPath (Join-Path $root 'app-src\src') -File | Where-Object { $_.Extension -eq '.xaml' } | ForEach-Object {Copy-Item -LiteralPath $_.FullName -Destination (Join-Path $stage 'src') -Force}
Copy-Item -LiteralPath (Join-Path $root 'assets\mimo.ico') -Destination (Join-Path $stage 'src\mimo.ico') -Force
$shellPath=Join-Path $stage 'src\Shell.xaml'
[IO.File]::WriteAllText($shellPath,([IO.File]::ReadAllText($shellPath).Replace('Text="V1.0"',('Text="V'+$Version+'"'))),[Text.UTF8Encoding]::new($true))
foreach($doc in @('LICENSE.txt','THIRD-PARTY.txt','安装说明.html','安全与签名说明.txt')){Copy-Item -LiteralPath (Join-Path $root ('docs\'+$doc)) -Destination $stage -Force}
Copy-Item -LiteralPath (Join-Path $root 'docs\NSIS-LICENSE.txt') -Destination (Join-Path $stage 'licenses\NSIS-LICENSE.txt') -Force
foreach($unused in @('F5-TTS-LICENSE.txt','Vocos-LICENSE.txt')){$unusedPath=Join-Path $stage ('licenses\'+$unused);if(Test-Path -LiteralPath $unusedPath){Remove-Item -LiteralPath $unusedPath -Force}}
# Runtime inference uses DLL/PYD files; static linker archives and C++ headers are build-only.
Get-ChildItem -LiteralPath (Join-Path $stage 'runtime') -Filter '*.lib' -File -Recurse | ForEach-Object {Remove-Item -LiteralPath $_.FullName -Force}
foreach($relative in @('qa','runtime\Lib\site-packages\torch\include','runtime\Lib\site-packages\torch\share\cmake')){
 $developmentPath=Join-Path $stage $relative
 if(Test-Path -LiteralPath $developmentPath){
  $resolvedDevelopment=(Resolve-Path -LiteralPath $developmentPath).Path
  if(!$resolvedDevelopment.StartsWith($stage+[IO.Path]::DirectorySeparatorChar,[StringComparison]::OrdinalIgnoreCase)){throw '拒绝删除载荷目录之外的路径'}
  Remove-Item -LiteralPath $resolvedDevelopment -Recurse -Force
 }
}
# Keep the original, redistributable MSVC DLLs already supplied by the vendored wheel.
# Placing them beside python.exe also satisfies Torch/ONNX imports on PCs without a global VC install.
foreach($runtimeDll in @('msvcp140.dll','vcomp140.dll')){
 $wheelDll=Join-Path $stage ('runtime\Lib\site-packages\sklearn\.libs\'+$runtimeDll)
 if(!(Test-Path -LiteralPath $wheelDll)){throw "缺少随包的本地 C++ 运行库：$runtimeDll"}
 Copy-Item -LiteralPath $wheelDll -Destination (Join-Path $stage ('runtime\'+$runtimeDll)) -Force
}
$third=Join-Path $stage 'third-party'
New-Item -ItemType Directory -Path $third -Force | Out-Null
if(!(Test-Path (Join-Path $third 'VB-CABLE\VBCABLE_Setup_x64.exe'))){[IO.Compression.ZipFile]::ExtractToDirectory((Join-Path $root 'inputs\VBCABLE_Driver_Pack46.zip'),(Join-Path $third 'VB-CABLE'))}
Copy-Item -LiteralPath (Join-Path $root 'inputs\VBCABLE_Driver_Pack46.zip') -Destination $third -Force
$driver=Join-Path $third 'VB-CABLE\VBCABLE_Setup_x64.exe'
if((Get-FileHash -LiteralPath $driver -Algorithm SHA256).Hash -ne '734C35DFA6D98F48782A451633CEB471166EC70D60482FD89A1123D0EE3C4F41'){throw '原版会议组件校验失败'}
$publisherLiteral=$Publisher.Replace('\','\\').Replace('"','\"').Replace("`r",' ').Replace("`n",' ')
$numericVersion=$Version+'.0.0'
$assembly=@"
using System.Reflection;
[assembly: AssemblyTitle("MIMO")]
[assembly: AssemblyDescription("MIMO - 你的 AI 会议伙伴")]
[assembly: AssemblyCompany("$publisherLiteral")]
[assembly: AssemblyProduct("MIMO")]
[assembly: AssemblyCopyright("Copyright © 2026 $publisherLiteral")]
[assembly: AssemblyVersion("$numericVersion")]
[assembly: AssemblyFileVersion("$numericVersion")]
[assembly: AssemblyInformationalVersion("V$Version")]
"@
$assemblyPath=Join-Path $root 'work\AssemblyInfo.cs'
[IO.File]::WriteAllText($assemblyPath,$assembly,[Text.UTF8Encoding]::new($true))
$manifestPath=Join-Path $root 'work\app.manifest'
$manifest=[IO.File]::ReadAllText((Join-Path $root 'app-src\src\app.manifest'))
$manifest=[regex]::Replace($manifest,'(?<=assemblyIdentity version=")[^"]+',$numericVersion)
[IO.File]::WriteAllText($manifestPath,$manifest,[Text.UTF8Encoding]::new($false))
$framework=Join-Path $env:WINDIR 'Microsoft.NET\Framework64\v4.0.30319'
$references=@('System.Security.dll','WPF\UIAutomationClient.dll','WPF\UIAutomationTypes.dll','System.dll','System.Core.dll','System.Xaml.dll','System.Web.Extensions.dll','System.Net.Http.dll','System.IO.Compression.dll','System.IO.Compression.FileSystem.dll','WPF\WindowsBase.dll','System.Xml.Linq.dll','System.Xml.dll','WPF\PresentationCore.dll','WPF\PresentationFramework.dll') | ForEach-Object { '/r:'+(Join-Path $framework $_) }
$sources=Get-ChildItem -LiteralPath (Join-Path $root 'app-src\src') -Filter '*.cs' | ForEach-Object {$_.FullName}
& (Join-Path $framework 'csc.exe') /nologo /target:winexe /platform:x64 "/win32manifest:$manifestPath" "/win32icon:$(Join-Path $root 'assets\mimo.ico')" "/out:$(Join-Path $stage 'MIMO.exe')" @references @sources $assemblyPath
if($LASTEXITCODE){throw 'MIMO 主程序编译失败'}
if($CertificateThumbprint){& (Join-Path $root 'scripts\sign-file.ps1') -Path (Join-Path $stage 'MIMO.exe') -CertificateThumbprint $CertificateThumbprint -SignToolPath $SignToolPath}
$files=Get-ChildItem -LiteralPath $stage -File -Recurse
$dirs=Get-ChildItem -LiteralPath $stage -Directory -Recurse | Sort-Object @{Expression={$_.FullName.Length};Descending=$true}
$uninstall=New-Object 'Collections.Generic.List[string]'
function Escape-Nsis([string]$value){return $value.Replace('$','$$').Replace('"','$\"')}
foreach($file in $files){$relative=$file.FullName.Substring($stage.Length+1);$uninstall.Add(('Delete "$INSTDIR\'+(Escape-Nsis $relative)+'"'))}
foreach($dir in $dirs){$relative=Escape-Nsis ($dir.FullName.Substring($stage.Length+1));$uninstall.Add(('Delete "$INSTDIR\'+$relative+'\__pycache__\*.pyc"'));$uninstall.Add(('RMDir "$INSTDIR\'+$relative+'\__pycache__"'));$uninstall.Add(('RMDir "$INSTDIR\'+$relative+'"'))}
$uninstall.Add('Delete "$INSTDIR\startup-error.txt"')
[IO.File]::WriteAllLines((Join-Path $root 'work\uninstall-files.nsh'),$uninstall,[Text.UTF8Encoding]::new($true))
$currentPaths=New-Object 'Collections.Generic.HashSet[string]' ([StringComparer]::OrdinalIgnoreCase)
foreach($file in $files){[void]$currentPaths.Add($file.FullName.Substring($stage.Length+1))}
$currentDirs=New-Object 'Collections.Generic.HashSet[string]' ([StringComparer]::OrdinalIgnoreCase)
foreach($dir in $dirs){[void]$currentDirs.Add($dir.FullName.Substring($stage.Length+1))}
$obsolete=New-Object 'Collections.Generic.List[string]'
$obsoleteDirs=New-Object 'Collections.Generic.HashSet[string]' ([StringComparer]::OrdinalIgnoreCase)
$baselineArchive=[IO.Compression.ZipFile]::OpenRead((Join-Path $root 'inputs\payload-base.zip'))
try{foreach($entry in $baselineArchive.Entries){
 if($entry.FullName.EndsWith('/')){continue}
 $relative=$entry.FullName.Replace('/','\')
 if(!$currentPaths.Contains($relative)){
  $obsolete.Add(('Delete "$INSTDIR\'+(Escape-Nsis $relative)+'"'))
  $parent=[IO.Path]::GetDirectoryName($relative)
  while($parent){if(!$currentDirs.Contains($parent)){[void]$obsoleteDirs.Add($parent)};$parent=[IO.Path]::GetDirectoryName($parent)}
 }
}}finally{$baselineArchive.Dispose()}
foreach($dir in ($obsoleteDirs | Sort-Object Length -Descending)){$obsolete.Add(('RMDir "$INSTDIR\'+(Escape-Nsis $dir)+'"'))}
[IO.File]::WriteAllLines((Join-Path $root 'work\obsolete-files.nsh'),$obsolete,[Text.UTF8Encoding]::new($true))
$sizeKB=[int][Math]::Ceiling(($files | Measure-Object -Property Length -Sum).Sum/1024)
$exeName='MIMO-V'+$Version+'-Setup.exe';$appId='MIMO.Desktop'
if($TestBuild){$exeName='MIMO-V'+$Version+'-QA-Setup.exe';$appId='MIMO.Release.QA'}
$outputPath=Join-Path $OutputDirectory $exeName
$defines=@('/V2',"/DROOT=$root","/DPAYLOAD=$stage","/DOUTPUT=$outputPath","/DAPP_VERSION=$Version","/DNUMERIC_VERSION=$numericVersion","/DPUBLISHER=$Publisher","/DAPP_ID=$appId","/DSIZE_KB=$sizeKB")
if($TestBuild){$defines+='/DTEST_BUILD'}
if($CertificateThumbprint){
 $signCommand='powershell.exe -NoProfile -ExecutionPolicy Bypass -File "'+(Join-Path $root 'scripts\sign-file.ps1')+'" -CertificateThumbprint "'+$CertificateThumbprint+'"'
 if($SignToolPath){$signCommand+=' -SignToolPath "'+$SignToolPath+'"'}
 $defines+='/DSIGN_COMMAND='+$signCommand
}
Write-Host '生成标准 Windows 安装向导和卸载程序…'
& (Join-Path $compilerDir 'nsis-3.13\makensis.exe') @defines (Join-Path $root 'installer\MIMO.nsi')
if($LASTEXITCODE){throw 'NSIS 安装包编译失败'}
$signature=Get-AuthenticodeSignature -LiteralPath $outputPath
$hash=(Get-FileHash -LiteralPath $outputPath -Algorithm SHA256).Hash.ToLowerInvariant()
[IO.File]::WriteAllText(($outputPath+'.sha256'),($hash+'  '+$exeName+[Environment]::NewLine),[Text.UTF8Encoding]::new($false))
[ordered]@{product='MIMO';version=$Version;numericVersion=$numericVersion;publisher=$Publisher;installer='NSIS 3.13 Unicode + Modern UI 2';signatureStatus=[string]$signature.Status;sha256=$hash;bytes=(Get-Item $outputPath).Length;payloadFiles=$files.Count;payloadKiB=$sizeKB;testBuild=[bool]$TestBuild} | ConvertTo-Json | Set-Content -LiteralPath (Join-Path $OutputDirectory ($exeName+'.json')) -Encoding utf8
Write-Host "完成：$outputPath"
