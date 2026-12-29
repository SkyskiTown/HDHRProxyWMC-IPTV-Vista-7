param([Parameter(Mandatory=$true)][ValidateSet('View','Print')][string]$Mode)
$ErrorActionPreference = 'Stop'
$word = $null; $doc = $null; $isolated = $false; $leaveOpen = $false; $oldBackground = $null; $printFolder = $null; $openedHere = $false
try {
    # PowerShell 2.0 has no ConvertFrom-Json or $scriptRoot in .ps1 scripts.
    $scriptRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
    $python = 'C:\Program Files\Python38\python.exe'
    if (-not (Test-Path -LiteralPath $python -PathType Leaf)) {
        $found = Get-Command python.exe -ErrorAction SilentlyContinue
        if (-not $found) { throw 'Install Python 3.8.10 and rerun HDHRProxy.' }
        $python = $found.Source
    }
    $validator = Join-Path $scriptRoot 'validate_current.py'
    if (-not (Test-Path -LiteralPath $validator -PathType Leaf)) { throw 'Channel list validator missing.' }
    $result = @(& $python $validator $scriptRoot)
    if ($LASTEXITCODE -ne 0 -or $result.Count -ne 1 -or [string]::IsNullOrEmpty($result[0])) {
        throw 'Channel list validation failed. Restart HDHRProxy to regenerate the document.'
    }
    $path = [string]$result[0]
    # Use Word itself, not whatever application owns the .docx extension.
    $word = New-Object -ComObject Word.Application
    $isolated = ($word.Documents.Count -eq 0)
    if ($Mode -eq 'Print') {
        # Use an independent copy so printing never closes a document the user
        # already has open, even if COM returns an existing Word session.
        $printFolder = Join-Path ([IO.Path]::GetTempPath()) ('HDHRProxyPrint-' + [Guid]::NewGuid().ToString('N'))
        New-Item -ItemType Directory -Path $printFolder | Out-Null
        $printPath = Join-Path $printFolder 'ChannelList.docx'
        Copy-Item -LiteralPath $path -Destination $printPath
        $path = $printPath
    } else {
        foreach ($openDoc in $word.Documents) {
            if ($openDoc.FullName -eq $path) { $doc = $openDoc; break }
        }
    }
    # FileName, ConfirmConversions, ReadOnly, AddToRecentFiles.
    if (-not $doc) { $doc = $word.Documents.Open($path, $false, $true, $false); $openedHere = $true }
    $word.Visible = $true
    $doc.Activate(); $word.Activate()
    if ($Mode -eq 'View') { $leaveOpen = $true; return }
    # Word's native Print dialog. Show() prints only after user confirms.
    # Force foreground printing so closing our document cannot cancel a job.
    $oldBackground = $word.Options.PrintBackground
    $word.Options.PrintBackground = $false
    $dialog = $word.Dialogs.Item(88)
    $null = $dialog.Show()
} catch {
    Add-Type -AssemblyName System.Windows.Forms
    [void][System.Windows.Forms.MessageBox]::Show(('Unable to open/print the HDHRProxy channel list. Microsoft Word desktop is required. '+$_.Exception.Message), 'HDHRProxy Channel List', 'OK', 'Error')
    exit 1
} finally {
    if ($word -and $null -ne $oldBackground) { try { $word.Options.PrintBackground = $oldBackground } catch {} }
    if (-not $leaveOpen) {
        if ($doc -and $openedHere) { try { $doc.Close(0) } catch {} }
        if ($word -and $isolated) { try { if ($word.Documents.Count -eq 0) { $word.Quit(0) } } catch {} }
    }
    if ($printFolder) { try { Remove-Item -LiteralPath $printFolder -Recurse -Force -ErrorAction Stop } catch {} }
}
