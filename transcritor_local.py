#!/usr/bin/env python3
"""
Transcritor de Áudio em Lote - LOCAL (sem API, sem internet depois do 1º uso)

Usa o Whisper (biblioteca faster-whisper) rodando no seu computador.
Os áudios NÃO saem da sua máquina. Gera CSV, Excel e Word.

Instalação (uma vez):
    pip install faster-whisper openpyxl python-docx

Uso:
    python transcritor_local.py                      (abre janela para escolher a pasta)
    python transcritor_local.py "C:\\audios"          (transcreve todos os áudios da pasta)
    python transcritor_local.py "C:\\audios" --modelo medium --tempo

Opções:
    --modelo  tiny | base | small | medium | large-v3   (padrão: small)
              Maior = mais preciso, porém mais lento e mais pesado.
    --idioma  pt | en | es | fr | de | auto             (padrão: pt)
    --tempo   inclui marcações de tempo [MM:SS] no texto
    --saida   pasta onde salvar os arquivos             (padrão: dentro da pasta dos áudios)

O modelo é baixado automaticamente na primeira execução (small ~ 500 MB).
"""
import argparse
import csv
import sys
import time
from datetime import date
from pathlib import Path

EXTENSOES = {".mp3", ".wav", ".ogg", ".m4a", ".aac", ".flac", ".wma",
             ".opus", ".amr", ".aiff", ".webm", ".mp4"}


def escolher_pasta():
    """Abre uma janela para escolher a pasta; se não der, pergunta no terminal."""
    try:
        import tkinter as tk
        from tkinter import filedialog
        raiz = tk.Tk()
        raiz.withdraw()
        raiz.attributes("-topmost", True)
        pasta = filedialog.askdirectory(title="Escolha a pasta com os áudios")
        raiz.destroy()
        return pasta
    except Exception:
        return input("Caminho da pasta com os áudios: ").strip().strip('"')


def fmt_tempo(segundos):
    s = int(segundos)
    return f"{s // 60:02d}:{s % 60:02d}"


def listar_audios(pasta):
    return sorted(p for p in pasta.iterdir()
                  if p.is_file() and p.suffix.lower() in EXTENSOES)


def transcrever(modelo, caminho, idioma, com_tempo):
    segmentos, info = modelo.transcribe(
        str(caminho),
        language=None if idioma == "auto" else idioma,
        vad_filter=True,        # ignora silêncios longos
        beam_size=5,
    )
    linhas = []
    for seg in segmentos:
        texto = seg.text.strip()
        if not texto:
            continue
        linhas.append(f"[{fmt_tempo(seg.start)}] {texto}" if com_tempo else texto)
    # Sem tempo: junta em parágrafo corrido; com tempo: uma linha por trecho
    texto_final = "\n".join(linhas) if com_tempo else " ".join(linhas)
    return texto_final, info.duration, info.language


def salvar_csv(linhas, caminho):
    cab = ["Arquivo", "Status", "Duração", "Idioma", "Transcrição"]
    with open(caminho, "w", newline="", encoding="utf-8-sig") as f:  # BOM = acentos ok no Excel
        w = csv.writer(f, delimiter=";", quoting=csv.QUOTE_ALL)
        w.writerow(cab)
        for r in linhas:
            w.writerow([r["arquivo"], r["status"], r["duracao"], r["idioma"], r["texto"]])


def salvar_excel(linhas, caminho):
    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Font
    wb = Workbook()
    ws = wb.active
    ws.title = "Transcrições"
    ws.append(["Arquivo", "Status", "Duração", "Idioma", "Transcrição"])
    for c in ws[1]:
        c.font = Font(bold=True)
    for r in linhas:
        ws.append([r["arquivo"], r["status"], r["duracao"], r["idioma"], r["texto"]])
    for col, larg in zip("ABCDE", (32, 14, 12, 10, 100)):
        ws.column_dimensions[col].width = larg
    for row in ws.iter_rows(min_row=2):
        row[4].alignment = Alignment(wrap_text=True, vertical="top")
    ws.freeze_panes = "A2"
    wb.save(caminho)


def salvar_word(linhas, caminho):
    from docx import Document
    doc = Document()
    doc.add_heading("Relatório de Transcrições de Áudio", level=0)
    for i, r in enumerate(linhas, 1):
        doc.add_heading(f"{i}. {r['arquivo']}", level=2)
        meta = doc.add_paragraph(f"Duração: {r['duracao']} | Idioma: {r['idioma']} | Status: {r['status']}")
        meta.runs[0].italic = True
        for linha in (r["texto"] or "(sem texto)").split("\n"):
            doc.add_paragraph(linha)
    doc.save(caminho)


def main():
    ap = argparse.ArgumentParser(description="Transcrição local em lote com Whisper")
    ap.add_argument("pasta", nargs="?", help="pasta com os áudios")
    ap.add_argument("--modelo", default="small",
                    choices=["tiny", "base", "small", "medium", "large-v3"])
    ap.add_argument("--idioma", default="pt", choices=["pt", "en", "es", "fr", "de", "auto"])
    ap.add_argument("--tempo", action="store_true", help="incluir marcações [MM:SS]")
    ap.add_argument("--saida", help="pasta de saída")
    args = ap.parse_args()

    pasta = Path(args.pasta or escolher_pasta() or "")
    if not pasta.is_dir():
        sys.exit("Pasta não encontrada. Nada a fazer.")

    audios = listar_audios(pasta)
    if not audios:
        sys.exit(f"Nenhum áudio encontrado em: {pasta}")

    saida = Path(args.saida) if args.saida else pasta
    saida.mkdir(parents=True, exist_ok=True)

    try:
        from faster_whisper import WhisperModel
    except ImportError:
        sys.exit("Falta instalar as bibliotecas:\n  pip install faster-whisper openpyxl python-docx")

    print(f"Carregando modelo '{args.modelo}' (na 1ª vez baixa o modelo, pode demorar)...")
    modelo = WhisperModel(args.modelo, device="auto", compute_type="int8")

    print(f"{len(audios)} áudio(s) encontrado(s).\n")
    linhas = []
    inicio = time.time()
    for i, arq in enumerate(audios, 1):
        print(f"[{i}/{len(audios)}] {arq.name} ... ", end="", flush=True)
        t0 = time.time()
        try:
            texto, dur, idioma = transcrever(modelo, arq, args.idioma, args.tempo)
            linhas.append({"arquivo": arq.name, "status": "Concluído",
                           "duracao": fmt_tempo(dur), "idioma": idioma, "texto": texto})
            # Também salva um .txt ao lado, para não perder nada se o lote for interrompido
            (saida / f"{arq.stem}.txt").write_text(texto, encoding="utf-8")
            print(f"ok ({time.time() - t0:.0f}s)")
        except Exception as e:  # um arquivo com problema não derruba o lote
            linhas.append({"arquivo": arq.name, "status": "Erro", "duracao": "",
                           "idioma": "", "texto": f"ERRO: {e}"})
            print(f"ERRO: {e}")

    base = saida / f"transcricoes_lote_{date.today().isoformat()}"
    salvar_csv(linhas, base.with_suffix(".csv"))
    salvar_excel(linhas, base.with_suffix(".xlsx"))
    salvar_word(linhas, base.with_suffix(".docx"))

    ok = sum(1 for r in linhas if r["status"] == "Concluído")
    print(f"\nPronto: {ok}/{len(linhas)} transcritos em {time.time() - inicio:.0f}s.")
    print(f"Arquivos salvos em: {saida}")


if __name__ == "__main__":
    main()
