# 0004: Nada AGPL ou GPL ligado ao núcleo

Status: aceito · Data: 2026-11-05 · Decisores: Everton Ferreira

## Contexto

O código pode virar produto fechado no futuro. Algumas ferramentas de referência são GPL
(ExifTool, veraPDF em uma das licenças) ou AGPL (PyMuPDF).

## Decisão

- Bibliotecas ligadas ao processo do motor: só licenças permissivas ou de cópia fraca
  por arquivo (Apache-2.0, MIT, BSD, PSF, MPL-2.0, LGPL usada como biblioteca dinâmica).
- Ferramentas GPL rodam como **processo externo** atrás de uma porta (veraPDF, ExifTool).
- PyMuPDF (AGPL) não é usado: PDF é renderizado com pypdfium2 (Apache-2.0/BSD-3).

Dependências atuais do núcleo: NumPy (BSD), OpenCV (Apache-2.0), Pillow (MIT-CMU),
pypdfium2 (Apache-2.0/BSD-3), PyYAML (MIT), jsonschema (MIT), FastAPI/Starlette (MIT),
uvicorn (BSD), python-multipart (Apache-2.0), pg8000 (BSD-3-Clause, com scramp MIT-0,
asn1crypto MIT, python-dateutil BSD-3-Clause e tzdata Apache-2.0), ReportLab (BSD-3-Clause,
gera o PDF do relatório por caixa; traz charset-normalizer, MIT).

Modelos e inferência: onnxruntime (MIT), tokenizers (Apache-2.0); modelos
PP-LCNet_x1_0_doc_ori, PP-OCRv5_mobile_det e PP-OCRv5_mobile_rec (Apache-2.0) e
trocr-small-handwritten (MIT), listados com SHA-256 em `models.lock.json`. Nada de
PyTorch na imagem.

No web app não há janela desktop nem empacotador: pywebview e PyInstaller ficam só no
repositório do programa desktop (`app-beta`).

## Consequências

- Toda dependência nova exige registrar a licença neste ADR no mesmo PR.
- Revisão jurídica antes de qualquer distribuição comercial.
