# Rasterize the five authored glyphs for the two-row street marking.
param([string]$Output = (Join-Path $PSScriptRoot 'T_PedestrianPriority.png'))
$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Drawing
$font = [Drawing.FontFamily]::new('Yu Gothic')
$canvas = [Drawing.Bitmap]::new(1024,1024,[Drawing.Imaging.PixelFormat]::Format32bppArgb)
$graphics = [Drawing.Graphics]::FromImage($canvas)
$graphics.SmoothingMode = [Drawing.Drawing2D.SmoothingMode]::AntiAlias
$paint = [Drawing.SolidBrush]::new([Drawing.Color]::FromArgb(255,225,226,217))
$format = [Drawing.StringFormat]::GenericTypographic
try {
    $graphics.Clear([Drawing.Color]::Transparent)
    $rows = @('歩行者','優先')
    for ($row=0; $row -lt $rows.Count; $row++) {
        $word = $rows[$row]
        $pitch = 316
        for ($i=0; $i -lt $word.Length; $i++) {
            $path = [Drawing.Drawing2D.GraphicsPath]::new()
            $matrix = [Drawing.Drawing2D.Matrix]::new()
            try {
                $path.AddString([string]$word[$i],$font,[int][Drawing.FontStyle]::Bold,512,
                    [Drawing.PointF]::Empty,$format)
                $b = $path.GetBounds()
                $centerX = 512+($i-($word.Length-1)/2)*$pitch
                $centerY = 258+$row*506
                $matrix.Translate($centerX,$centerY)
                $matrix.Scale(0.605,0.978)
                $matrix.Translate(-($b.Left+$b.Width/2),-($b.Top+$b.Height/2))
                $path.Transform($matrix)
                $graphics.FillPath($paint,$path)
            } finally { $matrix.Dispose(); $path.Dispose() }
        }
    }
    $canvas.Save($Output,[Drawing.Imaging.ImageFormat]::Png)
} finally {
    $paint.Dispose(); $format.Dispose(); $graphics.Dispose(); $canvas.Dispose(); $font.Dispose()
}
