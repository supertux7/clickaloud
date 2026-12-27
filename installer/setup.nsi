Unicode true
!include MUI2.nsh
!include LogicLib.nsh
!include x64.nsh
!define NAME "SayClick"
!define VERSION "0.9.1 beta"
!define KEY "Software\Microsoft\Windows\CurrentVersion\Uninstall\SayClick"
Name "${NAME}"
OutFile "${OUT}"
RequestExecutionLevel user
InstallDir "$LOCALAPPDATA\SayClick"
SetCompressor /SOLID lzma
BrandingText "${NAME} ${VERSION}"
VIProductVersion "0.9.1.0"
VIAddVersionKey ProductName "${NAME}"
VIAddVersionKey FileDescription "${NAME} Setup"
VIAddVersionKey FileVersion "${VERSION}"
VIAddVersionKey ProductVersion "${VERSION}"
VIAddVersionKey LegalCopyright ""

!define MUI_ICON "icon.ico"
!define MUI_UNICON "icon.ico"
!define MUI_WELCOMEFINISHPAGE_BITMAP "side.bmp"
!define MUI_UNWELCOMEFINISHPAGE_BITMAP "side.bmp"
!define MUI_HEADERIMAGE
!define MUI_HEADERIMAGE_BITMAP "head.bmp"
!define MUI_HEADERIMAGE_RIGHT
!define MUI_ABORTWARNING
!define MUI_WELCOMEPAGE_TITLE "SayClick Beta"
!define MUI_WELCOMEPAGE_TEXT "An AI that uses your PC and your browser for you. Type to it or talk to it. It runs on this PC.$\r$\n$\r$\nIt needs:$\r$\n- Windows 10 or 11, 64-bit$\r$\n- about 32 GB of memory$\r$\n- a graphics card with 8 GB or more$\r$\n- 40 GB of free space, best on an SSD$\r$\n- Brave, Chrome or Chromium$\r$\n$\r$\nSetup gets about 300 MB now. The AI itself is downloaded when you open the app for the first time.$\r$\n$\r$\nUpdating? Your settings and the AI files are kept."
!define MUI_COMPONENTSPAGE_NODESC
!define MUI_INSTFILESPAGE_FINISHHEADER_TEXT "Done"
!define MUI_FINISHPAGE_TITLE "SayClick is installed"
!define MUI_FINISHPAGE_TEXT "You find it in the start menu. To remove it, use Installed apps in the Windows settings."
!define MUI_FINISHPAGE_RUN "$INSTDIR\SayClick.exe"
!define MUI_FINISHPAGE_RUN_TEXT "Open it now"
!insertmacro MUI_PAGE_WELCOME
!insertmacro MUI_PAGE_COMPONENTS
!insertmacro MUI_PAGE_INSTFILES
!insertmacro MUI_PAGE_FINISH
!insertmacro MUI_UNPAGE_CONFIRM
!insertmacro MUI_UNPAGE_INSTFILES
!insertmacro MUI_LANGUAGE "English"

Var Shell

!macro FindShell
  ; Setup is a 32-bit program, but the 64-bit PowerShell is needed
  StrCpy $Shell "$WINDIR\Sysnative\WindowsPowerShell\v1.0\powershell.exe"
  ${IfNot} ${FileExists} "$Shell"
    StrCpy $Shell "$WINDIR\System32\WindowsPowerShell\v1.0\powershell.exe"
  ${EndIf}
!macroend

!macro CloseApp OTHER
  ; an open copy would keep its files locked. Only programs from our own folder are closed. The engine may stay:
  ; another program can be using it, and the app cleans up its own one at the next start.
  nsExec::Exec '"$Shell" -NoProfile -ExecutionPolicy Bypass -Command "Get-Process | Where-Object { $$_.Path -like \"$INSTDIR\*\" -and $$_.Path -notlike \"${OTHER}\" } | Stop-Process -Force; Start-Sleep 1"'
  Pop $0
!macroend

Function .onInit
  ${IfNot} ${RunningX64}
    MessageBox MB_ICONSTOP "SayClick needs 64-bit Windows."
    Abort
  ${EndIf}
  ; before 0.9.1 the app was called Voice Browser. That folder holds the AI files, so it stays in use.
  ${If} ${FileExists} "$LOCALAPPDATA\VoiceBrowser\gui.py"
    StrCpy $INSTDIR "$LOCALAPPDATA\VoiceBrowser"
  ${EndIf}
FunctionEnd

Section "SayClick" main
  SectionIn RO
  !insertmacro FindShell
  DetailPrint "Closing SayClick if it is open"
  !insertmacro CloseApp "$INSTDIR\engine\*"
  SetOutPath "$INSTDIR"
  File /r "stage\*.*"
  Delete "$INSTDIR\start.bat"
  Delete "$INSTDIR\VoiceBrowser.exe"
  Delete "$SMPROGRAMS\Voice Browser.lnk"
  Delete "$DESKTOP\Voice Browser.lnk"
  ${If} ${FileExists} "$SMSTARTUP\Voice Browser.lnk"
    Delete "$SMSTARTUP\Voice Browser.lnk"
    CreateShortCut "$SMSTARTUP\SayClick.lnk" "$INSTDIR\SayClick.exe" "--hidden" "$INSTDIR\SayClick.exe" 0
  ${EndIf}
  DeleteRegKey HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\VoiceBrowser"
  SetOutPath "$INSTDIR\tools"
  File "parts.ps1"
  SetOutPath "$INSTDIR"
  DetailPrint "Getting the parts it needs. This takes a few minutes."
  nsExec::ExecToLog '"$Shell" -NoProfile -ExecutionPolicy Bypass -File "$INSTDIR\tools\parts.ps1" -Target "$INSTDIR"'
  Pop $0
  ${If} $0 != 0
    SetDetailsView show
    DetailPrint "Setup is not finished. The reason is above. Your settings and AI files are untouched."
    MessageBox MB_ICONEXCLAMATION "SayClick could not be installed completely. The reason is in the list. Check the internet connection and run Setup again, it goes on from there."
    Abort
  ${EndIf}
  CreateShortCut "$SMPROGRAMS\SayClick.lnk" "$INSTDIR\SayClick.exe" "" "$INSTDIR\SayClick.exe" 0
  WriteUninstaller "$INSTDIR\Uninstall.exe"
  WriteRegStr HKCU "${KEY}" "DisplayName" "${NAME}"
  WriteRegStr HKCU "${KEY}" "DisplayVersion" "${VERSION}"
  WriteRegStr HKCU "${KEY}" "DisplayIcon" "$INSTDIR\SayClick.exe"
  WriteRegStr HKCU "${KEY}" "Publisher" "${NAME}"
  WriteRegStr HKCU "${KEY}" "InstallLocation" "$INSTDIR"
  WriteRegStr HKCU "${KEY}" "UninstallString" '"$INSTDIR\Uninstall.exe"'
  WriteRegDWORD HKCU "${KEY}" "NoModify" 1
  WriteRegDWORD HKCU "${KEY}" "NoRepair" 1
SectionEnd

Section "Shortcut on the desktop" desktop
  CreateShortCut "$DESKTOP\SayClick.lnk" "$INSTDIR\SayClick.exe" "" "$INSTDIR\SayClick.exe" 0
SectionEnd

Section /o "Start it with Windows" auto
  CreateShortCut "$SMSTARTUP\SayClick.lnk" "$INSTDIR\SayClick.exe" "--hidden" "$INSTDIR\SayClick.exe" 0
SectionEnd

Section "Uninstall"
  ${IfNot} ${FileExists} "$INSTDIR\gui.py"
    MessageBox MB_ICONSTOP "This does not look like the folder of SayClick, so nothing was removed."
    Abort
  ${EndIf}
  !insertmacro FindShell
  StrCpy $1 "keep"
  MessageBox MB_YESNO|MB_ICONQUESTION|MB_DEFBUTTON2 "Also delete the AI files (33 GB), your settings and what it learned? This can't be undone.$\r$\n$\r$\nNo keeps them for the next time." /SD IDNO IDNO +2
  StrCpy $1 "all"
  ${If} $1 == "all"
    !insertmacro CloseApp "nothing"
  ${Else}
    !insertmacro CloseApp "$INSTDIR\engine\*"
  ${EndIf}
  Delete "$SMPROGRAMS\SayClick.lnk"
  Delete "$DESKTOP\SayClick.lnk"
  Delete "$SMSTARTUP\SayClick.lnk"
  DeleteRegKey HKCU "${KEY}"
  ${If} $1 == "all"
    ExecWait '"$INSTDIR\SayClick.exe" --delete-ai-files'       ; also when they are on another drive
  ${EndIf}
  RMDir /r "$INSTDIR\runtime"
  RMDir /r "$INSTDIR\tools"
  RMDir /r "$INSTDIR\look"
  RMDir /r "$INSTDIR\__pycache__"
  Delete "$INSTDIR\*.py"
  Delete "$INSTDIR\practice.html"
  Delete "$INSTDIR\requirements.txt"
  Delete "$INSTDIR\README.txt"
  Delete "$INSTDIR\LICENSE"
  Delete "$INSTDIR\start.bat"
  Delete "$INSTDIR\SayClick.exe"
  Delete "$INSTDIR\Uninstall.exe"
  ${If} $1 == "all"
    RMDir /r "$INSTDIR\engine"
    RMDir /r "$INSTDIR\models"
    RMDir /r "$INSTDIR\brave-profile"
    RMDir /r "$INSTDIR\chrome-profile"
    RMDir /r "$INSTDIR\chromium-profile"
    Delete "$INSTDIR\*.json"
    Delete "$INSTDIR\*.txt"
    Delete "$INSTDIR\app.lock"
    Delete "$INSTDIR\*.key"
    Delete "$INSTDIR\*.pid"
  ${EndIf}
  RMDir "$INSTDIR"
SectionEnd
