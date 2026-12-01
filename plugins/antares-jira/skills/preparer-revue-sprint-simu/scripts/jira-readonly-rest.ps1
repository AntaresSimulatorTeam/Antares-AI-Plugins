function New-JiraReadOnlyConnection {
    $nativeBuffer = [IntPtr]::Zero
    $secureToken = $null
    $encryptedToken = $null
    $token = $null
    $headers = $null

    try {
        if ($env:OS -eq 'Windows_NT') {
            $credentialPath = Join-Path $env:LOCALAPPDATA 'AntaresAI\JiraDirectApi\jira-pat.dpapi'
            if (-not (Test-Path -LiteralPath $credentialPath -PathType Leaf)) {
                throw 'Jira PAT is not configured. Run this skill''s scripts/configure-jira-pat.ps1; never paste it into chat.'
            }
            $encryptedToken = (Get-Content -LiteralPath $credentialPath -Raw -Encoding ASCII).Trim()
            if ([string]::IsNullOrWhiteSpace($encryptedToken)) {
                throw 'The encrypted Jira PAT file is empty; configure the PAT again.'
            }
            $secureToken = ConvertTo-SecureString -String $encryptedToken
            $nativeBuffer = [Runtime.InteropServices.Marshal]::SecureStringToBSTR($secureToken)
            $token = [Runtime.InteropServices.Marshal]::PtrToStringBSTR($nativeBuffer)
        }
        elseif ($PSVersionTable.PSEdition -eq 'Core' -and $IsLinux) {
            if ($PSVersionTable.PSVersion.Major -lt 7) {
                throw 'Linux requires PowerShell 7 (pwsh) or later.'
            }
            $secretTool = Get-Command 'secret-tool' -ErrorAction SilentlyContinue
            if ($null -eq $secretTool) {
                throw "Linux PAT storage requires 'secret-tool' (libsecret-tools) and an accessible Secret Service keyring."
            }
            $tokenOutput = & $secretTool.Source lookup service AntaresAI account JiraDirectApi 2>$null
            if ($LASTEXITCODE -ne 0) {
                throw "Jira PAT is not available in the Secret Service keyring; configure it with this skill's scripts/configure-jira-pat.ps1."
            }
            $token = (@($tokenOutput) -join "`n").TrimEnd("`r", "`n")
            if ([string]::IsNullOrWhiteSpace($token)) {
                throw 'The Secret Service keyring contains no Jira PAT; configure it again.'
            }
        }
        else {
            throw 'Jira REST scripts support Windows and Linux only.'
        }

        $headers = @{
            Authorization = "Bearer $token"
            Accept        = 'application/json'
        }
        return [pscustomobject]@{
            Headers = $headers
            NativeBuffer = $nativeBuffer
            SecureToken = $secureToken
        }
    }
    catch {
        if ($headers) { $headers.Authorization = $null }
        if ($nativeBuffer -ne [IntPtr]::Zero) {
            [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($nativeBuffer)
        }
        if ($secureToken) { $secureToken.Dispose() }
        throw
    }
    finally {
        Remove-Variable token, encryptedToken, tokenOutput, secretTool -ErrorAction SilentlyContinue
    }
}

function Invoke-JiraReadOnlyGet {
    param(
        [Parameter(Mandatory = $true)]
        [string] $BaseUrl,

        [Parameter(Mandatory = $true)]
        [string] $Path,

        [Parameter(Mandatory = $true)]
        [hashtable] $Headers
    )

    try {
        return Invoke-RestMethod `
            -Uri "$BaseUrl$Path" `
            -Method Get `
            -Headers $Headers `
            -MaximumRedirection 0 `
            -TimeoutSec 45 `
            -ErrorAction Stop
    }
    catch {
        $statusCode = $null
        $responseBody = [string]$_.ErrorDetails.Message
        if ($_.Exception.Response -and $_.Exception.Response.StatusCode) {
            $statusCode = [int]$_.Exception.Response.StatusCode
        }
        if ([string]::IsNullOrWhiteSpace($responseBody) -and
            $_.Exception.Response -is [System.Net.HttpWebResponse]) {
            $responseStream = $_.Exception.Response.GetResponseStream()
            if ($responseStream) {
                $reader = New-Object System.IO.StreamReader($responseStream)
                try {
                    $responseBody = $reader.ReadToEnd()
                }
                finally {
                    $reader.Dispose()
                }
            }
        }
        if ($responseBody.Length -gt 1000) {
            $responseBody = $responseBody.Substring(0, 1000)
        }
        if ($statusCode) {
            if (-not [string]::IsNullOrWhiteSpace($responseBody)) {
                throw "Jira API GET failed at $Path (HTTP $statusCode): $responseBody"
            }
            throw "Jira API GET failed at $Path (HTTP $statusCode)."
        }
        if (-not [string]::IsNullOrWhiteSpace($responseBody)) {
            throw "Jira API GET failed at $Path (connection or response error): $responseBody"
        }
        throw "Jira API GET failed at $Path (connection or response error)."
    }
}

function Remove-JiraReadOnlyConnection {
    param([Parameter(Mandatory = $true)][psobject] $Connection)

    if ($Connection.Headers) { $Connection.Headers.Authorization = $null }
    if ($Connection.NativeBuffer -ne [IntPtr]::Zero) {
        [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($Connection.NativeBuffer)
    }
    if ($Connection.SecureToken) { $Connection.SecureToken.Dispose() }
}
