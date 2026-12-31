Unicode true
!include MUI2.nsh
!include LogicLib.nsh
!include x64.nsh
!include nsDialogs.nsh
!include FileFunc.nsh
!include Sections.nsh
!define NAME "Clickaloud"
!define VERSION "1.0.0 beta 10"
!define KEY "Software\Microsoft\Windows\CurrentVersion\Uninstall\Clickaloud"
Name "${NAME}"
OutFile "${OUT}"
RequestExecutionLevel user
InstallDir "$LOCALAPPDATA\Clickaloud"
SetCompressor /SOLID lzma
BrandingText "${NAME} ${VERSION}"
VIProductVersion "1.0.0.10"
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
!define MUI_WELCOMEPAGE_TITLE "Clickaloud Beta"
!define MUI_WELCOMEPAGE_TEXT "An AI that uses your PC and your browser for you. Type to it or talk to it. It runs on this PC.$\r$\n$\r$\nIt needs:$\r$\n- Windows 10 or 11, 64-bit$\r$\n- about 32 GB of memory, or 16 GB with the smaller AI$\r$\n- a graphics card with 8 GB or more$\r$\n- 40 GB of free space, or 12 GB with the smaller AI$\r$\n$\r$\nSetup gets about 300 MB now. The AI itself is downloaded when you open the app for the first time.$\r$\n$\r$\nUpdating? Your settings and the AI files are kept."
!define MUI_COMPONENTSPAGE_NODESC
!define MUI_INSTFILESPAGE_FINISHHEADER_TEXT "Done"
!define MUI_FINISHPAGE_TITLE "Clickaloud is installed"
!define MUI_FINISHPAGE_TEXT "You find it in the start menu. To remove it, use Installed apps in the Windows settings."
!define MUI_FINISHPAGE_RUN "$INSTDIR\Clickaloud.exe"
!define MUI_FINISHPAGE_RUN_TEXT "Open it now"
!insertmacro MUI_PAGE_WELCOME
!insertmacro MUI_PAGE_COMPONENTS
Page custom ChooseAI ChooseAIDone
!insertmacro MUI_PAGE_INSTFILES
!insertmacro MUI_PAGE_FINISH
!insertmacro MUI_UNPAGE_CONFIRM
!insertmacro MUI_UNPAGE_INSTFILES
!insertmacro MUI_LANGUAGE "English"

Var Shell
Var Update
Var Big
Var Small
Var Place
Var Model
Var Folder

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

!macro RemoveOld FILE TITLE
  ; the exe, shortcuts and uninstall entry of an earlier name. Starting with Windows stays on if it was on.
  Delete "$INSTDIR\${FILE}.exe"
  Delete "$SMPROGRAMS\${TITLE}.lnk"
  Delete "$DESKTOP\${TITLE}.lnk"
  ${If} ${FileExists} "$SMSTARTUP\${TITLE}.lnk"
    Delete "$SMSTARTUP\${TITLE}.lnk"
    CreateShortCut "$SMSTARTUP\Clickaloud.lnk" "$INSTDIR\Clickaloud.exe" "--hidden" "$INSTDIR\Clickaloud.exe" 0
  ${EndIf}
  DeleteRegKey HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\${FILE}"
!macroend


Function ChooseAIDone
  ${NSD_GetText} $Place $Folder
  ${NSD_GetState} $Small $0
  ${If} $0 == ${BST_CHECKED}
    StrCpy $Model "ornith"
  ${Else}
    StrCpy $Model "qwen4"
  ${EndIf}
FunctionEnd

Function ChooseAI
  ${If} ${FileExists} "$INSTDIR\config.json"     ; an update keeps its AI, it can be changed in the settings
    Abort
  ${EndIf}
  !insertmacro MUI_HEADER_TEXT "Choose the AI" "It is downloaded when you open Clickaloud for the first time."
  nsDialogs::Create 1018
  Pop $0
  ${NSD_CreateRadioButton} 0 0 100% 12u "Qwen4 35B (recommended)"
  Pop $Big
  ${NSD_CreateLabel} 14u 13u 95% 18u "Better and smarter overall. 33 GB download. Best with 32 GB of memory and a graphics card with 8 GB or more."
  Pop $0
  ${NSD_CreateRadioButton} 0 38u 100% 12u "Ornith 1.5 9B, 4-bit"
  Pop $Small
  ${NSD_CreateLabel} 14u 51u 95% 18u "Smaller and lighter. About 7 GB download, for PCs with 16 GB of memory. Not as smart, so it makes more mistakes."
  Pop $0
  ${NSD_CreateLabel} 0 80u 100% 10u "Where to keep the AI files, best on an SSD:"
  Pop $0
  ${If} $Folder == ""
    StrCpy $Folder "$INSTDIR\models"
  ${EndIf}
  ${NSD_CreateDirRequest} 0 92u 78% 13u "$Folder"
  Pop $Place
  ${NSD_CreateBrowseButton} 80% 91u 20% 15u "Browse..."
  Pop $0
  ${NSD_OnClick} $0 PickPlace
  ${NSD_CreateLabel} 0 112u 100% 18u "You can change both later, in Settings, AI."
  Pop $0
  ${If} $Model == "ornith"
    ${NSD_Check} $Small
  ${Else}
    ${NSD_Check} $Big
  ${EndIf}
  ${NSD_OnBack} ChooseAIDone            ; also remember it when somebody goes back
  nsDialogs::Show
FunctionEnd

Function PickPlace
  Pop $0
  ${NSD_GetText} $Place $0
  nsDialogs::SelectFolderDialog "Choose a folder for the AI files" "$0"
  Pop $0
  ${If} $0 != error
    ${NSD_SetText} $Place "$0"
  ${EndIf}
FunctionEnd


Section "Clickaloud" main
  SectionIn RO
  !insertmacro FindShell
  DetailPrint "Closing Clickaloud if it is open"
  !insertmacro CloseApp "$INSTDIR\engine\*"
  SetOutPath "$INSTDIR"
  File /r "stage\*.*"
  Delete "$INSTDIR\start.bat"
  !insertmacro RemoveOld "VoiceBrowser" "Voice Browser"
  !insertmacro RemoveOld "SayClick" "SayClick"
  SetOutPath "$INSTDIR\tools"
  File "parts.ps1"
  SetOutPath "$INSTDIR"
  ${If} $Model != ""
    ; the app reads this at its first start. The first two bytes make it a Unicode file, for folder names in any language.
    FileOpen $0 "$INSTDIR\choice.ini" w
    FileWriteUTF16LE /BOM $0 "[ai]$\r$\n"
    FileClose $0
    WriteINIStr "$INSTDIR\choice.ini" "ai" "model" "$Model"
    WriteINIStr "$INSTDIR\choice.ini" "ai" "folder" "$Folder"
  ${EndIf}
  DetailPrint "Getting the parts it needs. This takes a few minutes."
  nsExec::ExecToLog '"$Shell" -NoProfile -ExecutionPolicy Bypass -File "$INSTDIR\tools\parts.ps1" -Target "$INSTDIR"'
  Pop $0
  ${If} $0 != 0
    SetDetailsView show
    DetailPrint "Setup is not finished. The reason is above. Your settings and AI files are untouched."
    MessageBox MB_ICONEXCLAMATION "Clickaloud could not be installed completely. The reason is in the list. Check the internet connection and run Setup again, it goes on from there."
    Abort
  ${EndIf}
  CreateShortCut "$SMPROGRAMS\Clickaloud.lnk" "$INSTDIR\Clickaloud.exe" "" "$INSTDIR\Clickaloud.exe" 0
  WriteUninstaller "$INSTDIR\Uninstall.exe"
  WriteRegStr HKCU "${KEY}" "DisplayName" "${NAME}"
  WriteRegStr HKCU "${KEY}" "DisplayVersion" "${VERSION}"
  WriteRegStr HKCU "${KEY}" "DisplayIcon" "$INSTDIR\Clickaloud.exe"
  WriteRegStr HKCU "${KEY}" "Publisher" "${NAME}"
  WriteRegStr HKCU "${KEY}" "InstallLocation" "$INSTDIR"
  WriteRegStr HKCU "${KEY}" "UninstallString" '"$INSTDIR\Uninstall.exe"'
  WriteRegDWORD HKCU "${KEY}" "NoModify" 1
  WriteRegDWORD HKCU "${KEY}" "NoRepair" 1
SectionEnd

Section "Shortcut on the desktop" desktop
  CreateShortCut "$DESKTOP\Clickaloud.lnk" "$INSTDIR\Clickaloud.exe" "" "$INSTDIR\Clickaloud.exe" 0
SectionEnd

Section /o "Start it with Windows" auto
  CreateShortCut "$SMSTARTUP\Clickaloud.lnk" "$INSTDIR\Clickaloud.exe" "--hidden" "$INSTDIR\Clickaloud.exe" 0
SectionEnd

Section "-open again"
  ${If} $Update == 1                    ; the app started this Setup to update itself
    Exec '"$INSTDIR\Clickaloud.exe"'
  ${EndIf}
SectionEnd

Function .onInit
  ${IfNot} ${RunningX64}
    MessageBox MB_ICONSTOP "Clickaloud needs 64-bit Windows."
    Abort
  ${EndIf}
  ; earlier versions had other names. Their folder holds the AI files, so it stays in use.
  ${If} ${FileExists} "$LOCALAPPDATA\SayClick\gui.py"
    StrCpy $INSTDIR "$LOCALAPPDATA\SayClick"
  ${EndIf}
  ${If} ${FileExists} "$LOCALAPPDATA\VoiceBrowser\gui.py"
    StrCpy $INSTDIR "$LOCALAPPDATA\VoiceBrowser"
  ${EndIf}
  ${GetParameters} $R0
  ClearErrors
  ${GetOptions} $R0 "/UPDATE" $R1
  ${IfNot} ${Errors}
    StrCpy $Update 1
    !insertmacro UnselectSection ${desktop}         ; somebody may have deleted that shortcut on purpose
  ${EndIf}
FunctionEnd

Section "Uninstall"
  ${IfNot} ${FileExists} "$INSTDIR\gui.py"
    MessageBox MB_ICONSTOP "This does not look like the folder of Clickaloud, so nothing was removed."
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
  Delete "$SMPROGRAMS\Clickaloud.lnk"
  Delete "$DESKTOP\Clickaloud.lnk"
  Delete "$SMSTARTUP\Clickaloud.lnk"
  DeleteRegKey HKCU "${KEY}"
  ${If} $1 == "all"
    ExecWait '"$INSTDIR\Clickaloud.exe" --delete-ai-files'       ; also when they are on another drive
  ${EndIf}
  RMDir /r "$INSTDIR\runtime"
  RMDir /r "$INSTDIR\tools"
  RMDir /r "$INSTDIR\look"
  RMDir /r "$INSTDIR\update"
  RMDir /r "$INSTDIR\__pycache__"
  Delete "$INSTDIR\*.py"
  Delete "$INSTDIR\practice.html"
  Delete "$INSTDIR\requirements.txt"
  Delete "$INSTDIR\README.txt"
  Delete "$INSTDIR\LICENSE"
  Delete "$INSTDIR\start.bat"
  Delete "$INSTDIR\Clickaloud.exe"
  Delete "$INSTDIR\Uninstall.exe"
  ${If} $1 == "all"
    RMDir /r "$INSTDIR\engine"
    RMDir /r "$INSTDIR\models"
    RMDir /r "$INSTDIR\brave-profile"
    RMDir /r "$INSTDIR\chrome-profile"
    RMDir /r "$INSTDIR\chromium-profile"
    Delete "$INSTDIR\*.json"
    Delete "$INSTDIR\choice.ini"
    Delete "$INSTDIR\*.txt"
    Delete "$INSTDIR\app.lock"
    Delete "$INSTDIR\*.key"
    Delete "$INSTDIR\*.pid"
  ${EndIf}
  RMDir "$INSTDIR"
SectionEnd
