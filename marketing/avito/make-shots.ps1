# Генерация картинок для объявления Авито.
# Запуск: powershell -ExecutionPolicy Bypass -File .\marketing\avito\make-shots.ps1
# Требуется установленный Google Chrome.

$ErrorActionPreference = "Stop"
$root = (Resolve-Path (Join-Path $PSScriptRoot "..\..")).Path
$outDir = $PSScriptRoot
$shots = Join-Path $outDir ".shots"

$chrome = @(
  "$env:ProgramFiles\Google\Chrome\Application\chrome.exe",
  "${env:ProgramFiles(x86)}\Google\Chrome\Application\chrome.exe"
) | Where-Object { Test-Path $_ } | Select-Object -First 1

if (-not $chrome) { throw "Google Chrome не найден" }

New-Item -ItemType Directory -Force $shots | Out-Null
Copy-Item (Join-Path $root "demos\shino\index.html")        (Join-Path $shots "shino.html")  -Force
Copy-Item (Join-Path $root "demos\dental-chat\index.html")  (Join-Path $shots "dental.html") -Force
Copy-Item (Join-Path $root "demos\price-parser\index.html") (Join-Path $shots "parser.html") -Force

function Read-Text($path) { [IO.File]::ReadAllText((Resolve-Path $path)) }
function Save-Text($path, $text) { [IO.File]::WriteAllText((Resolve-Path $path), $text, [Text.UTF8Encoding]::new($false)) }

# Убираем всё, что похоже на контакт: плашки демо, телефон, ники.
$t = Read-Text (Join-Path $shots "shino.html")
$t = [regex]::Replace($t, '(?s)<div class="ribbon">.*?</div>', '')
$t = [regex]::Replace($t, '(?s)<a class="phone".*?</a>', '')
$t = $t.Replace('<div>Демо-сайт · Линар · @Lin_Mukhamedyarov</div>', '')
Save-Text (Join-Path $shots "shino.html") $t

$t = Read-Text (Join-Path $shots "dental.html")
$t = [regex]::Replace($t, '(?s)<div class="ribbon">.*?</div>', '')
$t = $t.Replace('animation:pop .18s ease-out', '')
$auto = @'
<script>
setTimeout(function(){ var b = document.querySelectorAll('#quick button'); if (b[0]) b[0].click(); }, 1000);
setTimeout(function(){ var b = document.querySelectorAll('#quick button'); if (b[1]) b[1].click(); }, 1900);
</script>
'@
$t = $t.Replace('</body>', $auto + '</body>')
Save-Text (Join-Path $shots "dental.html") $t

$t = Read-Text (Join-Path $shots "parser.html")
$t = [regex]::Replace($t, '(?s)<div class="ribbon">.*?</div>', '')
$t = $t.Replace('Написать @Lin_Mukhamedyarov', 'Обсудить проект')
$t = $t.Replace('Демо · данные вымышленные · Линар, Челябинск · +7 993 653-55-24', 'Демо · данные вымышленные')
Save-Text (Join-Path $shots "parser.html") $t

$profile = Join-Path $env:TEMP ("chrome-shot-" + [guid]::NewGuid().ToString())

function New-Shot($file, $name, $width, $height) {
  $full = (Resolve-Path $file).Path
  $uri = ([Uri]$full).AbsoluteUri
  $out = Join-Path $outDir $name
  $args = @(
    "--headless=new",
    "--disable-gpu",
    "--hide-scrollbars",
    "--force-device-scale-factor=1",
    "--user-data-dir=$profile",
    "--window-size=$width,$height",
    "--virtual-time-budget=4500",
    "--screenshot=$out",
    $uri
  )
  $proc = Start-Process -FilePath $chrome -ArgumentList $args -Wait -PassThru -WindowStyle Hidden
  if (-not (Test-Path $out)) { throw "Не удалось сделать скриншот: $name (код $($proc.ExitCode))" }
  Write-Output "OK: $name"
}

New-Shot (Join-Path $outDir "cover.html") "01-cover.png" 1200 900
New-Shot (Join-Path $root "index.html") "02-portfolio.png" 1280 960
New-Shot (Join-Path $shots "shino.html") "03-shino.png" 1280 960
New-Shot (Join-Path $shots "dental.html") "04-bot.png" 1280 960
New-Shot (Join-Path $shots "parser.html") "05-parser.png" 1280 960

Remove-Item $shots -Recurse -Force

Add-Type -AssemblyName System.Drawing
Get-ChildItem (Join-Path $outDir "*.png") | Sort-Object Name | ForEach-Object {
  $img = [System.Drawing.Image]::FromFile($_.FullName)
  "{0}: {1}x{2}, {3:N0} KB" -f $_.Name, $img.Width, $img.Height, ($_.Length / 1KB)
  $img.Dispose()
}
