Unicode true
RequestExecutionLevel user
ManifestDPIAware true
SetCompressor /SOLID lzma

!include "MUI2.nsh"
!include "x64.nsh"

!ifndef InstallId
    !define InstallId "Nudge"
!endif
!define UninstallKey "Software\Microsoft\Windows\CurrentVersion\Uninstall\${InstallId}"

Name "Nudge"
OutFile "${OutputFile}"
InstallDir "$LOCALAPPDATA\Programs\${InstallId}"
VIProductVersion "${Version}.${BuildNumber}"
VIAddVersionKey "ProductName" "Nudge"
VIAddVersionKey "FileDescription" "Nudge Windows Installer"
VIAddVersionKey "FileVersion" "${Version}.${BuildNumber}"
VIAddVersionKey "ProductVersion" "${Version}"
VIAddVersionKey "LegalCopyright" "Copyright Luka Kauzlaric"

!define MUI_ICON "${Payload}\Nudge.ico"
!define MUI_UNICON "${Payload}\Nudge.ico"
!define MUI_WELCOMEPAGE_TEXT "Set up Nudge for your Windows account. You need Python 3.12 or newer with Tcl/Tk support to run Nudge. After installing, open Nudge from the Start menu."
!insertmacro MUI_PAGE_WELCOME
!insertmacro MUI_PAGE_INSTFILES
!insertmacro MUI_PAGE_FINISH
!insertmacro MUI_UNPAGE_CONFIRM
!insertmacro MUI_UNPAGE_INSTFILES
!insertmacro MUI_LANGUAGE "English"

Function .onInit
    ${IfNot} ${IsNativeAMD64}
        MessageBox MB_OK|MB_ICONSTOP "This installer requires an x64 Windows PC." /SD IDOK
        Abort
    ${EndIf}
    IfFileExists "$INSTDIR\Nudge.exe" 0 done
    FindWindow $0 "PanelBeaterTray" "Nudge"
    StrCmp $0 0 done
    MessageBox MB_OK|MB_ICONSTOP "Quit Nudge from its notification-area icon before updating." /SD IDOK
    Abort
    done:
FunctionEnd

Function un.onInit
    FindWindow $0 "PanelBeaterTray" "Nudge"
    StrCmp $0 0 done
    MessageBox MB_OK|MB_ICONSTOP "Quit Nudge from its notification-area icon before uninstalling." /SD IDOK
    Abort
    done:
FunctionEnd

Section
    SetShellVarContext current
    SetOutPath "$INSTDIR"
    File /r "${Payload}\*"
    WriteUninstaller "$INSTDIR\Uninstall.exe"
    CreateShortcut "$SMPROGRAMS\${InstallId}.lnk" "$INSTDIR\Nudge.exe" "" "$INSTDIR\Nudge.exe"
    WriteRegStr HKCU "${UninstallKey}" "DisplayName" "Nudge"
    WriteRegStr HKCU "${UninstallKey}" "DisplayVersion" "${Version}"
    WriteRegStr HKCU "${UninstallKey}" "Publisher" "Luka Kauzlaric"
    WriteRegStr HKCU "${UninstallKey}" "DisplayIcon" "$INSTDIR\Nudge.exe"
    WriteRegStr HKCU "${UninstallKey}" "InstallLocation" "$INSTDIR"
    WriteRegStr HKCU "${UninstallKey}" "UninstallString" '$\"$INSTDIR\Uninstall.exe$\"'
    WriteRegStr HKCU "${UninstallKey}" "URLInfoAbout" "https://github.com/nothing-complex/nudge"
    WriteRegDWORD HKCU "${UninstallKey}" "NoModify" 1
    WriteRegDWORD HKCU "${UninstallKey}" "NoRepair" 1
SectionEnd

Section "Uninstall"
    SetShellVarContext current
    !include "${UninstallFiles}"
    Delete "$INSTDIR\Uninstall.exe"
    Delete "$SMPROGRAMS\${InstallId}.lnk"
    DeleteRegKey HKCU "${UninstallKey}"
    RMDir "$INSTDIR"
SectionEnd
