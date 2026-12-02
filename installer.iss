; Bing Wallpaper Downloader - Inno Setup Installer Script
; Requires Inno Setup 6.0 or later (https://jrsoftware.org/isinfo.php)

#define MyAppName "Bing Wallpaper Downloader"
; Version can be injected by the build: ISCC /DMyAppVersion=1.2.3 installer.iss
#ifndef MyAppVersion
  #define MyAppVersion "1.2.0"
#endif
#define MyAppPublisher "Open Source Project"
#define MyAppURL "https://github.com/JustUndef/daily-bing-wallpaper"
#define MyAppExeName "BingWallpaperDownloader.exe"
#define MyTrayExeName "BingWallpaperTray.exe"
#define MyAppDisclaimer "IMPORTANT: This is an unofficial tool not affiliated with Microsoft or Bing. Downloaded wallpaper images are copyrighted by Microsoft and licensed only for personal desktop wallpaper use."

[Setup]
AppId={{A1B2C3D4-E5F6-7890-ABCD-EF1234567890}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppPublisher={#MyAppPublisher}
AppPublisherURL={#MyAppURL}
AppSupportURL={#MyAppURL}
AppUpdatesURL={#MyAppURL}
DefaultDirName={autopf}\{#MyAppName}
DefaultGroupName={#MyAppName}
DisableProgramGroupPage=yes
LicenseFile=LICENSE.txt
OutputDir=installer_output
OutputBaseFilename=BingWallpaperDownloader_Setup
SetupIconFile=installer_icon.ico
Compression=lzma
SolidCompression=yes
WizardStyle=modern
; Let the user choose "only for me" (no admin rights, installs to
; %LOCALAPPDATA%\Programs) or "for all users" (admin, Program Files).
; Upgrades automatically reuse the previously chosen mode (UsePreviousPrivileges).
PrivilegesRequired=lowest
PrivilegesRequiredOverridesAllowed=dialog
; Per-user data (config, scheduled task) is created by the app itself, see --setup-user
UsedUserAreasWarning=no
UninstallDisplayIcon={app}\{#MyAppExeName}
ArchitecturesInstallIn64BitMode=x64compatible

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"
Name: "german"; MessagesFile: "compiler:Languages\German.isl"

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"
Name: "autostart"; Description: "Run daily and at login (downloads wallpaper automatically)"; GroupDescription: "Startup Options:"
Name: "starttray"; Description: "Start system tray app at login (for manual control and navigation)"; GroupDescription: "Startup Options:"

[Files]
Source: "dist\{#MyAppExeName}"; DestDir: "{app}"; Flags: ignoreversion
Source: "dist\{#MyTrayExeName}"; DestDir: "{app}"; Flags: ignoreversion
Source: "tray_icon.png"; DestDir: "{app}"; Flags: ignoreversion
Source: "app_icon.ico"; DestDir: "{app}"; Flags: ignoreversion
Source: "README.md"; DestDir: "{app}"; Flags: ignoreversion isreadme
Source: "LICENSE.txt"; DestDir: "{app}"; Flags: ignoreversion
; NOTE: Don't use "Flags: ignoreversion" on any shared system files

[Icons]
Name: "{group}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"
Name: "{group}\{#MyAppName} Manager"; Filename: "{app}\{#MyTrayExeName}"
Name: "{group}\Download Folder"; Filename: "{code:GetDownloadFolder}"; Check: not IsAdminInstallMode
Name: "{group}\License and Legal Information"; Filename: "{app}\LICENSE.txt"
Name: "{group}\{cm:UninstallProgram,{#MyAppName}}"; Filename: "{uninstallexe}"
Name: "{autodesktop}\{#MyAppName} Manager"; Filename: "{app}\{#MyTrayExeName}"; Tasks: desktopicon
; Tray app at login: per user or for all users, depending on the install mode
Name: "{autostartup}\{#MyAppName} Manager"; Filename: "{app}\{#MyTrayExeName}"; Tasks: starttray

[Run]
Filename: "{app}\{#MyAppExeName}"; Description: "Download wallpaper now"; Flags: nowait postinstall skipifsilent unchecked
Filename: "{app}\{#MyTrayExeName}"; Description: "Start system tray manager"; Flags: nowait postinstall skipifsilent unchecked
Filename: "{code:GetDownloadFolder}"; Description: "Open download folder"; Flags: nowait postinstall skipifsilent shellexec unchecked

[UninstallDelete]
Type: files; Name: "{app}\default_config.json"
; Note: We handle wallpaper deletion in code with user prompt
; Type: filesandordirs; Name: "{code:GetDownloadFolder}"

[Code]
var
  ConfigPage: TWizardPage;
  ImageCountEdit: TNewEdit;
  ImageCountLabel: TNewStaticText;
  SetWallpaperCheckbox: TNewCheckBox;
  DownloadFolderPage: TInputDirWizardPage;
  MarketPage: TInputOptionWizardPage;
  ResolutionPage: TInputOptionWizardPage;
  DownloadFolderVar: String;
  MarketVar: String;
  ResolutionVar: String;
  ImageCountVar: Integer;
  SetLatestVar: Boolean;

{ Get user's Pictures folder path from Windows Shell }
function GetPicturesFolder(): String;
var
  PicturesPath: String;
begin
  { Try to get Pictures folder from registry }
  if RegQueryStringValue(HKEY_CURRENT_USER, 
    'Software\Microsoft\Windows\CurrentVersion\Explorer\Shell Folders',
    'My Pictures', PicturesPath) then
    Result := PicturesPath
  else
    { Fallback to %USERPROFILE%\Pictures if registry fails }
    Result := ExpandConstant('{%USERPROFILE}\Pictures');
end;

{ Helper function to convert boolean to JSON string }
function GetJsonBool(value: Boolean): String;
begin
  if value then
    Result := 'true'
  else
    Result := 'false';
end;

{ Escape a string for JSON. Non-ASCII characters are written as \uXXXX so the
  config file is pure ASCII: SaveStringToFile writes ANSI, which would turn a
  path like C:\Users\Jürgen into invalid UTF-8 for the Python apps. }
function EscapeJsonString(value: String): String;
var
  i: Integer;
  c: Integer;
begin
  Result := '';
  for i := 1 to Length(value) do
  begin
    c := Ord(value[i]);
    if value[i] = '\' then
      Result := Result + '\\'
    else if value[i] = '"' then
      Result := Result + '\"'
    else if (c < 32) or (c > 126) then
      Result := Result + '\u' + Format('%.4x', [c])
    else
      Result := Result + value[i];
  end;
end;

{ Reverse of EscapeJsonString for the subset of JSON escapes we read back }
function UnescapeJsonString(value: String): String;
var
  i: Integer;
begin
  Result := '';
  i := 1;
  while i <= Length(value) do
  begin
    if (value[i] = '\') and (i < Length(value)) then
    begin
      if (value[i + 1] = 'u') and (i + 5 <= Length(value)) then
      begin
        Result := Result + Chr(StrToIntDef('$' + Copy(value, i + 2, 4), 63));
        i := i + 6;
      end
      else
      begin
        { \\, \", \/ etc.: take the escaped character literally }
        Result := Result + value[i + 1];
        i := i + 2;
      end;
    end
    else
    begin
      Result := Result + value[i];
      i := i + 1;
    end;
  end;
end;

{ Get the configured download folder }
function GetDownloadFolder(Param: String): String;
begin
  if DownloadFolderVar <> '' then
    Result := DownloadFolderVar
  else
    Result := GetPicturesFolder() + '\BingWallpapers';
end;

{ Helper function to kill a process by name }
function KillProcess(const ProcessName: String): Boolean;
var
  ResultCode: Integer;
begin
  Result := Exec('taskkill.exe', '/F /IM "' + ProcessName + '"', '', SW_HIDE, ewWaitUntilTerminated, ResultCode);
  { ResultCode 128 means process not found, which is also success for our purposes }
  if ResultCode = 128 then
    Result := True;
end;

{ Create custom wizard pages }
procedure InitializeWizard;
var
  PicturesPath: String;
begin
  { Download Folder Page }
  DownloadFolderPage := CreateInputDirPage(wpSelectDir,
    'Select Download Folder', 'Where should wallpapers be saved?',
    'Select the folder where Bing wallpapers will be downloaded, then click Next.',
    False, '');
  
  PicturesPath := GetPicturesFolder() + '\BingWallpapers';
  DownloadFolderPage.Add('');
  DownloadFolderPage.Values[0] := PicturesPath;
  
  { Market Selection Page }
  MarketPage := CreateInputOptionPage(DownloadFolderPage.ID,
    'Market Selection', 'Select your preferred Bing market',
    'Choose the region for wallpaper images. This affects available images and descriptions.',
    False, False);
  
  MarketPage.Add('Germany (de-DE)');
  MarketPage.Add('United States (en-US)');
  MarketPage.Add('United Kingdom (en-GB)');
  MarketPage.Add('France (fr-FR)');
  MarketPage.Add('Spain (es-ES)');
  MarketPage.Add('Italy (it-IT)');
  MarketPage.Add('Japan (ja-JP)');
  MarketPage.Add('China (zh-CN)');
  MarketPage.SelectedValueIndex := 0;
  
  { Resolution Selection Page }
  ResolutionPage := CreateInputOptionPage(MarketPage.ID,
    'Resolution Preferences', 'Select your preferred resolution',
    'The downloader will try your selected resolution first, then automatically fall back to lower resolutions if needed.',
    True, False);
  
  ResolutionPage.Add('4K Ultra HD (3840x2160) - Recommended');
  ResolutionPage.Add('2K QHD (2560x1440)');
  ResolutionPage.Add('Full HD (1920x1080)');
  ResolutionPage.Add('HD Plus (1920x1200)');
  ResolutionPage.SelectedValueIndex := 0;
  
  { Configuration Page - Custom page with edit box and checkbox }
  ConfigPage := CreateCustomPage(ResolutionPage.ID,
    'Download Settings', 'Configure download behavior');
  
  { Label for image count }
  ImageCountLabel := TNewStaticText.Create(ConfigPage);
  ImageCountLabel.Parent := ConfigPage.Surface;
  ImageCountLabel.Caption := 'Number of wallpapers to download (1-8):';
  ImageCountLabel.Left := 0;
  ImageCountLabel.Top := 0;
  ImageCountLabel.Width := ConfigPage.SurfaceWidth;
  
  { Edit box for image count }
  ImageCountEdit := TNewEdit.Create(ConfigPage);
  ImageCountEdit.Parent := ConfigPage.Surface;
  ImageCountEdit.Left := 0;
  ImageCountEdit.Top := ImageCountLabel.Top + ImageCountLabel.Height + 4;
  ImageCountEdit.Width := 100;
  ImageCountEdit.Text := '8';
  
  { Checkbox for wallpaper setting }
  SetWallpaperCheckbox := TNewCheckBox.Create(ConfigPage);
  SetWallpaperCheckbox.Parent := ConfigPage.Surface;
  SetWallpaperCheckbox.Caption := 'Set latest wallpaper as desktop background';
  SetWallpaperCheckbox.Left := 0;
  SetWallpaperCheckbox.Top := ImageCountEdit.Top + ImageCountEdit.Height + 16;
  SetWallpaperCheckbox.Width := ConfigPage.SurfaceWidth;
  SetWallpaperCheckbox.Checked := True;
end;

{ Validate user input }
function NextButtonClick(CurPageID: Integer): Boolean;
var
  Count: Integer;
begin
  Result := True;
  
  if CurPageID = ConfigPage.ID then
  begin
    { Validate image count }
    try
      Count := StrToInt(ImageCountEdit.Text);
      if (Count < 1) or (Count > 8) then
      begin
        MsgBox('Please enter a number between 1 and 8 for wallpaper count.', mbError, MB_OK);
        Result := False;
      end;
    except
      MsgBox('Please enter a valid number between 1 and 8 for wallpaper count.', mbError, MB_OK);
      Result := False;
    end;
  end;
end;

{ Store configuration when installation finishes }
procedure CurStepChanged(CurStep: TSetupStep);
var
  ResultCode: Integer;
  ConfigFolderVar: String;
begin
  { Kill running processes before installation to prevent file locking issues }
  if CurStep = ssInstall then
  begin
    KillProcess('BingWallpaperTray.exe');
    Sleep(500);  { Wait for processes to fully terminate }
    KillProcess('BingWallpaperDownloader.exe');
    Sleep(500);
  end;
  
  if CurStep = ssPostInstall then
  begin
    { Store user selections }
    DownloadFolderVar := DownloadFolderPage.Values[0];
    
    { Store market selection }
    case MarketPage.SelectedValueIndex of
      0: MarketVar := 'de-DE';
      1: MarketVar := 'en-US';
      2: MarketVar := 'en-GB';
      3: MarketVar := 'fr-FR';
      4: MarketVar := 'es-ES';
      5: MarketVar := 'it-IT';
      6: MarketVar := 'ja-JP';
      7: MarketVar := 'zh-CN';
    else
      MarketVar := 'en-US';
    end;
    
    { Store resolution selection }
    case ResolutionPage.SelectedValueIndex of
      0: ResolutionVar := 'UHD,3840x2160,2560x1440,1920x1200,1920x1080';
      1: ResolutionVar := '2560x1440,1920x1200,1920x1080,3840x2160';
      2: ResolutionVar := '1920x1080,1920x1200,2560x1440,3840x2160';
      3: ResolutionVar := '1920x1200,1920x1080,2560x1440,3840x2160';
    else
      ResolutionVar := 'UHD,3840x2160,2560x1440,1920x1200,1920x1080';
    end;
    
    { Store image count }
    ImageCountVar := StrToIntDef(ImageCountEdit.Text, 8);
    
    { Store wallpaper setting preference }
    SetLatestVar := SetWallpaperCheckbox.Checked;
    
    { In "all users" mode the suggested default folder is the Pictures folder
      of the account running Setup. Other users must get their own folder, so
      store an empty value: the app then uses the current user's
      Pictures\BingWallpapers. A custom folder is kept as a shared folder. }
    if IsAdminInstallMode and
       (CompareText(DownloadFolderVar, GetPicturesFolder() + '\BingWallpapers') = 0) then
      ConfigFolderVar := ''
    else
      ConfigFolderVar := DownloadFolderVar;

    { Installer choices go to default_config.json in the app folder - never
      directly into a user profile. Each user's config.json is created from it by the app
      (for the user running Setup right below, for others on first start). }
    SaveStringToFile(ExpandConstant('{app}\default_config.json'),
      '{' + #13#10 +
      '  "download_folder": "' + EscapeJsonString(ConfigFolderVar) + '",' + #13#10 +
      '  "market": "' + MarketVar + '",' + #13#10 +
      '  "fallback_markets": "en-US",' + #13#10 +
      '  "resolution": "' + ResolutionVar + '",' + #13#10 +
      '  "image_count": ' + IntToStr(ImageCountVar) + ',' + #13#10 +
      '  "set_latest": ' + GetJsonBool(SetLatestVar) + ',' + #13#10 +
      '  "file_mode": "skip",' + #13#10 +
      '  "name_mode": "slug",' + #13#10 +
      '  "autostart": ' + GetJsonBool(WizardIsTaskSelected('autostart')) + #13#10 +
      '}', False);

    { Remove the machine-wide task created by older versions (1.1.2 and older).
      Scheduled tasks are now registered per user by the app itself. }
    Exec('schtasks.exe', '/Delete /TN "BingWallpaperDownloader" /F', '', SW_HIDE, ewWaitUntilTerminated, ResultCode);

    { Per-user setup (config.json + scheduled task) for the user who started
      Setup - run non-elevated as that user, even in "all users" mode. }
    if not ExecAsOriginalUser(ExpandConstant('{app}\{#MyTrayExeName}'), '--setup-user', '',
                              SW_HIDE, ewWaitUntilTerminated, ResultCode) or (ResultCode <> 0) then
    begin
      Log('Per-user setup failed, result code ' + IntToStr(ResultCode));
      SuppressibleMsgBox('The settings could not be applied to your user account.' + #13#10 +
        'Please start "' + '{#MyAppName} Manager' + '" once; it will finish the setup.',
        mbError, MB_OK, IDOK);
    end;
  end;
end;

{ Helper function to read download folder from config }
function GetDownloadFolderFromConfig(): String;
var
  ConfigPath: String;
  ConfigContent: AnsiString;
  StartPos, EndPos: Integer;
begin
  Result := GetPicturesFolder() + '\BingWallpapers'; { Default }
  ConfigPath := ExpandConstant('{userappdata}\BingWallpaperDownloader\config.json');
  
  if FileExists(ConfigPath) then
  begin
    if LoadStringFromFile(ConfigPath, ConfigContent) then
    begin
      { Simple JSON parsing to find download_folder value }
      StartPos := Pos('"download_folder":', ConfigContent);
      if StartPos > 0 then
      begin
        StartPos := StartPos + Length('"download_folder":');
        { Skip whitespace and opening quote }
        while (StartPos <= Length(ConfigContent)) and 
              ((ConfigContent[StartPos] = ' ') or (ConfigContent[StartPos] = #9) or 
               (ConfigContent[StartPos] = #13) or (ConfigContent[StartPos] = #10)) do
          StartPos := StartPos + 1;
        
        if (StartPos <= Length(ConfigContent)) and (ConfigContent[StartPos] = '"') then
        begin
          StartPos := StartPos + 1; { Skip opening quote }
          EndPos := StartPos;
          { Find closing quote, handle escaped backslashes }
          while (EndPos <= Length(ConfigContent)) and (ConfigContent[EndPos] <> '"') do
          begin
            if ConfigContent[EndPos] = '\' then
              EndPos := EndPos + 1; { Skip next char if backslash }
            EndPos := EndPos + 1;
          end;
          
          if EndPos > StartPos then
            Result := UnescapeJsonString(Copy(ConfigContent, StartPos, EndPos - StartPos));
        end;
      end;
    end;
  end;
end;

{ Cleanup on uninstall }
procedure CurUninstallStepChanged(CurUninstallStep: TUninstallStep);
var
  ResultCode: Integer;
  WallpaperFolder: String;
  DeleteConfig: Boolean;
  DeleteWallpapers: Boolean;
  KeptItems: String;
  TaskFilter: String;
begin
  { Kill running processes BEFORE trying to delete files }
  if CurUninstallStep = usUninstall then
  begin
    { Stop the tray app }
    KillProcess('BingWallpaperTray.exe');
    { Stop the main app if running }
    KillProcess('BingWallpaperDownloader.exe');
    { Give processes time to fully terminate }
    Sleep(500);
  end;
  
  if CurUninstallStep = usPostUninstall then
  begin
    { Remove scheduled tasks: in "all users" mode those of every user
      (BingWallpaperDownloader_<user>), otherwise only our own. The plain
      name is the legacy machine-wide task of version 1.1.2 and older. }
    if IsAdminInstallMode then
      TaskFilter := 'BingWallpaperDownloader*'
    else
      TaskFilter := 'BingWallpaperDownloader_' + GetUserNameString;
    Exec('powershell.exe', '-NoProfile -NonInteractive -ExecutionPolicy Bypass -Command "' +
      'Get-ScheduledTask -TaskName ''' + TaskFilter + ''' -ErrorAction SilentlyContinue | ' +
      'Unregister-ScheduledTask -Confirm:$false -ErrorAction SilentlyContinue"',
      '', SW_HIDE, ewWaitUntilTerminated, ResultCode);
    Exec('schtasks.exe', '/Delete /TN "BingWallpaperDownloader" /F', '', SW_HIDE, ewWaitUntilTerminated, ResultCode);
    
    { Remove legacy startup shortcuts of version 1.1.2 and older }
    DeleteFile(ExpandConstant('{userstartup}\{#MyAppName}.lnk'));
    DeleteFile(ExpandConstant('{userstartup}\{#MyAppName} Manager.lnk'));
    
    { Read download folder from config BEFORE potentially deleting it }
    WallpaperFolder := GetDownloadFolderFromConfig();
    
    { Ask user about deleting configuration file }
    DeleteConfig := SuppressibleMsgBox('Do you want to delete your configuration file?' + #13#10 + #13#10 +
                           'This contains your settings (download folder, market, resolution, etc.)' + #13#10 + #13#10 +
                           'Location: ' + ExpandConstant('{userappdata}\BingWallpaperDownloader'), 
                           mbConfirmation, MB_YESNO, IDNO) = IDYES;
    
    { Ask user about deleting downloaded wallpapers }
    DeleteWallpapers := SuppressibleMsgBox('Do you want to delete all downloaded wallpapers?' + #13#10 + #13#10 +
                               'Location: ' + WallpaperFolder, 
                               mbConfirmation, MB_YESNO, IDNO) = IDYES;
    
    { Delete config if requested }
    if DeleteConfig then
    begin
      DelTree(ExpandConstant('{userappdata}\BingWallpaperDownloader'), True, True, True);
    end;
    
    { Delete wallpapers if requested. Only delete files the downloader creates
      (YYYY-MM-DD_*.ext) and remove the folder only if it is empty afterwards:
      the user may have picked an existing folder such as "Pictures" itself,
      and DelTree on it would wipe all of their other pictures. }
    if DeleteWallpapers then
    begin
      if DirExists(WallpaperFolder) then
      begin
        DelTree(AddBackslash(WallpaperFolder) + '????-??-??_*.jpg', False, True, False);
        DelTree(AddBackslash(WallpaperFolder) + '????-??-??_*.png', False, True, False);
        DelTree(AddBackslash(WallpaperFolder) + '????-??-??_*.webp', False, True, False);
        DelTree(AddBackslash(WallpaperFolder) + '????-??-??_*.bmp', False, True, False);
        RemoveDir(WallpaperFolder);
      end;
    end;
    
    { Show info about kept data if any }
    if (not DeleteConfig) or (not DeleteWallpapers) then
    begin
      KeptItems := 'The following items have been kept:' + #13#10 + #13#10;
      
      if not DeleteConfig then
        KeptItems := KeptItems + '• Configuration: ' + ExpandConstant('{userappdata}\BingWallpaperDownloader') + #13#10;
      
      if not DeleteWallpapers then
        KeptItems := KeptItems + '• Wallpapers: ' + WallpaperFolder + #13#10;
      
      SuppressibleMsgBox(KeptItems, mbInformation, MB_OK, IDOK);
    end;
  end;
end;
