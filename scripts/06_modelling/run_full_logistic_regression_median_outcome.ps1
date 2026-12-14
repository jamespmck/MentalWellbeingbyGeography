$ErrorActionPreference = "Stop"

$ProjectRoot = Split-Path -Parent (Split-Path -Parent $PSScriptRoot)
$ScriptPath = Join-Path $ProjectRoot "scripts\06_modelling\01_full_logistic_regression_median_outcome.R"

if (-not (Test-Path -LiteralPath $ScriptPath)) {
    throw "R script not found: $ScriptPath"
}



$rscript = Get-Command Rscript -ErrorAction SilentlyContinue
if (-not $rscript) {
    $candidatePaths = @(
        "C:\Program Files\R\R-4.5.2\bin\Rscript.exe",
        "C:\Program Files\R\R-4.5.2\bin\x64\Rscript.exe"
    )

    $candidatePaths += Get-ChildItem -LiteralPath "C:\Program Files\R" -Recurse -Filter Rscript.exe -ErrorAction SilentlyContinue |
        Select-Object -ExpandProperty FullName

    $rscriptPath = $candidatePaths |
        Where-Object { Test-Path -LiteralPath $_ } |
        Select-Object -First 1

    if (-not $rscriptPath) {
        throw "Rscript was not found on PATH or under C:\Program Files\R. Open the R script in Positron/R, or install R/add Rscript to PATH."
    }
} else {
    $rscriptPath = $rscript.Source
}

Write-Host "Using Rscript: $rscriptPath"
& $rscriptPath $ScriptPath
if ($LASTEXITCODE -ne 0) { throw "R analysis failed with exit code $LASTEXITCODE" }
