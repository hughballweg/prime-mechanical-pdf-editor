Unicode true
!include MUI2.nsh
!include FileFunc.nsh
!define NAME "Prime Mechanical PDF Editor"
!define KEY "Software\Microsoft\Windows\CurrentVersion\Uninstall\PrimeMechanicalPDF"
!define EXE "Prime Mechanical PDF Editor.exe"
Name "${NAME}"
OutFile "${OUT}"
InstallDir "$LOCALAPPDATA\Programs\${NAME}"
InstallDirRegKey HKCU "${KEY}" "InstallLocation"
RequestExecutionLevel user
SetCompressor /SOLID lzma
SetCompressorDictSize 64
ManifestDPIAware true
BrandingText " "
VIProductVersion "1.6.0.0"
VIAddVersionKey "ProductName" "${NAME}"
VIAddVersionKey "FileDescription" "${NAME} setup"
VIAddVersionKey "CompanyName" "Prime Mechanical"
VIAddVersionKey "LegalCopyright" "Prime Mechanical"
VIAddVersionKey "FileVersion" "1.6.0"
!define MUI_ICON "prime.ico"
!define MUI_UNICON "prime.ico"
!define MUI_HEADERIMAGE
!define MUI_HEADERIMAGE_BITMAP "header.bmp"
!define MUI_HEADERIMAGE_RIGHT
!define MUI_WELCOMEFINISHPAGE_BITMAP "side.bmp"
!define MUI_WELCOMEPAGE_TITLE "Install ${NAME}"
!define MUI_WELCOMEPAGE_TEXT "This puts ${NAME} on this PC for your Windows account. You don't need an administrator password, and nothing else has to be installed first.$\r$\n$\r$\nPress Next to go on."
!define MUI_FINISHPAGE_RUN "$INSTDIR\${EXE}"
!define MUI_FINISHPAGE_RUN_TEXT "Open ${NAME}"
!define MUI_FINISHPAGE_TITLE "Ready to use"
!define MUI_FINISHPAGE_TEXT "${NAME} is installed.$\r$\n$\r$\nTo open PDFs with it every time: right-click a PDF, choose Open with, Choose another app, pick ${NAME}, then Always."
!define MUI_PAGE_CUSTOMFUNCTION_PRE Skip
!insertmacro MUI_PAGE_WELCOME
!define MUI_PAGE_CUSTOMFUNCTION_PRE Skip
!insertmacro MUI_PAGE_DIRECTORY
!insertmacro MUI_PAGE_INSTFILES
!define MUI_PAGE_CUSTOMFUNCTION_PRE Skip
!insertmacro MUI_PAGE_FINISH
!insertmacro MUI_UNPAGE_CONFIRM
!insertmacro MUI_UNPAGE_INSTFILES
!insertmacro MUI_LANGUAGE "English"

; The program starts this file with /UPDATE: no questions, wait for the program to close, then open it again
Var Update
Function .onInit
  ${GetParameters} $0
  ClearErrors
  ${GetOptions} $0 "/UPDATE" $1
  IfErrors +2
  StrCpy $Update 1
FunctionEnd
Function Skip
  StrCmp $Update 1 0 +2
  Abort
FunctionEnd
Function Wait
  StrCmp $Update 1 0 done
  DetailPrint "Waiting for the program to close"
  StrCpy $1 0
  again:
  IfFileExists "$INSTDIR\python\pythonw.exe" 0 done
  ClearErrors
  FileOpen $0 "$INSTDIR\python\pythonw.exe" a
  IfErrors 0 free
  IntOp $1 $1 + 1
  IntCmp $1 120 done 0 done
  Sleep 500
  Goto again
  free:
  FileClose $0
  done:
FunctionEnd
Function .onInstSuccess
  StrCmp $Update 1 0 +2
  Exec '"$INSTDIR\${EXE}"'
FunctionEnd

!macro CLOSED UN
Function ${UN}Closed
  again:
  IfFileExists "$INSTDIR\python\pythonw.exe" 0 done
  ClearErrors
  FileOpen $0 "$INSTDIR\python\pythonw.exe" a
  IfErrors 0 free
  MessageBox MB_RETRYCANCEL|MB_ICONEXCLAMATION "${NAME} is open. Save your work, close it, then press Retry." /SD IDCANCEL IDRETRY again
  Abort
  free:
  FileClose $0
  done:
FunctionEnd
!macroend
!insertmacro CLOSED ""
!insertmacro CLOSED "un."

Section
  Call Wait
  Call Closed
  RMDir /r "$INSTDIR\python"
  RMDir /r "$INSTDIR\app"
  RMDir /r "$INSTDIR\licenses"
  SetOutPath "$INSTDIR"
  File /r "stage\*.*"
  WriteUninstaller "$INSTDIR\Uninstall.exe"
  CreateShortcut "$SMPROGRAMS\${NAME}.lnk" "$INSTDIR\${EXE}"
  CreateShortcut "$DESKTOP\${NAME}.lnk" "$INSTDIR\${EXE}"
  WriteRegStr HKCU "Software\Classes\PrimeMechanical.pdf" "" "PDF document"
  WriteRegStr HKCU "Software\Classes\PrimeMechanical.pdf\DefaultIcon" "" "$INSTDIR\${EXE},0"
  WriteRegStr HKCU "Software\Classes\PrimeMechanical.pdf\shell\open\command" "" '"$INSTDIR\${EXE}" "%1"'
  WriteRegStr HKCU "Software\Classes\.pdf\OpenWithProgids" "PrimeMechanical.pdf" ""
  WriteRegStr HKCU "Software\Classes\Applications\${EXE}" "FriendlyAppName" "${NAME}"
  WriteRegStr HKCU "Software\Classes\Applications\${EXE}\shell\open\command" "" '"$INSTDIR\${EXE}" "%1"'
  WriteRegStr HKCU "Software\Classes\Applications\${EXE}\SupportedTypes" ".pdf" ""
  WriteRegStr HKCU "Software\PrimeMechanical\PDFEditor\Capabilities" "ApplicationName" "${NAME}"
  WriteRegStr HKCU "Software\PrimeMechanical\PDFEditor\Capabilities" "ApplicationDescription" "View, mark up, fill in, sign and edit PDF files"
  WriteRegStr HKCU "Software\PrimeMechanical\PDFEditor\Capabilities\FileAssociations" ".pdf" "PrimeMechanical.pdf"
  WriteRegStr HKCU "Software\RegisteredApplications" "${NAME}" "Software\PrimeMechanical\PDFEditor\Capabilities"
  WriteRegStr HKCU "${KEY}" "DisplayName" "${NAME}"
  WriteRegStr HKCU "${KEY}" "DisplayVersion" "1.6.0"
  WriteRegStr HKCU "${KEY}" "Publisher" "Prime Mechanical"
  WriteRegStr HKCU "${KEY}" "DisplayIcon" "$INSTDIR\${EXE}"
  WriteRegStr HKCU "${KEY}" "InstallLocation" "$INSTDIR"
  WriteRegStr HKCU "${KEY}" "UninstallString" '"$INSTDIR\Uninstall.exe"'
  WriteRegStr HKCU "${KEY}" "QuietUninstallString" '"$INSTDIR\Uninstall.exe" /S'
  WriteRegDWORD HKCU "${KEY}" "NoModify" 1
  WriteRegDWORD HKCU "${KEY}" "NoRepair" 1
  ${GetSize} "$INSTDIR" "/S=0K" $0 $1 $2
  WriteRegDWORD HKCU "${KEY}" "EstimatedSize" $0
  System::Call 'shell32::SHChangeNotify(i 0x08000000, i 0, p 0, p 0)'
SectionEnd

Section Uninstall
  Call un.Closed
  RMDir /r "$INSTDIR\python"
  RMDir /r "$INSTDIR\app"
  RMDir /r "$INSTDIR\licenses"
  Delete "$INSTDIR\${EXE}"
  Delete "$INSTDIR\Read me.txt"
  Delete "$INSTDIR\Uninstall.exe"
  RMDir "$INSTDIR"
  Delete "$SMPROGRAMS\${NAME}.lnk"
  Delete "$DESKTOP\${NAME}.lnk"
  DeleteRegValue HKCU "Software\Classes\.pdf\OpenWithProgids" "PrimeMechanical.pdf"
  DeleteRegKey HKCU "Software\Classes\PrimeMechanical.pdf"
  DeleteRegKey HKCU "Software\Classes\Applications\${EXE}"
  DeleteRegKey HKCU "Software\PrimeMechanical\PDFEditor"
  DeleteRegValue HKCU "Software\RegisteredApplications" "${NAME}"
  DeleteRegKey HKCU "${KEY}"
  System::Call 'shell32::SHChangeNotify(i 0x08000000, i 0, p 0, p 0)'
SectionEnd
