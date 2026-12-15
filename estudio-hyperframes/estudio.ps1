# Lança o estúdio HyperFrames (open-source, Apache-2.0) com o FFmpeg local como motor.
# Uso: .\estudio.ps1 <comando do hyperframes> [args]   ex.: .\estudio.ps1 preview projeto-exemplo
$root = $PSScriptRoot
$env:HYPERFRAMES_FFMPEG_PATH  = Join-Path $root 'bin\ffmpeg.exe'
$env:HYPERFRAMES_FFPROBE_PATH = Join-Path $root 'bin\ffprobe.exe'
$env:HYPERFRAMES_NO_TELEMETRY = '1'
$env:DO_NOT_TRACK = '1'
$env:HYPERFRAMES_SKIP_SKILLS = '1'
if (-not (Test-Path (Join-Path $root 'node_modules\hyperframes'))) { Push-Location $root; npm install; Pop-Location }
if ($args.Count -eq 0) { $args = @('--help') }
# Comandos que recebem a pasta do projeto rodam dentro dela.
$projectCmds = 'preview','render','check','lint','snapshot','timeline','history','info','compositions','add'
if ($args.Count -ge 2 -and $projectCmds -contains $args[0] -and (Test-Path (Join-Path $root $args[1]) -PathType Container)) {
  Push-Location (Join-Path $root $args[1])
  try { node (Join-Path $root 'node_modules\hyperframes\bin\hyperframes.mjs') $args[0] @($args | Select-Object -Skip 2) }
  finally { Pop-Location }
} else {
  Push-Location $root
  try { node (Join-Path $root 'node_modules\hyperframes\bin\hyperframes.mjs') @args } finally { Pop-Location }
}
