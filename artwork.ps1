$ErrorActionPreference = 'Stop'
$target = Join-Path $PSScriptRoot 'ui/pages/missing.jpg'
$source = 'https://static.vecteezy.com/system/resources/thumbnails/004/141/669/small/no-photo-or-blank-image-icon-loading-images-or-missing-image-mark-image-not-available-or-image-coming-soon-sign-simple-nature-silhouette-in-frame-isolated-illustration-vector.jpg'
if (!(Test-Path $target)) {
    Invoke-WebRequest -Uri $source -OutFile $target -MaximumRetryCount 2 -TimeoutSec 30
}
Add-Type -AssemblyName System.Drawing
$image = [Drawing.Image]::FromFile($target)
Write-Host "Fallback artwork $($image.Width)x$($image.Height)"
$image.Dispose()
