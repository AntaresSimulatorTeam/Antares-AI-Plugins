$ErrorActionPreference = 'Stop'
if ($env:OS -ne 'Windows_NT') { throw 'Ces tests DPAPI requierent Windows.' }

$root = Join-Path $env:TEMP ("simu-confluence-test-$([guid]::NewGuid().ToString('N'))")
$originalLocalAppData = $env:LOCALAPPDATA
$global:simuPromptCount = 0
$global:simuTokenToEnter = 'good'
$global:simuAcceptedTokens = @('good')
$global:simuNetworkFailure = $false
$global:simuJiraBase = [UriBuilder]::new('https', 'jira-test.rte-france.com').Uri.GetLeftPart([UriPartial]::Authority)
$global:simuConfluenceBase = [UriBuilder]::new('https', 'confluence-test.rte-france.com').Uri.GetLeftPart([UriPartial]::Authority)

function Read-Host {
    param([string] $Prompt, [switch] $AsSecureString)
    $global:simuPromptCount++
    return (ConvertTo-SecureString $global:simuTokenToEnter -AsPlainText -Force)
}

function Invoke-WebRequest {
    param($Uri, $Headers, [switch] $UseBasicParsing, $TimeoutSec, $MaximumRedirection, $ErrorAction)
    if ($global:simuNetworkFailure) { throw 'Echec reseau de test' }
    if ($Uri -ne "$global:simuConfluenceBase/rest/api/user/current") {
        throw 'URL de test inattendue.'
    }
    $token = $Headers.Authorization -replace '^Bearer ', ''
    $json = if ($global:simuAcceptedTokens -ccontains $token) {
        '{"type":"known","username":"test-user"}'
    } else {
        '{"type":"anonymous"}'
    }
    return [pscustomobject]@{ RawContentStream = [IO.MemoryStream]::new([Text.Encoding]::UTF8.GetBytes($json)) }
}

function Assert-True([bool] $Value, [string] $Message) {
    if (-not $Value) { throw $Message }
}

function Assert-Throws([scriptblock] $Action, [string] $Expected) {
    $caught = $null
    try { & $Action } catch { $caught = $_.Exception.Message }
    if (-not $caught -or $caught -notlike "*$Expected*") {
        throw "Erreur attendue '$Expected', obtenue : $caught"
    }
}

try {
    $env:LOCALAPPDATA = $root
    $configDirectory = Join-Path $root 'AntaresAI\JiraDirectApi'
    New-Item -ItemType Directory -Path $configDirectory -Force | Out-Null
    $config = @{ jiraBaseUrl = $global:simuJiraBase; confluenceBaseUrl = $global:simuConfluenceBase } | ConvertTo-Json
    [IO.File]::WriteAllText((Join-Path $configDirectory 'config.json'), $config)
    $skillDirectory = Split-Path -Parent $PSScriptRoot
    . (Join-Path $skillDirectory 'scripts\confluence-auth.ps1')
    . (Join-Path $skillDirectory 'scripts\jira-skill-config.ps1')
    . (Join-Path $skillDirectory 'scripts\review-config.ps1')
    $configure = Join-Path $skillDirectory 'scripts\configure-confluence-pat.ps1'

    Assert-Throws { Get-SimuReviewConfig } 'Configuration de la revue absente'
    Assert-Throws { Save-SimuReviewConfig -BoardId 'not-a-number' -ParentPageId '2' -SpaceKey 'TEAM' } 'invalide'
    Save-SimuReviewConfig -BoardId '1' -ParentPageId '2' -SpaceKey 'TEAM'
    $scope = Get-SimuReviewConfig
    Assert-True ($scope.boardId -eq '1' -and $scope.parentPageId -eq '2' -and $scope.spaceKey -eq 'TEAM') 'Le scope local doit etre relu fidelement.'

    Assert-True ($null -eq (Get-SimuConfluenceStoredPat)) 'Un PAT absent doit etre detecte.'
    & $configure -TerminalPrompt
    Assert-True ($global:simuPromptCount -eq 1) 'La configuration initiale doit demander le PAT.'
    $connection = New-SimuConfluenceConnection
    Remove-SimuConfluenceConnection $connection
    Assert-True ($null -eq $connection.Headers.Authorization) 'La connexion doit effacer son header.'

    Assert-Throws { & $configure -TerminalPrompt } 'existe deja'
    Assert-Throws { & $configure -TerminalPrompt -ExpiredConfirmed } 'fonctionne'
    Assert-True ($global:simuPromptCount -eq 1) 'Un PAT existant ou valide ne doit pas etre redemande.'
    $global:simuNetworkFailure = $true
    Assert-Throws { & $configure -TerminalPrompt -ExpiredConfirmed } 'Echec reseau'
    Assert-True ($global:simuPromptCount -eq 1) 'Une erreur reseau ne doit pas declencher de demande.'
    $global:simuNetworkFailure = $false

    $global:simuAcceptedTokens = @('new-good')
    Assert-Throws { New-SimuConfluenceConnection } 'non authentifie'
    $global:simuTokenToEnter = 'bad'
    Assert-Throws { & $configure -TerminalPrompt -ExpiredConfirmed } 'non authentifie'
    $global:simuAcceptedTokens = @('good')
    $connection = New-SimuConfluenceConnection
    Remove-SimuConfluenceConnection $connection

    $global:simuAcceptedTokens = @('new-good')
    $global:simuTokenToEnter = 'new-good'
    & $configure -TerminalPrompt -ExpiredConfirmed
    $connection = New-SimuConfluenceConnection
    Remove-SimuConfluenceConnection $connection
    Assert-True ($global:simuPromptCount -eq 3) 'Le renouvellement confirme doit demander le PAT.'
    Write-Output 'Tests PAT Confluence : OK'
}
finally {
    $env:LOCALAPPDATA = $originalLocalAppData
    if (Test-Path -LiteralPath $root) { Remove-Item -LiteralPath $root -Recurse -Force }
    Remove-Item Function:\Read-Host, Function:\Invoke-WebRequest -ErrorAction SilentlyContinue
    Remove-Variable simuPromptCount, simuTokenToEnter, simuAcceptedTokens, simuNetworkFailure, simuJiraBase, simuConfluenceBase -Scope Global -ErrorAction SilentlyContinue
}
