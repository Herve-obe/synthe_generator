; Installeur Windows de TitroCast (Inno Setup 6)
; Compilé par .github/workflows/build-windows.yml : iscc /DAppVersion=x.y.z installer\TitroCast.iss

#ifndef AppVersion
  #define AppVersion "1.0.0"
#endif

[Setup]
; Même identifiant que SyntheGen (ancien nom, jusqu'à la 1.2.8) : l'installeur met à jour une
; installation existante au lieu d'ajouter un second logiciel.
AppId={{6B1E3C52-7F0D-4E43-9A51-5C2B8D0F3A11}
AppName=TitroCast
AppVersion={#AppVersion}
AppVerName=TitroCast {#AppVersion}
AppPublisher=TitroCast
DefaultDirName={autopf}\TitroCast
DefaultGroupName=TitroCast
DisableProgramGroupPage=yes
UsePreviousAppDir=no
UsePreviousGroup=no
OutputDir=..\dist
OutputBaseFilename=TitroCast-Setup
Compression=lzma2/max
SolidCompression=yes
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
WizardStyle=modern
UninstallDisplayIcon={app}\TitroCast.exe
ChangesAssociations=yes

[Languages]
Name: "french"; MessagesFile: "compiler:Languages\French.isl"

[Tasks]
Name: "desktopicon"; Description: "Créer une icône sur le bureau"; GroupDescription: "Icônes :"
Name: "assoc"; Description: "Ouvrir les fichiers .titrocast (et .synthe de SyntheGen) avec TitroCast"; GroupDescription: "Fichiers :"

[InstallDelete]
; Mise à jour depuis SyntheGen : dossier du programme, raccourcis et icône de l'ancien nom
Type: filesandordirs; Name: "{autopf}\SyntheGen"
Type: filesandordirs; Name: "{autoprograms}\SyntheGen"
Type: files; Name: "{autodesktop}\SyntheGen.lnk"

[Files]
Source: "..\dist\TitroCast\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs
Source: "..\README.md"; DestDir: "{app}"; Flags: ignoreversion

[Icons]
Name: "{group}\TitroCast"; Filename: "{app}\TitroCast.exe"
Name: "{group}\Lisez-moi"; Filename: "{app}\README.md"
Name: "{group}\Désinstaller TitroCast"; Filename: "{uninstallexe}"
Name: "{autodesktop}\TitroCast"; Filename: "{app}\TitroCast.exe"; Tasks: desktopicon

[Registry]
Root: HKA; Subkey: "Software\Classes\.titrocast"; ValueType: string; ValueName: ""; ValueData: "TitroCast.Projet"; Flags: uninsdeletevalue; Tasks: assoc
Root: HKA; Subkey: "Software\Classes\TitroCast.Projet"; ValueType: string; ValueName: ""; ValueData: "Projet TitroCast"; Flags: uninsdeletekey; Tasks: assoc
Root: HKA; Subkey: "Software\Classes\TitroCast.Projet\shell\open\command"; ValueType: string; ValueName: ""; ValueData: """{app}\TitroCast.exe"" ""%1"""; Tasks: assoc
Root: HKA; Subkey: "Software\Classes\.synthe"; ValueType: string; ValueName: ""; ValueData: "TitroCast.Projet"; Flags: uninsdeletevalue; Tasks: assoc
Root: HKA; Subkey: "Software\Classes\SyntheGen.Projet"; Flags: deletekey

[Run]
; Pare-feu Windows : autorise les connexions entrantes vers TitroCast.exe sur tous les profils
; réseau (domaine, privé, public). Sans cela, les récepteurs NDI voient la source mais ne
; reçoivent aucune image, et la télécommande web n'est pas joignable depuis une tablette.
Filename: "{sys}\netsh.exe"; Parameters: "advfirewall firewall delete rule name=""SyntheGen"""; Flags: runhidden waituntilterminated; StatusMsg: "Configuration du pare-feu Windows..."
Filename: "{sys}\netsh.exe"; Parameters: "advfirewall firewall delete rule name=""TitroCast"""; Flags: runhidden waituntilterminated; StatusMsg: "Configuration du pare-feu Windows..."
Filename: "{sys}\netsh.exe"; Parameters: "advfirewall firewall add rule name=""TitroCast"" dir=in action=allow program=""{app}\TitroCast.exe"" enable=yes profile=any"; Flags: runhidden waituntilterminated; StatusMsg: "Configuration du pare-feu Windows..."
Filename: "{app}\TitroCast.exe"; Description: "Lancer TitroCast"; Flags: nowait postinstall skipifsilent

[UninstallRun]
Filename: "{sys}\netsh.exe"; Parameters: "advfirewall firewall delete rule name=""TitroCast"""; Flags: runhidden waituntilterminated; RunOnceId: "TitroCastFirewall"
