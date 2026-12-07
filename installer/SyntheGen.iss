; Installeur Windows de SyntheGen (Inno Setup 6)
; Compilé par .github/workflows/build-windows.yml : iscc /DAppVersion=x.y.z installer\SyntheGen.iss

#ifndef AppVersion
  #define AppVersion "1.0.0"
#endif

[Setup]
AppId={{6B1E3C52-7F0D-4E43-9A51-5C2B8D0F3A11}
AppName=SyntheGen
AppVersion={#AppVersion}
AppVerName=SyntheGen {#AppVersion}
AppPublisher=SyntheGen
DefaultDirName={autopf}\SyntheGen
DefaultGroupName=SyntheGen
DisableProgramGroupPage=yes
OutputDir=..\dist
OutputBaseFilename=SyntheGen-Setup
Compression=lzma2/max
SolidCompression=yes
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
WizardStyle=modern
UninstallDisplayIcon={app}\SyntheGen.exe
ChangesAssociations=yes

[Languages]
Name: "french"; MessagesFile: "compiler:Languages\French.isl"

[Tasks]
Name: "desktopicon"; Description: "Créer une icône sur le bureau"; GroupDescription: "Icônes :"
Name: "assoc"; Description: "Ouvrir les fichiers .synthe avec SyntheGen"; GroupDescription: "Fichiers :"

[Files]
Source: "..\dist\SyntheGen\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs
Source: "..\README.md"; DestDir: "{app}"; Flags: ignoreversion

[Icons]
Name: "{group}\SyntheGen"; Filename: "{app}\SyntheGen.exe"
Name: "{group}\Lisez-moi"; Filename: "{app}\README.md"
Name: "{group}\Désinstaller SyntheGen"; Filename: "{uninstallexe}"
Name: "{autodesktop}\SyntheGen"; Filename: "{app}\SyntheGen.exe"; Tasks: desktopicon

[Registry]
Root: HKA; Subkey: "Software\Classes\.synthe"; ValueType: string; ValueName: ""; ValueData: "SyntheGen.Projet"; Flags: uninsdeletevalue; Tasks: assoc
Root: HKA; Subkey: "Software\Classes\SyntheGen.Projet"; ValueType: string; ValueName: ""; ValueData: "Projet SyntheGen"; Flags: uninsdeletekey; Tasks: assoc
Root: HKA; Subkey: "Software\Classes\SyntheGen.Projet\shell\open\command"; ValueType: string; ValueName: ""; ValueData: """{app}\SyntheGen.exe"" ""%1"""; Tasks: assoc

[Run]
; Pare-feu Windows : autorise les connexions entrantes vers SyntheGen.exe sur tous les profils
; réseau (domaine, privé, public). Sans cela, les récepteurs NDI voient la source mais ne
; reçoivent aucune image, et la télécommande web n'est pas joignable depuis une tablette.
Filename: "{sys}\netsh.exe"; Parameters: "advfirewall firewall delete rule name=""SyntheGen"""; Flags: runhidden waituntilterminated; StatusMsg: "Configuration du pare-feu Windows..."
Filename: "{sys}\netsh.exe"; Parameters: "advfirewall firewall add rule name=""SyntheGen"" dir=in action=allow program=""{app}\SyntheGen.exe"" enable=yes profile=any"; Flags: runhidden waituntilterminated; StatusMsg: "Configuration du pare-feu Windows..."
Filename: "{app}\SyntheGen.exe"; Description: "Lancer SyntheGen"; Flags: nowait postinstall skipifsilent

[UninstallRun]
Filename: "{sys}\netsh.exe"; Parameters: "advfirewall firewall delete rule name=""SyntheGen"""; Flags: runhidden waituntilterminated; RunOnceId: "SyntheGenFirewall"
