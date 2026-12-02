param(
    [Parameter(Mandatory=$true)][ValidatePattern('^[a-zA-Z0-9_-]+$')][string]$Label,
    [switch]$IncludeDatabases
)
$ErrorActionPreference = 'Stop'
$project = (Resolve-Path -LiteralPath (Join-Path $PSScriptRoot '..')).Path
$folder = Join-Path $project 'tmp/checkpoints/2026-11-30'
$final = Join-Path $folder $Label
if (Test-Path -LiteralPath $final) { throw "Ya existe el checkpoint $Label." }
$stage = Join-Path $folder ('.partial-' + [guid]::NewGuid())
New-Item -ItemType Directory -Path $stage -Force | Out-Null
$sourceNames = @('src','tests','config','scripts','docs','assets','README.md','CONTEXT.md','CAMBIOS_NOCTURNOS.md','Plan_2_semanas_Benito_Juarez.html','pyproject.toml','requirements.txt')
$sourcePaths = $sourceNames | ForEach-Object { Join-Path $project $_ }
Compress-Archive -LiteralPath $sourcePaths -DestinationPath (Join-Path $stage 'codigo.zip')
$artifacts = @('data/processed/afluencia_357c406ceadd_summary.json','data/processed/bj_catalog_summary.json','outputs/perfiles_metro_2025/profiles_summary.json','outputs/piloto_nocturno/pilot_summary.json','outputs/mapa_catalogos_bj.html','outputs/presentacion_borrador/presentacion_benito_juarez_borrador_v2.pptx','CAMBIOS_NOCTURNOS.md')
if ($IncludeDatabases) {
    $artifacts += @('data/processed/historico.duckdb','data/processed/bj_catalog.duckdb','data/processed/bj_boundary.gpkg','outputs/piloto_nocturno/pilot.duckdb')
}
foreach ($relative in $artifacts) {
    $inputPath = Join-Path $project $relative
    if (Test-Path -LiteralPath $inputPath) {
        if (Test-Path -LiteralPath ($inputPath + '.wal')) { throw "Finaliza la escritura en $relative antes de copiar la base." }
        Copy-Item -LiteralPath $inputPath -Destination $stage
    }
}
$files = Get-ChildItem -LiteralPath $stage -File | ForEach-Object {
    [ordered]@{file=$_.Name; bytes=$_.Length; sha256=(Get-FileHash -LiteralPath $_.FullName).Hash}
}
[ordered]@{checkpoint=$Label; utc=[datetime]::UtcNow.ToString('o'); files=@($files)} |
    ConvertTo-Json -Depth 4 | Set-Content -LiteralPath (Join-Path $stage 'CHECKPOINT.json') -Encoding utf8
Rename-Item -LiteralPath $stage -NewName $Label
Write-Output $final
