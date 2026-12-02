# Converte o roteiro da apresentacao em PDF, usando o Word instalado.
#
# Rode antes:  python docs/apresentacao/gerar_roteiro_docx.py
# Feche o Word: com o .docx aberto, a gravacao falha.
#
#     powershell -ExecutionPolicy Bypass -File docs/apresentacao/gerar_roteiro_pdf.ps1

$docx = Join-Path $PSScriptRoot 'Roteiro-apresentacao.docx'
$pdf = Join-Path $PSScriptRoot 'Roteiro-apresentacao.pdf'

if (-not (Test-Path $docx)) {
    Write-Output "Nao achei $docx. Rode antes: python docs/apresentacao/gerar_roteiro_docx.py"
    exit 1
}
if (Get-Process WINWORD -ErrorAction SilentlyContinue) {
    Write-Output 'Ha um Word aberto. Feche-o antes de gerar o PDF.'
    exit 1
}

$word = New-Object -ComObject Word.Application
$word.Visible = $false
$word.DisplayAlerts = 0
$doc = $word.Documents.Open($docx, $false, $true)
$doc.Repaginate()
Write-Output ('paginas: ' + $doc.ComputeStatistics(2))
$doc.SaveAs2($pdf, 17)
$doc.Close(0)
$word.Quit()
Write-Output "gerado: $pdf"
