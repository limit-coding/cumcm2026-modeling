param([Parameter(Mandatory=$true)][string]$CredentialPath,[switch]$IdentityOnly)
$ErrorActionPreference = 'Stop'
[Console]::OutputEncoding = New-Object System.Text.UTF8Encoding($false)
Add-Type -AssemblyName UIAutomationClient
Add-Type -AssemblyName UIAutomationTypes
$credential = Import-Clixml -LiteralPath $CredentialPath
if ($IdentityOnly) { Write-Output $credential.UserName; exit }
$processes = @(Get-Process -Name 'jammers-simulator' -ErrorAction SilentlyContinue)
if ($processes.Count -ne 1) { throw 'Expected one simulator window' }
. (Join-Path $PSScriptRoot 'window.ps1')
$window = [System.Windows.Automation.AutomationElement]::FromHandle([OfficialQuietWindowV2]::Find($processes[0].Id))
$elements = $window.FindAll([System.Windows.Automation.TreeScope]::Descendants,[System.Windows.Automation.Condition]::TrueCondition)
$teams = @($elements | Where-Object { $_.Current.ControlType.ProgrammaticName -eq 'ControlType.Edit' -and $_.Current.Name -eq '参赛队号' })
$passwords = @($elements | Where-Object { $_.Current.IsPassword -and $_.Current.ControlType.ProgrammaticName -eq 'ControlType.Edit' })
$buttons = @($elements | Where-Object { $_.Current.ControlType.ProgrammaticName -eq 'ControlType.Button' -and $_.Current.Name -eq '登录' -and $_.Current.IsEnabled })
if ($teams.Count -ne 1 -or $passwords.Count -ne 1 -or $buttons.Count -ne 1) { throw 'Login controls not uniquely identified' }
$teams[0].GetCurrentPattern([System.Windows.Automation.ValuePattern]::Pattern).SetValue($credential.UserName)
$passwords[0].GetCurrentPattern([System.Windows.Automation.ValuePattern]::Pattern).SetValue($credential.GetNetworkCredential().Password)
$buttons[0].GetCurrentPattern([System.Windows.Automation.InvokePattern]::Pattern).Invoke()
Write-Output '{"login_submitted":true}'
