$ErrorActionPreference = 'Stop'
$Project = 'C:\rental-control-system'
$Index = Join-Path $Project 'app\static\index.html'
$Styles = Join-Path $Project 'app\static\styles.css'
$PatchStyles = Join-Path $PSScriptRoot 'app\static\contracts.css'
if (-not (Test-Path $Index)) { throw "No existe $Index" }
if (-not (Test-Path $Styles)) { throw "No existe $Styles" }
$indexText = [System.IO.File]::ReadAllText($Index, [System.Text.Encoding]::UTF8)
if ($indexText -match 'id="contract-module"') { throw 'El módulo de contratos ya existe; no se aplicó el parche para evitar duplicados.' }
$stylesText = [System.IO.File]::ReadAllText($Styles, [System.Text.Encoding]::UTF8)
if ($stylesText -notmatch 'Módulo de contratos') {
  $stylesText += "`r`n" + [System.IO.File]::ReadAllText($PatchStyles, [System.Text.Encoding]::UTF8)
  [System.IO.File]::WriteAllText($Styles, $stylesText, [System.Text.UTF8Encoding]::new($false))
}
$propertyAdmin = Join-Path $Project 'app\routers\property_admin.py'
Copy-Item (Join-Path $PSScriptRoot 'app\routers\property_admin.py') $propertyAdmin -Force
Copy-Item (Join-Path $PSScriptRoot 'app\static\index.html') $Index -Force
Copy-Item (Join-Path $PSScriptRoot 'app\static\contracts.js') (Join-Path $Project 'app\static\contracts.js') -Force
Write-Host 'PATCH_008_FILES_INSTALLED=OK'
Write-Host 'Reinicie el servidor FastAPI y ejecute las pruebas indicadas en las instrucciones.'
