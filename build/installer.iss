; Inno Setup script: makes release\Clipz-Setup-<version>.exe
; Built by build\build.ps1 (it passes the version in).

#ifndef AppVersion
  #define AppVersion "1.0.0"
#endif

; build.ps1 passes lzma2/ultra64 (release) or lzma2/fast (-Quick)
#ifndef Compression
  #define Compression "lzma2/ultra64"
#endif

[Setup]
; Never change this id: Windows uses it to recognise updates/uninstall
AppId={{3CD4D9A6-E0A7-4CB3-99BE-E605BDF5EF67}
AppName=Clipz
AppVersion={#AppVersion}
AppPublisher=Gayash Vihangana
AppPublisherURL=https://github.com/gayashvihangana/clipz
; New installs go to ...\Programs\Clipz. An update keeps the folder the
; app is already in (...\Programs\Video Downloader up to 2.3.0).
DefaultDirName={localappdata}\Programs\Clipz
DefaultGroupName=Clipz
; The Start menu folder was "Video Downloader": use the new name, not the old one
UsePreviousGroup=no
DisableProgramGroupPage=yes
; Installs for the current user only: no admin password needed
PrivilegesRequired=lowest
OutputDir=..\release
OutputBaseFilename=Clipz-Setup-{#AppVersion}
SetupIconFile=..\assets\icon.ico
UninstallDisplayIcon={app}\Clipz.exe
Compression={#Compression}
SolidCompression=yes
WizardStyle=modern
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible

[Tasks]
Name: "desktopicon"; Description: "Create a desktop shortcut"; Flags: unchecked

[InstallDelete]
; Updating: remove the old version's program files first, so libraries it
; no longer uses (e.g. 1.x's CustomTkinter and Tcl/Tk) don't pile up.
; Settings, history and logs live elsewhere and are kept.
Type: filesandordirs; Name: "{app}\_internal"
; Up to 2.3.0 the app was "Video Downloader" (VideoDownloader.exe): remove
; its program and shortcuts, so only Clipz is left
Type: files; Name: "{app}\VideoDownloader.exe"
Type: filesandordirs; Name: "{userprograms}\Video Downloader"
Type: files; Name: "{userdesktop}\Video Downloader.lnk"

[Files]
Source: "..\dist\Clipz\*"; DestDir: "{app}"; Flags: recursesubdirs ignoreversion

[Icons]
Name: "{group}\Clipz"; Filename: "{app}\Clipz.exe"
Name: "{group}\Uninstall Clipz"; Filename: "{uninstallexe}"
Name: "{autodesktop}\Clipz"; Filename: "{app}\Clipz.exe"; Tasks: desktopicon

[Run]
; Normal install: "Open Clipz" tick box on the last page
Filename: "{app}\Clipz.exe"; Description: "Open Clipz"; Flags: nowait postinstall skipifsilent
; Update from inside the app (silent install): reopen the app automatically
Filename: "{app}\Clipz.exe"; Flags: nowait; Check: WizardSilent
