Unicode true
Name "Cue"
OutFile "..\installer-output\CueSetup.exe"
InstallDir "$LOCALAPPDATA\Programs\Cue"
RequestExecutionLevel user
SetCompressor /SOLID lzma

!include "MUI2.nsh"
!define MUI_ABORTWARNING
!define MUI_ICON "..\Cue.ico"
!define MUI_UNICON "..\Cue.ico"
!define MUI_WELCOMEPAGE_TITLE "Cue for Windows"
!define MUI_WELCOMEPAGE_TEXT "Your schedule, reminders and alarms in one desktop app.$\r$\n$\r$\nCue installs for your Windows account. After signing in, it can keep scheduled alarms ready while the app runs in the notification area."
!define MUI_FINISHPAGE_TITLE "Cue is ready"
!define MUI_FINISHPAGE_TEXT "Open Cue, sign in and allow notifications. Cue can stay in the notification area so saved alarms can ring while your computer is on."
!define MUI_FINISHPAGE_RUN_TEXT "Open Cue now"
!define MUI_FINISHPAGE_RUN "$INSTDIR\Cue.exe"
!insertmacro MUI_PAGE_WELCOME
!insertmacro MUI_PAGE_COMPONENTS
!insertmacro MUI_PAGE_INSTFILES
!insertmacro MUI_PAGE_FINISH
!insertmacro MUI_UNPAGE_CONFIRM
!insertmacro MUI_UNPAGE_INSTFILES
!insertmacro MUI_LANGUAGE "English"

Section "Cue" Main
  SectionIn RO
  ; WebView2 is shared by Windows apps. Install only when no runtime is registered.
  ReadRegStr $0 HKCU "Software\Microsoft\EdgeUpdate\Clients\{F3017226-FE2A-4295-8BDF-00C3A9A7E4C5}" "pv"
  StrCmp $0 "" check_machine
  StrCmp $0 "0.0.0.0" check_machine runtime_ready
  check_machine:
  ReadRegStr $0 HKLM "Software\WOW6432Node\Microsoft\EdgeUpdate\Clients\{F3017226-FE2A-4295-8BDF-00C3A9A7E4C5}" "pv"
  StrCmp $0 "" install_runtime
  StrCmp $0 "0.0.0.0" install_runtime runtime_ready
  install_runtime:
  InitPluginsDir
  SetOutPath "$PLUGINSDIR"
  File /oname=WebView2Setup.exe "WebView2Setup.exe"
  ExecWait '"$PLUGINSDIR\WebView2Setup.exe" /silent /install' $1
  IntCmp $1 0 runtime_ready
  MessageBox MB_ICONSTOP "The Windows web view could not be installed. Check your internet connection and retry Cue setup."
  Abort
  runtime_ready:
  SetOutPath "$INSTDIR"
  File "..\publish\Cue.exe"
  WriteUninstaller "$INSTDIR\Uninstall.exe"
  CreateDirectory "$SMPROGRAMS\Cue"
  CreateShortcut "$SMPROGRAMS\Cue\Cue.lnk" "$INSTDIR\Cue.exe"
  CreateShortcut "$SMPROGRAMS\Cue\Uninstall Cue.lnk" "$INSTDIR\Uninstall.exe"
  WriteRegStr HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\Cue" "DisplayName" "Cue"
  WriteRegStr HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\Cue" "DisplayVersion" "0.1.0"
  WriteRegStr HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\Cue" "Publisher" "Jibril Olajuwon Olajire"
  WriteRegStr HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\Cue" "UninstallString" '"$INSTDIR\Uninstall.exe"'
  WriteRegDWORD HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\Cue" "NoModify" 1
  WriteRegDWORD HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\Cue" "NoRepair" 1

SectionEnd

Section /o "Start Cue when I sign in to Windows" Startup
  WriteRegStr HKCU "Software\Microsoft\Windows\CurrentVersion\Run" "Cue" '"$INSTDIR\Cue.exe"'
SectionEnd

Section "Uninstall"
  Delete "$SMPROGRAMS\Cue\Cue.lnk"
  Delete "$SMPROGRAMS\Cue\Uninstall Cue.lnk"
  RMDir "$SMPROGRAMS\Cue"
  Delete "$INSTDIR\Cue.exe"
  Delete "$INSTDIR\Uninstall.exe"
  RMDir "$INSTDIR"
  DeleteRegKey HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\Cue"
  DeleteRegValue HKCU "Software\Microsoft\Windows\CurrentVersion\Run" "Cue"
  ; Saved account state is intentionally left in LocalAppData for recovery.
SectionEnd
