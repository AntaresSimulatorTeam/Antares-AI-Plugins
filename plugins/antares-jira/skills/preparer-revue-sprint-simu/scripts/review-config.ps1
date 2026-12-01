function Get-SimuReviewConfigPath {
    if ($env:OS -eq 'Windows_NT') {
        return (Join-Path $env:LOCALAPPDATA 'AntaresAI\ConfluenceReviewSimu\scope.json')
    }
    if ($PSVersionTable.PSEdition -eq 'Core' -and $IsLinux) {
        $root = if ($env:XDG_CONFIG_HOME) { $env:XDG_CONFIG_HOME } else { Join-Path $HOME '.config' }
        return (Join-Path $root 'AntaresAI/ConfluenceReviewSimu/scope.json')
    }
    throw 'La configuration prend en charge Windows et PowerShell 7 sous Linux.'
}

function Assert-SimuReviewScope {
    param([string] $BoardId, [string] $ParentPageId, [string] $SpaceKey)
    if ($BoardId -notmatch '^[1-9][0-9]*$' -or
        $ParentPageId -notmatch '^[1-9][0-9]*$' -or
        $SpaceKey -notmatch '^[A-Za-z0-9][A-Za-z0-9_-]*$') {
        throw 'Board, page parente ou espace invalide.'
    }
}

function Get-SimuReviewConfig {
    $path = Get-SimuReviewConfigPath
    if (-not (Test-Path -LiteralPath $path -PathType Leaf)) {
        throw 'Configuration de la revue absente : demander le board Simu et la page parente.'
    }
    $config = Get-Content -LiteralPath $path -Raw -Encoding UTF8 | ConvertFrom-Json
    Assert-SimuReviewScope -BoardId $config.boardId -ParentPageId $config.parentPageId -SpaceKey $config.spaceKey
    return $config
}

function Save-SimuReviewConfig {
    param(
        [Parameter(Mandatory = $true)][string] $BoardId,
        [Parameter(Mandatory = $true)][string] $ParentPageId,
        [Parameter(Mandatory = $true)][string] $SpaceKey
    )
    Assert-SimuReviewScope -BoardId $BoardId -ParentPageId $ParentPageId -SpaceKey $SpaceKey
    $path = Get-SimuReviewConfigPath
    $directory = Split-Path -Parent $path
    New-Item -ItemType Directory -Path $directory -Force | Out-Null
    $json = @{ boardId = $BoardId; parentPageId = $ParentPageId; spaceKey = $SpaceKey } | ConvertTo-Json
    [IO.File]::WriteAllText($path, $json, [Text.UTF8Encoding]::new($false))
}
