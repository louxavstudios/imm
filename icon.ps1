$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Drawing
$source = 'https://icarus.wiki.gg/images/Icarus_Emblem.png?3e0996'
$png = Join-Path $PSScriptRoot 'emblem.png'
if (!(Test-Path -LiteralPath $png)) {
    Invoke-WebRequest -Uri $source -OutFile $png -MaximumRetryCount 2 -TimeoutSec 30
}
$image = [Drawing.Image]::FromFile($png)
if ($image.RawFormat.Guid -ne [Drawing.Imaging.ImageFormat]::Png.Guid) { throw 'Expected PNG artwork' }
Write-Host "Icarus emblem $($image.Width)x$($image.Height) $((Get-FileHash $png).Hash)"
$sizes = @(16,20,24,32,40,48,64,128,256)
$stream = [IO.MemoryStream]::new()
$writer = [IO.BinaryWriter]::new($stream)
$writer.Write([uint16]0)
$writer.Write([uint16]1)
$writer.Write([uint16]$sizes.Count)
$offset = 6 + 16 * $sizes.Count
$frames = [Collections.Generic.List[byte[]]]::new()
foreach ($size in $sizes) {
    $bitmap = [Drawing.Bitmap]::new($size, $size)
    $graphics = [Drawing.Graphics]::FromImage($bitmap)
    $graphics.InterpolationMode = [Drawing.Drawing2D.InterpolationMode]::HighQualityBicubic
    $graphics.PixelOffsetMode = [Drawing.Drawing2D.PixelOffsetMode]::HighQuality
    $scale = $size / [Math]::Max($image.Width, $image.Height)
    $width = [int]($image.Width * $scale)
    $height = [int]($image.Height * $scale)
    $graphics.DrawImage($image, [int](($size-$width)/2), [int](($size-$height)/2), $width, $height)
    $graphics.Dispose()
    $frame = [IO.MemoryStream]::new()
    $bitmap.Save($frame, [Drawing.Imaging.ImageFormat]::Png)
    $frames.Add($frame.ToArray())
    $writer.Write([byte]($size % 256))
    $writer.Write([byte]($size % 256))
    $writer.Write([uint16]0)
    $writer.Write([uint16]1)
    $writer.Write([uint16]32)
    $writer.Write([uint32]$frame.Length)
    $writer.Write([uint32]$offset)
    $offset += $frame.Length
    $frame.Dispose()
    $bitmap.Dispose()
}
foreach ($bytes in $frames) { $writer.Write($bytes) }
[IO.File]::WriteAllBytes((Join-Path $PSScriptRoot 'imm.ico'), $stream.ToArray())
$writer.Dispose()
$image.Dispose()
