# Gera o PDF do TCC a partir do .docx, usando o Word instalado.
#
# O PDF e o arquivo que vai para a grafica: nele a paginacao ja esta
# resolvida e nao depende da maquina que abrir. O .docx depende da fonte
# e da versao do Word, e pode repaginar na hora de imprimir.
#
# Uso, na raiz do repositorio:
#     powershell -ExecutionPolicy Bypass -File docs/TCC/gerar_pdf.ps1
#
# Feche o Word antes de rodar: com o .docx aberto, a gravacao falha.

$docx = Join-Path $PSScriptRoot 'TCC-Lector.docx'
$pdf = Join-Path $PSScriptRoot 'TCC-LerComigo.pdf'

if (-not (Test-Path $docx)) {
    Write-Output "Nao achei $docx. Rode antes: python docs/TCC/gerar_docx.py"
    exit 1
}
if (Get-Process WINWORD -ErrorAction SilentlyContinue) {
    Write-Output 'Ha um Word aberto. Feche-o antes de gerar o PDF.'
    exit 1
}

Write-Output 'abrindo o Word...'
$word = New-Object -ComObject Word.Application
$word.Visible = $false
$word.DisplayAlerts = 0          # wdAlertsNone: nada de caixa de dialogo
$doc = $word.Documents.Open($docx, $false, $true)

# Preenche o campo do sumario com os numeros de pagina reais. Sem isto o
# PDF sai com o texto de reserva, sem paginacao.
$doc.Fields.Update() | Out-Null
$doc.Repaginate()
Write-Output ('paginas: ' + $doc.ComputeStatistics(2))   # wdStatisticPages

$doc.SaveAs2($pdf, 17)                                   # wdFormatPDF
$doc.Close(0)
$word.Quit()
Write-Output "gerado: $pdf"
