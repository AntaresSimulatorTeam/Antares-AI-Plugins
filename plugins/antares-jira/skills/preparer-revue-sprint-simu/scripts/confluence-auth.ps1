function Get-SimuConfluenceStoredPat {
    if ($env:OS -eq 'Windows_NT') {
        $path = Join-Path $env:LOCALAPPDATA 'AntaresAI\ConfluenceReviewSimu\confluence-pat.dpapi'
        if (-not (Test-Path -LiteralPath $path -PathType Leaf)) { return $null }
        $encrypted = (Get-Content -LiteralPath $path -Raw -Encoding ASCII).Trim()
        if ([string]::IsNullOrWhiteSpace($encrypted)) { throw 'Le fichier du PAT Confluence est vide.' }
        return (ConvertTo-SecureString -String $encrypted)
    }

    if ($PSVersionTable.PSEdition -ne 'Core' -or -not $IsLinux) {
        throw 'Le stockage du PAT Confluence prend en charge Windows et PowerShell 7 sous Linux.'
    }
    $tool = Get-Command 'secret-tool' -ErrorAction SilentlyContinue
    if (-not $tool) { throw 'secret-tool et un trousseau Secret Service accessible sont requis.' }
    $info = New-Object System.Diagnostics.ProcessStartInfo
    $info.FileName = $tool.Source
    $info.Arguments = 'lookup service AntaresAI account ConfluenceReviewSimu'
    $info.UseShellExecute = $false
    $info.RedirectStandardOutput = $true
    $info.RedirectStandardError = $true
    $process = New-Object System.Diagnostics.Process
    try {
        $process.StartInfo = $info
        if (-not $process.Start()) { throw 'Impossible de demarrer secret-tool.' }
        $value = $process.StandardOutput.ReadToEnd().TrimEnd("`r", "`n")
        $errorText = $process.StandardError.ReadToEnd()
        $process.WaitForExit()
        if ($process.ExitCode -ne 0) {
            if ($process.ExitCode -eq 1 -and -not $value -and -not $errorText) { return $null }
            throw 'Impossible de lire le trousseau Secret Service.'
        }
        if ([string]::IsNullOrWhiteSpace($value)) { throw 'Le PAT Confluence du trousseau est vide.' }
        return (ConvertTo-SecureString -String $value -AsPlainText -Force)
    }
    finally {
        $value = $null
        $process.Dispose()
    }
}

function Test-SimuConfluenceIdentity {
    param([Parameter(Mandatory = $true)][hashtable] $Headers)

    $base = (Get-JiraSkillConfig).ConfluenceBaseUrl
    $response = Invoke-WebRequest -Uri "$base/rest/api/user/current" -Headers $Headers `
        -UseBasicParsing -TimeoutSec 45 -MaximumRedirection 0 -ErrorAction Stop
    $user = [Text.Encoding]::UTF8.GetString($response.RawContentStream.ToArray()) | ConvertFrom-Json
    if ($user.type -ne 'known' -or
        ([string]::IsNullOrWhiteSpace([string]$user.username) -and
         [string]::IsNullOrWhiteSpace([string]$user.userKey))) {
        throw 'PAT Confluence non authentifie : Confluence ne reconnait pas une identite utilisateur. L expiration n est pas etablie.'
    }
}

function New-SimuConfluenceConnection {
    $secure = Get-SimuConfluenceStoredPat
    if (-not $secure) { throw 'PAT Confluence absent pour la revue Simu.' }
    $buffer = [IntPtr]::Zero
    $headers = $null
    try {
        $buffer = [Runtime.InteropServices.Marshal]::SecureStringToBSTR($secure)
        $token = [Runtime.InteropServices.Marshal]::PtrToStringBSTR($buffer)
        $headers = @{ Authorization = "Bearer $token"; Accept = 'application/json' }
        Test-SimuConfluenceIdentity -Headers $headers
        return [pscustomobject]@{ Headers = $headers; NativeBuffer = $buffer; SecureToken = $secure }
    }
    catch {
        if ($headers) { $headers.Authorization = $null }
        if ($buffer -ne [IntPtr]::Zero) { [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($buffer) }
        $secure.Dispose()
        throw
    }
    finally { $token = $null }
}

function Remove-SimuConfluenceConnection {
    param([Parameter(Mandatory = $true)][psobject] $Connection)
    if ($Connection.Headers) { $Connection.Headers.Authorization = $null }
    if ($Connection.NativeBuffer -ne [IntPtr]::Zero) {
        [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($Connection.NativeBuffer)
    }
    if ($Connection.SecureToken) { $Connection.SecureToken.Dispose() }
}

function Save-SimuConfluencePat {
    param(
        [Parameter(Mandatory = $true)][Security.SecureString] $SecureToken,
        [switch] $ExpiredConfirmed
    )
    $existing = Get-SimuConfluenceStoredPat
    if ($existing) {
        $existing.Dispose()
        if (-not $ExpiredConfirmed) { throw 'Un PAT Confluence existe deja; remplacement refuse sans expiration confirmee.' }
    }
    if ($env:OS -eq 'Windows_NT') {
        $directory = Join-Path $env:LOCALAPPDATA 'AntaresAI\ConfluenceReviewSimu'
        New-Item -ItemType Directory -Path $directory -Force | Out-Null
        $path = Join-Path $directory 'confluence-pat.dpapi'
        $temporaryPath = Join-Path $directory ("confluence-pat.$([guid]::NewGuid().ToString('N')).tmp")
        try {
            $encrypted = ConvertFrom-SecureString -SecureString $SecureToken
            [IO.File]::WriteAllText($temporaryPath, $encrypted, [Text.Encoding]::ASCII)
            if (-not $ExpiredConfirmed -and (Test-Path -LiteralPath $path)) {
                throw 'Un PAT Confluence est apparu pendant la configuration; remplacement refuse.'
            }
            Move-Item -LiteralPath $temporaryPath -Destination $path -Force:$ExpiredConfirmed
        }
        finally {
            if (Test-Path -LiteralPath $temporaryPath) { Remove-Item -LiteralPath $temporaryPath -Force }
        }
        return
    }

    $tool = Get-Command 'secret-tool' -ErrorAction Stop
    $buffer = [IntPtr]::Zero
    $process = New-Object System.Diagnostics.Process
    try {
        $buffer = [Runtime.InteropServices.Marshal]::SecureStringToBSTR($SecureToken)
        $value = [Runtime.InteropServices.Marshal]::PtrToStringBSTR($buffer)
        $info = New-Object System.Diagnostics.ProcessStartInfo
        $info.FileName = $tool.Source
        $info.Arguments = 'store --label=AntaresAI-ConfluenceReviewSimu service AntaresAI account ConfluenceReviewSimu'
        $info.UseShellExecute = $false
        $info.RedirectStandardInput = $true
        $info.RedirectStandardError = $true
        $process.StartInfo = $info
        if (-not $process.Start()) { throw 'Impossible de demarrer secret-tool.' }
        $process.StandardInput.Write($value)
        $process.StandardInput.Close()
        $errorText = $process.StandardError.ReadToEnd()
        $process.WaitForExit()
        if ($process.ExitCode -ne 0) { throw 'Impossible de stocker le PAT Confluence dans le trousseau.' }
        $stored = Get-SimuConfluenceStoredPat
        if (-not $stored) { throw 'PAT transmis au trousseau, mais relecture impossible.' }
        try {
            $storedBuffer = [Runtime.InteropServices.Marshal]::SecureStringToBSTR($stored)
            try {
                if ([Runtime.InteropServices.Marshal]::PtrToStringBSTR($storedBuffer) -cne $value) {
                    throw 'PAT transmis au trousseau, mais verification de la relecture echouee.'
                }
            }
            finally { [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($storedBuffer) }
        }
        finally { $stored.Dispose() }
    }
    finally {
        if ($buffer -ne [IntPtr]::Zero) { [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($buffer) }
        $value = $null
        $process.Dispose()
    }
}
