Unicode true
!include "MUI2.nsh"
Name "CARD STUDIO MelodiA"
OutFile "CARD_STUDIO_MelodiA_Setup.exe"
InstallDir "$LOCALAPPDATA\CARD_STUDIO_MelodiA"
RequestExecutionLevel user
SetCompressor /SOLID lzma
!insertmacro MUI_PAGE_WELCOME
!insertmacro MUI_PAGE_DIRECTORY
!insertmacro MUI_PAGE_INSTFILES
!insertmacro MUI_PAGE_FINISH
!insertmacro MUI_LANGUAGE "Spanish"
Section "Instalar" SEC01
 SetOutPath "$INSTDIR"
 File /r "dist\CARD_STUDIO\*"
 CreateDirectory "$SMPROGRAMS\CARD STUDIO MelodiA"
 CreateShortCut "$DESKTOP\CARD STUDIO MelodiA.lnk" "$INSTDIR\CARD_STUDIO.exe"
 CreateShortCut "$DESKTOP\MelodiA - Dinamica 8 Cartas.lnk" "$INSTDIR\CARD_STUDIO.exe" "--dinamica"
 CreateShortCut "$SMPROGRAMS\CARD STUDIO MelodiA\CARD STUDIO MelodiA.lnk" "$INSTDIR\CARD_STUDIO.exe"
 CreateShortCut "$SMPROGRAMS\CARD STUDIO MelodiA\Dinamica 8 Cartas.lnk" "$INSTDIR\CARD_STUDIO.exe" "--dinamica"
 CreateShortCut "$SMPROGRAMS\CARD STUDIO MelodiA\Desinstalar.lnk" "$INSTDIR\Uninstall.exe"
 WriteUninstaller "$INSTDIR\Uninstall.exe"
SectionEnd
Section "Uninstall"
 Delete "$DESKTOP\CARD STUDIO MelodiA.lnk"
 Delete "$DESKTOP\MelodiA - Dinamica 8 Cartas.lnk"
 RMDir /r "$SMPROGRAMS\CARD STUDIO MelodiA"
 ; Preserva datos y cache en desinstalacion
 RMDir /r "$INSTDIR\_internal"
 RMDir /r "$INSTDIR\browsers"
 Delete "$INSTDIR\CARD_STUDIO.exe"
 Delete "$INSTDIR\Uninstall.exe"
 RMDir "$INSTDIR"
SectionEnd
