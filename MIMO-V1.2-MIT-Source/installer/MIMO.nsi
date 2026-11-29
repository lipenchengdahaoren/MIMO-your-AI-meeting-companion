; -*- coding: utf-8 -*-
Unicode true
!include MUI2.nsh
!include LogicLib.nsh
!include FileFunc.nsh
!include nsDialogs.nsh
!include x64.nsh
!include WinVer.nsh
!ifndef ROOT
 !error "Use build.ps1; ROOT is required"
!endif
!ifndef APP_ID
 !define APP_ID "MIMO.Desktop"
!endif
!define APP_KEY "Software\${APP_ID}"
!define UNINSTALL_KEY "Software\Microsoft\Windows\CurrentVersion\Uninstall\${APP_ID}"
!ifdef TEST_BUILD
 !define DESKTOP_LINK "$INSTDIR\qa-desktop\MIMO.lnk"
 !define MENU_DIR "$INSTDIR\qa-startmenu\MIMO"
!else
 !define DESKTOP_LINK "$DESKTOP\MIMO.lnk"
 !define MENU_DIR "$SMPROGRAMS\MIMO"
!endif
Name "MIMO"
SetFont "Microsoft YaHei UI" 9
Caption "MIMO V${APP_VERSION} 安装"
OutFile "${OUTPUT}"
InstallDir "$LOCALAPPDATA\Programs\MIMO"
InstallDirRegKey HKCU "${APP_KEY}" "InstallDir"
RequestExecutionLevel user
ManifestDPIAware true
CRCCheck force
!ifdef TEST_BUILD
 SetCompressor zlib
 SetCompress off
!else
 SetCompressor /SOLID lzma
 SetCompressorDictSize 32
!endif
SetDatablockOptimize on
ShowInstDetails nevershow
ShowUninstDetails nevershow
BrandingText "MIMO · 你的 AI 会议伙伴"
VIProductVersion "${NUMERIC_VERSION}"
VIAddVersionKey /LANG=2052 "ProductName" "MIMO"
VIAddVersionKey /LANG=2052 "CompanyName" "${PUBLISHER}"
VIAddVersionKey /LANG=2052 "FileDescription" "MIMO V${APP_VERSION} 安装与卸载程序"
VIAddVersionKey /LANG=2052 "ProductVersion" "V${APP_VERSION}"
VIAddVersionKey /LANG=2052 "FileVersion" "${NUMERIC_VERSION}"
VIAddVersionKey /LANG=2052 "LegalCopyright" "Copyright © 2026 ${PUBLISHER}"
!ifdef SIGN_COMMAND
 !uninstfinalize '${SIGN_COMMAND} -Path "%1"' = 0
 !finalize '${SIGN_COMMAND} -Path "%1"' = 0
!endif
!define MUI_ICON "${ROOT}\assets\mimo.ico"
!define MUI_UNICON "${ROOT}\assets\mimo.ico"
!define MUI_ABORTWARNING
!define MUI_HEADERIMAGE
!define MUI_HEADERIMAGE_BITMAP "${ROOT}\assets\header.bmp"
!define MUI_WELCOMEFINISHPAGE_BITMAP "${ROOT}\assets\wizard.bmp"
!define MUI_LICENSEPAGE_CHECKBOX
!define MUI_LICENSEPAGE_TEXT_TOP "请阅读 MIMO 使用许可说明，勾选同意后继续。第三方组件的许可证随程序保留。"
!define MUI_DIRECTORYPAGE_TEXT_TOP "选择 MIMO 安装位置。安装后从桌面或开始菜单中的“MIMO”打开程序，无需再次运行安装包。"
Page custom MaintenanceShow MaintenanceLeave
!insertmacro MUI_PAGE_LICENSE "${ROOT}\docs\LICENSE.txt"
!define MUI_PAGE_CUSTOMFUNCTION_LEAVE DirectoryLeave
!insertmacro MUI_PAGE_DIRECTORY
Page custom OptionsShow OptionsLeave
!insertmacro MUI_PAGE_INSTFILES
!define MUI_FINISHPAGE_TITLE "MIMO 已安装完成"
!define MUI_FINISHPAGE_TEXT "以后从桌面或开始菜单打开“MIMO”，无需重新安装。$\r$\n$\r$\n会议麦克风选 CABLE Output；MIMO 输出选 CABLE Input。组件安装如提示重启，请按提示操作。"
!define MUI_FINISHPAGE_RUN
!define MUI_FINISHPAGE_RUN_TEXT "打开 MIMO"
!define MUI_FINISHPAGE_RUN_FUNCTION LaunchMimo
!insertmacro MUI_PAGE_FINISH
UninstPage custom un.OptionsShow un.OptionsLeave
!insertmacro MUI_UNPAGE_INSTFILES
!define MUI_FINISHPAGE_TITLE "MIMO 已卸载"
!define MUI_FINISHPAGE_TEXT "已移除 MIMO 程序、快捷方式和应用注册表项。$\r$\n$\r$\n共享的会议发言组件不会自动删除，避免影响其他软件。"
!insertmacro MUI_UNPAGE_FINISH
!insertmacro MUI_LANGUAGE "SimpChinese"
Var ExistingDir
Var ExistingVersion
Var MaintenanceDialog
Var OpenRadio
Var RepairRadio
Var RemoveRadio
Var OptionsDialog
Var DriverCheckbox
Var InstallDriver
Var NoDriver
Var RemoveData
Var RemoveDataCheckbox
Var RegisteredDir
Var Parameters
Var IsRepair

Function .onInit
 SetShellVarContext current
 SetRegView 64
 ${IfNot} ${RunningX64}
  MessageBox MB_OK|MB_ICONSTOP "MIMO V1.0 需要 64 位 Windows 10 或 Windows 11（Intel / AMD）。"
  Abort
 ${EndIf}
 ${IfNot} ${AtLeastWin10}
  MessageBox MB_OK|MB_ICONSTOP "MIMO V1.0 需要 Windows 10 或 Windows 11。"
  Abort
 ${EndIf}
 ReadRegDWORD $0 HKLM "SOFTWARE\Microsoft\NET Framework Setup\NDP\v4\Full" "Release"
 ${If} $0 < 528040
  MessageBox MB_OK|MB_ICONSTOP "此电脑需要 .NET Framework 4.8。请先通过 Windows 更新补齐系统组件，再安装 MIMO。"
  Abort
 ${EndIf}
 StrCpy $InstallDriver 1
 StrCpy $RemoveData 0
 StrCpy $IsRepair 0
 ${GetParameters} $Parameters
 ${GetOptions} $Parameters "/NODRIVER" $0
 ${IfNot} ${Errors}
  StrCpy $NoDriver 1
 ${EndIf}
 ClearErrors
 ${GetOptions} $Parameters "/REPAIR" $0
 ${IfNot} ${Errors}
  StrCpy $IsRepair 1
 ${EndIf}
 ClearErrors
 ReadRegStr $ExistingDir HKCU "${APP_KEY}" "InstallDir"
 ReadRegStr $ExistingVersion HKCU "${UNINSTALL_KEY}" "DisplayVersion"
 IfSilent 0 interactive
  ${If} $ExistingVersion == "${APP_VERSION}"
  ${AndIf} $IsRepair != 1
   IfFileExists "$ExistingDir\MIMO.exe" 0 interactive
    SetErrorLevel 0
    Quit
  ${EndIf}
 interactive:
FunctionEnd

Function MaintenanceShow
 ${If} $ExistingVersion != "${APP_VERSION}"
  Abort
 ${EndIf}
 ${If} $IsRepair == 1
  StrCpy $INSTDIR $ExistingDir
  Abort
 ${EndIf}
 !insertmacro MUI_HEADER_TEXT "MIMO 已经安装" "日常使用直接打开 MIMO，只有修复或卸载才需要安装器。"
 nsDialogs::Create 1018
 Pop $MaintenanceDialog
 ${NSD_CreateLabel} 0 0 100% 30u "此电脑已经安装 MIMO V${APP_VERSION}。请选择要执行的操作："
 Pop $0
 ${NSD_CreateRadioButton} 0 38u 100% 18u "打开 MIMO（推荐）"
 Pop $OpenRadio
 ${NSD_CreateRadioButton} 0 66u 100% 18u "修复安装，保留我的记录、设置和声音"
 Pop $RepairRadio
 ${NSD_CreateRadioButton} 0 94u 100% 18u "卸载 MIMO"
 Pop $RemoveRadio
 IfFileExists "$ExistingDir\MIMO.exe" 0 missingExe
  ${NSD_Check} $OpenRadio
  Goto maintenanceReady
 missingExe:
  EnableWindow $OpenRadio 0
  ${NSD_Check} $RepairRadio
 maintenanceReady:
 nsDialogs::Show
FunctionEnd
Function MaintenanceLeave
 ${NSD_GetState} $OpenRadio $0
 ${If} $0 == ${BST_CHECKED}
  !ifdef TEST_BUILD
   ExecShell "open" "$ExistingDir\MIMO.exe" "--qa"
  !else
   ExecShell "open" "$ExistingDir\MIMO.exe"
  !endif
  Quit
 ${EndIf}
 ${NSD_GetState} $RemoveRadio $0
 ${If} $0 == ${BST_CHECKED}
  IfFileExists "$ExistingDir\Uninstall.exe" 0 noUninstaller
   ExecShell "open" "$ExistingDir\Uninstall.exe"
   Quit
  noUninstaller:
   MessageBox MB_OK|MB_ICONEXCLAMATION "卸载程序缺失，请先选择修复安装。"
   Abort
 ${EndIf}
 StrCpy $IsRepair 1
 StrCpy $INSTDIR $ExistingDir
FunctionEnd

Function DirectoryLeave
 ${NSD_GetText} $mui.DirectoryPage.Directory $INSTDIR
 Call ValidateDirectory
FunctionEnd
Function ValidateDirectory
 StrCpy $8 "$INSTDIR"
 System::Call 'kernel32::GetFullPathNameW(w r8, i ${NSIS_MAX_STRLEN}, w .r7, p 0) i .r6'
 ${If} $6 == 0
 ${OrIf} $6 >= ${NSIS_MAX_STRLEN}
  MessageBox MB_OK|MB_ICONSTOP "安装目录无效或过长，请选择一个较短的完整路径。"
  Abort
 ${EndIf}
 StrCpy $INSTDIR "$7"
 StrCpy $6 "$INSTDIR" 1 -1
 ${If} $6 == "\"
  StrCpy $INSTDIR "$INSTDIR" -1
 ${EndIf}
 ${If} $IsRepair == 1
 ${AndIf} $INSTDIR != $ExistingDir
  MessageBox MB_OK|MB_ICONEXCLAMATION "修复安装请使用原安装目录：$ExistingDir"
  Abort
 ${EndIf}
 ${GetRoot} "$INSTDIR" $0
 ${If} $INSTDIR == $0
 ${OrIf} $INSTDIR == "$WINDIR"
 ${OrIf} $INSTDIR == "$SYSDIR"
 ${OrIf} $INSTDIR == "$LOCALAPPDATA"
 ${OrIf} $INSTDIR == "$DESKTOP"
 ${OrIf} $INSTDIR == "$DOCUMENTS"
 ${OrIf} $INSTDIR == "$PROGRAMFILES64"
 ${OrIf} $INSTDIR == "$PROGRAMFILES32"
  MessageBox MB_OK|MB_ICONSTOP "请选择专用于 MIMO 的子文件夹，不要选择磁盘根目录或系统/文档根目录。"
  Abort
 ${EndIf}
 IfFileExists "$INSTDIR\mimo-release.ini" validDirectory
 IfFileExists "$INSTDIR\MIMO.exe" 0 checkEmpty
 IfFileExists "$INSTDIR\src\Shell.xaml" validDirectory
 checkEmpty:
 ClearErrors
 FindFirst $0 $1 "$INSTDIR\*"
 IfErrors validDirectory
 loopDirectory:
  ${If} $1 == ""
   FindClose $0
   Goto validDirectory
  ${EndIf}
  ${If} $1 != "."
  ${AndIf} $1 != ".."
   FindClose $0
   MessageBox MB_OK|MB_ICONSTOP "此文件夹已有其他文件。请选择空文件夹，或 MIMO 原安装目录。"
   Abort
  ${EndIf}
  FindNext $0 $1
  IfErrors emptyDirectory
  Goto loopDirectory
 emptyDirectory:
 FindClose $0
 Goto validDirectory
 validDirectory:
 ClearErrors
 CreateDirectory "$INSTDIR"
 GetTempFileName $0 "$INSTDIR"
 ${If} ${Errors}
  MessageBox MB_OK|MB_ICONSTOP "没有此目录的写入权限。请选择当前账户可写入的文件夹，例如默认安装位置。"
  Abort
 ${EndIf}
 Delete $0
FunctionEnd

Function OptionsShow
 !insertmacro MUI_HEADER_TEXT "首次会议发言设置" "所需组件已随包携带，不会另行下载。"
 nsDialogs::Create 1018
 Pop $OptionsDialog
 ${NSD_CreateLabel} 0 0 100% 34u "安装 MIMO 后，你可以直接输入文字发言。让会议对方听见，还需要电脑上的会议发言组件。"
 Pop $0
 ${NSD_CreateCheckbox} 0 46u 100% 28u "安装会议发言组件（首次使用推荐，需要管理员授权）"
 Pop $DriverCheckbox
 ReadRegStr $0 HKLM "SYSTEM\CurrentControlSet\Services\VBAudioVACMME" "ImagePath"
 ${If} $0 != ""
  ${NSD_Uncheck} $DriverCheckbox
  EnableWindow $DriverCheckbox 0
  ${NSD_SetText} $DriverCheckbox "已检测到会议发言组件，无需重复安装"
  StrCpy $InstallDriver 0
 ${Else}
  ${NSD_Check} $DriverCheckbox
 ${EndIf}
 ${NSD_CreateLabel} 0 90u 100% 62u "如果安装组件，请在随后出现的官方安装窗口中完成操作，并按提示重启电脑。以后打开 MIMO 不会重复安装。$\r$\n$\r$\n暂不安装也可使用本机试听，稍后可在 MIMO 设置中补装。"
 Pop $0
 nsDialogs::Show
FunctionEnd
Function OptionsLeave
 ${NSD_GetState} $DriverCheckbox $InstallDriver
FunctionEnd

Function CheckNotRunning
 !ifndef TEST_BUILD
  retryRunning:
  System::Call 'kernel32::OpenMutexW(i 0x100000, i 0, w "Local\MIMO.Desktop.Running") p.r0'
  ${If} $0 != 0
   System::Call 'kernel32::CloseHandle(p r0)'
   IfSilent silentRunning
   MessageBox MB_RETRYCANCEL|MB_ICONINFORMATION "请先关闭 MIMO，再继续安装。" IDRETRY retryRunning
   Abort
   silentRunning:
    SetErrorLevel 32
    Abort
  ${EndIf}
 !endif
FunctionEnd

Section "MIMO" MainSection
 Call CheckNotRunning
 Call ValidateDirectory
 IfFileExists "$INSTDIR\MIMO.exe" 0 skipObsolete
  !include "${ROOT}\work\obsolete-files.nsh"
 skipObsolete:
 SetOutPath "$INSTDIR"
 ClearErrors
 File /r "${PAYLOAD}\*"
 ${If} ${Errors}
  SetErrorLevel 2
  Abort "程序文件写入未完成，请关闭 MIMO 并检查安装目录权限后重试。"
 ${EndIf}
 WriteINIStr "$INSTDIR\mimo-release.ini" "MIMO" "AppId" "${APP_ID}"
 WriteINIStr "$INSTDIR\mimo-release.ini" "MIMO" "InstallDir" "$INSTDIR"
 WriteINIStr "$INSTDIR\mimo-release.ini" "MIMO" "Version" "${APP_VERSION}"
 ClearErrors
 WriteUninstaller "$INSTDIR\Uninstall.exe"
 ${If} ${Errors}
  SetErrorLevel 2
  Abort "卸载程序写入失败，安装未完成。请检查目录权限或磁盘空间后重试。"
 ${EndIf}
 !ifdef TEST_BUILD
  CreateDirectory "$INSTDIR\qa-desktop"
 !endif
 CreateDirectory "${MENU_DIR}"
 CreateShortcut "${DESKTOP_LINK}" "$INSTDIR\MIMO.exe" "" "$INSTDIR\MIMO.exe" 0
 CreateShortcut "${MENU_DIR}\MIMO.lnk" "$INSTDIR\MIMO.exe" "" "$INSTDIR\MIMO.exe" 0
 CreateShortcut "${MENU_DIR}\卸载 MIMO.lnk" "$INSTDIR\Uninstall.exe" "" "$INSTDIR\MIMO.exe" 0
 WriteRegStr HKCU "${APP_KEY}" "InstallDir" "$INSTDIR"
 WriteRegStr HKCU "${UNINSTALL_KEY}" "DisplayName" "MIMO"
 WriteRegStr HKCU "${UNINSTALL_KEY}" "DisplayVersion" "${APP_VERSION}"
 WriteRegStr HKCU "${UNINSTALL_KEY}" "Publisher" "${PUBLISHER}"
 WriteRegStr HKCU "${UNINSTALL_KEY}" "DisplayIcon" '"$INSTDIR\MIMO.exe",0'
 WriteRegStr HKCU "${UNINSTALL_KEY}" "InstallLocation" "$INSTDIR"
 WriteRegStr HKCU "${UNINSTALL_KEY}" "UninstallString" '"$INSTDIR\Uninstall.exe"'
 WriteRegStr HKCU "${UNINSTALL_KEY}" "QuietUninstallString" '"$INSTDIR\Uninstall.exe" /S'
 WriteRegDWORD HKCU "${UNINSTALL_KEY}" "NoModify" 1
 WriteRegDWORD HKCU "${UNINSTALL_KEY}" "NoRepair" 1
 WriteRegDWORD HKCU "${UNINSTALL_KEY}" "VersionMajor" 1
 WriteRegDWORD HKCU "${UNINSTALL_KEY}" "VersionMinor" 0
 WriteRegDWORD HKCU "${UNINSTALL_KEY}" "EstimatedSize" ${SIZE_KB}
 IfSilent skipDriver
 ${If} $InstallDriver == 1
 ${AndIf} $NoDriver != 1
  !ifndef TEST_BUILD
   DetailPrint "正在打开会议发言组件的安装窗口…"
   ExecShellWait "runas" "$INSTDIR\third-party\VB-CABLE\VBCABLE_Setup_x64.exe" "" SW_SHOWNORMAL $0
   ${If} ${Errors}
    MessageBox MB_OK|MB_ICONINFORMATION "MIMO 已安装。会议发言组件尚未完成安装，你可以稍后从 MIMO 设置中继续。"
   ${EndIf}
  !endif
 ${EndIf}
 skipDriver:
 SetErrorLevel 0
SectionEnd

Function LaunchMimo
 SetOutPath "$INSTDIR"
 !ifdef TEST_BUILD
  ExecShell "open" "$INSTDIR\MIMO.exe" "--qa"
 !else
  ExecShell "open" "$INSTDIR\MIMO.exe"
 !endif
FunctionEnd

Function un.onInit
 SetShellVarContext current
 SetRegView 64
 StrCpy $RemoveData 0
 ReadINIStr $0 "$INSTDIR\mimo-release.ini" "MIMO" "AppId"
 ReadINIStr $1 "$INSTDIR\mimo-release.ini" "MIMO" "InstallDir"
 GetFullPathName $2 "$INSTDIR"
 ${If} $0 != "${APP_ID}"
 ${OrIf} $1 != $2
  MessageBox MB_OK|MB_ICONSTOP "无法确认 MIMO 安装目录。为保护你的文件，已停止卸载。"
  SetErrorLevel 2
  Abort
 ${EndIf}
 !ifndef TEST_BUILD
  System::Call 'kernel32::OpenMutexW(i 0x100000, i 0, w "Local\MIMO.Desktop.Running") p.r0'
  ${If} $0 != 0
   System::Call 'kernel32::CloseHandle(p r0)'
   IfSilent unSilentRunning
   MessageBox MB_OK|MB_ICONINFORMATION "请先关闭 MIMO，再从“设置 - 应用”中卸载。"
   SetErrorLevel 32
   Abort
   unSilentRunning:
    SetErrorLevel 32
    Abort
  ${EndIf}
 !endif
FunctionEnd
Function un.OptionsShow
 !insertmacro MUI_HEADER_TEXT "卸载 MIMO" "删除程序，或一并清理你的个人资料。"
 nsDialogs::Create 1018
 Pop $0
 ${NSD_CreateLabel} 0 0 100% 42u "将删除 MIMO 程序、桌面与开始菜单快捷方式，以及 MIMO 的应用注册表项。"
 Pop $0
 ${NSD_CreateCheckbox} 0 50u 100% 38u "同时删除我的设置、发言记录、本人声音和已保存的 API Key"
 Pop $RemoveDataCheckbox
 !ifdef TEST_BUILD
  EnableWindow $RemoveDataCheckbox 0
 !endif
 ${NSD_CreateLabel} 0 100u 100% 62u "不勾选会保留个人资料，重新安装后可继续使用。$\r$\n$\r$\n共享的会议发言组件不会自动卸载；如不再需要，可单独从系统应用列表中移除。"
 Pop $0
 nsDialogs::Show
FunctionEnd
Function un.OptionsLeave
 ${NSD_GetState} $RemoveDataCheckbox $RemoveData
FunctionEnd
Section "Uninstall"
 ${If} $RemoveData == 1
  !ifndef TEST_BUILD
   ExecWait '"$INSTDIR\MIMO.exe" --remove-user-data' $0
   ${If} $0 != 0
    MessageBox MB_OK|MB_ICONEXCLAMATION "个人资料目录无法完整清理（可能含链接或被占用）。程序将继续卸载，请稍后检查 %LOCALAPPDATA%\MIMO-WPF。"
   ${EndIf}
  !endif
 ${EndIf}
 ReadRegStr $RegisteredDir HKCU "${APP_KEY}" "InstallDir"
 ${If} $RegisteredDir == $INSTDIR
  Delete "${DESKTOP_LINK}"
  Delete "${MENU_DIR}\MIMO.lnk"
  Delete "${MENU_DIR}\卸载 MIMO.lnk"
  RMDir "${MENU_DIR}"
 ${EndIf}
 !ifdef TEST_BUILD
  RMDir "$INSTDIR\qa-desktop"
  RMDir "$INSTDIR\qa-startmenu"
 !endif
 !include "${ROOT}\work\obsolete-files.nsh"
 !include "${ROOT}\work\uninstall-files.nsh"
 Delete "$INSTDIR\mimo-release.ini"
 ${If} $RegisteredDir == $INSTDIR
  DeleteRegKey HKCU "${UNINSTALL_KEY}"
  DeleteRegKey HKCU "${APP_KEY}"
 ${EndIf}
 Delete "$INSTDIR\Uninstall.exe"
 RMDir "$INSTDIR"
 SetErrorLevel 0
SectionEnd
