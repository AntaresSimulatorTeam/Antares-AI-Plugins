[CmdletBinding()]
param(
    [switch] $ExpiredConfirmed,
    [switch] $TerminalPrompt
)

$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot 'confluence-auth.ps1')
. (Join-Path $PSScriptRoot 'jira-skill-config.ps1')

function Read-SimuConfluencePat {
    if ($TerminalPrompt -or $env:OS -ne 'Windows_NT') {
        return (Read-Host 'PAT Confluence (saisie masquee; ne pas le coller dans le chat)' -AsSecureString)
    }
    if (-not [Environment]::UserInteractive -or
        [Threading.Thread]::CurrentThread.GetApartmentState() -ne [Threading.ApartmentState]::STA) {
        throw 'Fenetre de saisie indisponible. Relancer avec -TerminalPrompt dans un terminal local.'
    }

    Add-Type -AssemblyName System.Windows.Forms
    Add-Type -AssemblyName System.Drawing
    $form = New-Object System.Windows.Forms.Form
    $tokenBox = New-Object System.Windows.Forms.TextBox
    $plainToken = $null
    try {
        $form.Text = 'Configurer le PAT Confluence RTE'
        $form.StartPosition = [System.Windows.Forms.FormStartPosition]::CenterScreen
        $form.FormBorderStyle = [System.Windows.Forms.FormBorderStyle]::FixedDialog
        $form.MaximizeBox = $false
        $form.MinimizeBox = $false
        $form.ShowInTaskbar = $true
        $form.TopMost = $true
        $form.ClientSize = New-Object System.Drawing.Size(500, 155)

        $label = New-Object System.Windows.Forms.Label
        $label.Location = New-Object System.Drawing.Point(16, 14)
        $label.Size = New-Object System.Drawing.Size(468, 43)
        $label.Text = 'Creez un PAT personnel dans Confluence, puis collez-le ici. Il ne sera pas transmis dans le chat.'
        $form.Controls.Add($label)

        $tokenBox.Location = New-Object System.Drawing.Point(18, 62)
        $tokenBox.Size = New-Object System.Drawing.Size(464, 24)
        $tokenBox.UseSystemPasswordChar = $true
        $tokenBox.ShortcutsEnabled = $true
        $form.Controls.Add($tokenBox)

        $okButton = New-Object System.Windows.Forms.Button
        $okButton.Location = New-Object System.Drawing.Point(286, 108)
        $okButton.Size = New-Object System.Drawing.Size(105, 30)
        $okButton.Text = 'Valider'
        $okButton.DialogResult = [System.Windows.Forms.DialogResult]::OK
        $form.Controls.Add($okButton)

        $cancelButton = New-Object System.Windows.Forms.Button
        $cancelButton.Location = New-Object System.Drawing.Point(395, 108)
        $cancelButton.Size = New-Object System.Drawing.Size(87, 30)
        $cancelButton.Text = 'Annuler'
        $cancelButton.DialogResult = [System.Windows.Forms.DialogResult]::Cancel
        $form.Controls.Add($cancelButton)
        $form.AcceptButton = $okButton
        $form.CancelButton = $cancelButton
        $form.Add_Shown({ $tokenBox.Focus() })

        if ($form.ShowDialog() -ne [System.Windows.Forms.DialogResult]::OK) {
            throw 'Configuration du PAT annulee; aucun nouveau PAT enregistre.'
        }
        $plainToken = $tokenBox.Text
        if ([string]::IsNullOrWhiteSpace($plainToken)) { throw 'Le PAT ne peut pas etre vide.' }
        $secureToken = New-Object System.Security.SecureString
        foreach ($character in $plainToken.ToCharArray()) { $secureToken.AppendChar($character) }
        $secureToken.MakeReadOnly()
        return $secureToken
    }
    finally {
        $tokenBox.Clear()
        $form.Dispose()
        $plainToken = $null
    }
}

# Resolve and validate the configured host before prompting.
$null = Get-JiraSkillConfig
$existing = Get-SimuConfluenceStoredPat
if ($existing) {
    $existing.Dispose()
    if (-not $ExpiredConfirmed) {
        throw 'Un PAT Confluence existe deja. Ne pas le remplacer sauf si son expiration est confirmee.'
    }
    try {
        $current = New-SimuConfluenceConnection
    }
    catch {
        $status = if ($_.Exception.Response -and $_.Exception.Response.StatusCode) {
            [int]$_.Exception.Response.StatusCode
        } else { $null }
        if ($status -ne 401 -and $_.Exception.Message -notlike 'PAT Confluence non authentifie*') {
            throw
        }
    }
    if ($current) {
        Remove-SimuConfluenceConnection $current
        throw 'Le PAT Confluence existant fonctionne : aucun remplacement necessaire.'
    }
}
elseif ($ExpiredConfirmed) {
    throw 'Aucun PAT Confluence existant : relancer sans -ExpiredConfirmed.'
}

$secure = Read-SimuConfluencePat
if (-not $secure -or $secure.Length -eq 0) {
    if ($secure) { $secure.Dispose() }
    throw 'PAT vide; aucun changement effectue.'
}
$buffer = [IntPtr]::Zero
$headers = $null
try {
    $buffer = [Runtime.InteropServices.Marshal]::SecureStringToBSTR($secure)
    $token = [Runtime.InteropServices.Marshal]::PtrToStringBSTR($buffer)
    $headers = @{ Authorization = "Bearer $token"; Accept = 'application/json' }
    Test-SimuConfluenceIdentity -Headers $headers
    Save-SimuConfluencePat -SecureToken $secure -ExpiredConfirmed:$ExpiredConfirmed
    Write-Output 'PAT Confluence authentifie et stocke localement pour la revue Simu.'
}
finally {
    if ($headers) { $headers.Authorization = $null }
    if ($buffer -ne [IntPtr]::Zero) { [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($buffer) }
    $secure.Dispose()
    $token = $null
}
