Unicode true
RequestExecutionLevel user
Name "LibreListen ${PRODUCT_VERSION}"
OutFile "${OUTPUT}"
InstallDir "$LOCALAPPDATA\Programs\LibreListen"
SetCompressor zlib
ManifestDPIAware true
Icon "${PAYLOAD}/librelisten.ico"

!include "x64.nsh"
!include "LogicLib.nsh"
!define UNINSTALL_KEY "Software\Microsoft\Windows\CurrentVersion\Uninstall\LibreListen"

Page license
Page instfiles
UninstPage uninstConfirm
UninstPage instfiles
LicenseData "${PAYLOAD}/LICENSE"

Function .onInit
    ${IfNot} ${RunningX64}
        MessageBox MB_ICONSTOP "This package requires x86-64 Windows." /SD IDOK
        Abort
    ${EndIf}
    StrCpy $INSTDIR "$LOCALAPPDATA\Programs\LibreListen"
    SetRegView 64
FunctionEnd

Section "LibreListen"
    IfFileExists "$INSTDIR\payload\*.*" 0 stage
    IfFileExists "$INSTDIR\payload\launch.py" stage
    MessageBox MB_ICONSTOP "The LibreListen installation folder contains an unrelated program." /SD IDOK
    SetErrorLevel 1
    Abort

  stage:
    ClearErrors
    RMDir /r "$INSTDIR\payload.new"
    RMDir /r "$INSTDIR\payload.old"
    SetOutPath "$INSTDIR\payload.new"
    File /r "${PAYLOAD}/*"
    IfErrors failed

    SetOutPath "$INSTDIR"
    IfFileExists "$INSTDIR\payload\launch.py" 0 activate
    ClearErrors
    Rename "$INSTDIR\payload" "$INSTDIR\payload.old"
    IfErrors running

  activate:
    ClearErrors
    Rename "$INSTDIR\payload.new" "$INSTDIR\payload"
    IfErrors rollback
    WriteUninstaller "$INSTDIR\Uninstall LibreListen.exe"
    IfErrors registration_failed
    CreateShortCut "$SMPROGRAMS\LibreListen.lnk" "$INSTDIR\payload\python\pythonw.exe" '-I "$INSTDIR\payload\launch.py"' "$INSTDIR\payload\librelisten.ico"
    WriteRegStr HKCU "${UNINSTALL_KEY}" "DisplayName" "LibreListen"
    WriteRegStr HKCU "${UNINSTALL_KEY}" "DisplayIcon" "$INSTDIR\payload\librelisten.ico"
    WriteRegStr HKCU "${UNINSTALL_KEY}" "DisplayVersion" "${PRODUCT_VERSION}"
    WriteRegStr HKCU "${UNINSTALL_KEY}" "Publisher" "LibreListen"
    WriteRegStr HKCU "${UNINSTALL_KEY}" "InstallLocation" "$INSTDIR"
    WriteRegStr HKCU "${UNINSTALL_KEY}" "UninstallString" '"$INSTDIR\Uninstall LibreListen.exe"'
    WriteRegStr HKCU "${UNINSTALL_KEY}" "QuietUninstallString" '"$INSTDIR\Uninstall LibreListen.exe" /S'
    WriteRegDWORD HKCU "${UNINSTALL_KEY}" "NoModify" 1
    WriteRegDWORD HKCU "${UNINSTALL_KEY}" "NoRepair" 1
    IfErrors registration_failed
    RMDir /r "$INSTDIR\payload.old"
    Goto done

  rollback:
    IfFileExists "$INSTDIR\payload.old\launch.py" 0 failed
    Rename "$INSTDIR\payload.old" "$INSTDIR\payload"
    Goto failed

  registration_failed:
    MessageBox MB_ICONSTOP "Windows could not register LibreListen. Re-run the installer to repair the shortcuts and uninstall entry." /SD IDOK
    SetErrorLevel 1
    Abort

  running:
    MessageBox MB_ICONSTOP "Close LibreListen and run the installer again." /SD IDOK
    SetErrorLevel 1
    Abort

  failed:
    MessageBox MB_ICONSTOP "LibreListen could not be installed. Check your available disk space and installation folder permissions." /SD IDOK
    SetErrorLevel 1
    Abort

  done:
SectionEnd

Function un.onInit
    SetRegView 64
    StrCmp $INSTDIR "$LOCALAPPDATA\Programs\LibreListen" safe
    MessageBox MB_ICONSTOP "Run the uninstaller from the LibreListen installation folder." /SD IDOK
    Abort
  safe:
FunctionEnd

Section "Uninstall"
    SetOutPath "$TEMP"
    IfFileExists "$INSTDIR\payload\launch.py" 0 removed
    ClearErrors
    Rename "$INSTDIR\payload" "$INSTDIR\payload.remove"
    IfErrors uninstall_running
    RMDir /r "$INSTDIR\payload.remove"
  removed:
    RMDir /r "$INSTDIR\payload.old"
    RMDir /r "$INSTDIR\payload.new"
    Delete "$SMPROGRAMS\LibreListen.lnk"
    DeleteRegKey HKCU "${UNINSTALL_KEY}"
    Delete "$INSTDIR\Uninstall LibreListen.exe"
    RMDir "$INSTDIR"
    Goto uninstall_done
  uninstall_running:
    MessageBox MB_ICONSTOP "Close LibreListen and run the uninstaller again." /SD IDOK
    SetErrorLevel 1
    Abort
  uninstall_done:
SectionEnd
