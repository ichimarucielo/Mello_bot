"""Export the value analysis and KPI catalog to a portable, typeset PDF."""
import html
import re
from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, PageBreak, CondPageBreak


ROOT = Path(__file__).resolve().parents[1]
NAVY = colors.HexColor("#102B46")
BLUE = colors.HexColor("#176AA5")
TEAL = colors.HexColor("#137C76")
GRAY = colors.HexColor("#536375")
WIDTH = A4[0] - 96


def inline(text):
    text = text.replace("—", "-").replace("–", "-").replace("‑", "-")
    text = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", text)
    text = html.escape(text)
    text = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", text)
    return re.sub(r"`([^`]+)`", r'<font name="Mono">\1</font>', text)


def styles():
    for name, file in [("Body", "arial.ttf"), ("BodyBold", "arialbd.ttf"), ("BodyItalic", "ariali.ttf"), ("Mono", "consola.ttf")]:
        pdfmetrics.registerFont(TTFont(name, f"C:/Windows/Fonts/{file}"))
    pdfmetrics.registerFontFamily("Body", normal="Body", bold="BodyBold", italic="BodyItalic", boldItalic="BodyBold")
    return {
        "body": ParagraphStyle("body", fontName="Body", fontSize=10, leading=14.2, textColor=NAVY, spaceAfter=8),
        "h1": ParagraphStyle("h1", fontName="BodyBold", fontSize=24, leading=29, textColor=NAVY, spaceAfter=16, keepWithNext=True),
        "h2": ParagraphStyle("h2", fontName="BodyBold", fontSize=15, leading=19, textColor=BLUE, spaceBefore=17, spaceAfter=10, keepWithNext=True),
        "h3": ParagraphStyle("h3", fontName="BodyBold", fontSize=11.5, leading=16, textColor=TEAL, spaceBefore=12, spaceAfter=7, keepWithNext=True),
        "cell": ParagraphStyle("cell", fontName="Body", fontSize=8.1, leading=11, textColor=NAVY, spaceAfter=0),
        "head": ParagraphStyle("head", fontName="BodyBold", fontSize=8.3, leading=11, textColor=colors.white),
        "code": ParagraphStyle("code", fontName="Mono", fontSize=8.5, leading=12, textColor=NAVY, backColor=colors.HexColor("#EEF3F8"), borderPadding=9, spaceAfter=12),
        "quote": ParagraphStyle("quote", fontName="BodyItalic", fontSize=10, leading=15, leftIndent=12, rightIndent=8, textColor=TEAL, spaceAfter=12),
    }


def markdown(text, style):
    lines = text.splitlines()
    result = []
    index = 0
    while index < len(lines):
        line = lines[index].strip()
        if not line:
            index += 1
            continue
        if line.startswith("```"):
            index += 1
            code = []
            while index < len(lines) and not lines[index].startswith("```"):
                code.append(html.escape(lines[index]).replace(" ", "&#160;"))
                index += 1
            result.append(Paragraph("<br/>".join(code), style["code"]))
            index += 1
            continue
        if line.startswith("|"):
            rows = []
            while index < len(lines) and lines[index].strip().startswith("|"):
                cells = [cell.strip() for cell in lines[index].strip().strip("|").split("|")]
                if not all(re.fullmatch(r":?-+:?", cell) for cell in cells):
                    rows.append(cells)
                index += 1
            count = len(rows[0])
            ratios = [0.28, 0.38, 0.34] if count == 3 else [0.19, 0.28, 0.35, 0.18]
            if len(ratios) != count:
                ratios = [1 / count] * count
            cells = [[Paragraph(inline(cell), style["head"] if number == 0 else style["cell"]) for cell in row] for number, row in enumerate(rows)]
            table = Table(cells, colWidths=[WIDTH * ratio for ratio in ratios], repeatRows=1, hAlign="LEFT")
            table.setStyle(TableStyle([
                ("BACKGROUND", (0, 0), (-1, 0), NAVY),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.HexColor("#F0F5F9"), colors.white]),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("LEFTPADDING", (0, 0), (-1, -1), 7), ("RIGHTPADDING", (0, 0), (-1, -1), 7),
                ("TOPPADDING", (0, 0), (-1, -1), 8), ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
                ("LINEBELOW", (0, 1), (-1, -1), 0.35, colors.HexColor("#D9E3EC")),
            ]))
            result += [table, Spacer(1, 10)]
            continue
        if line.startswith("#"):
            level = len(line) - len(line.lstrip("#"))
            heading_style = style[f"h{min(level, 3)}"]
            next_line = next((item.strip() for item in lines[index + 1:] if item.strip()), "")
            if next_line.startswith("|"):
                result.append(CondPageBreak(145))
                heading_style = ParagraphStyle("table_heading", parent=heading_style, keepWithNext=False)
            result.append(Paragraph(inline(line.lstrip("# ")), heading_style))
            index += 1
            continue
        if line.startswith(">"):
            block = []
            while index < len(lines) and lines[index].strip().startswith(">"):
                block.append(lines[index].strip().lstrip("> "))
                index += 1
            result.append(Paragraph(inline(" ".join(block)), style["quote"]))
            continue
        bullet = re.match(r"^(?:- |\d+\. )", line)
        block = [line[bullet.end():] if bullet else line]
        index += 1
        while index < len(lines) and lines[index].strip() and not re.match(r"^(?:#|\||>|```|- |\d+\. )", lines[index].strip()):
            block.append(lines[index].strip())
            index += 1
        paragraph = Paragraph(inline(" ".join(block)), style["body"], bulletText="-" if bullet else None)
        if bullet:
            paragraph.style = ParagraphStyle("list", parent=style["body"], leftIndent=12, bulletIndent=0)
        result.append(paragraph)
    return result


def footer(canvas, doc):
    canvas.setStrokeColor(colors.HexColor("#D5E0EA"))
    canvas.line(48, 44, A4[0] - 48, 44)
    canvas.setFont("Body", 8)
    canvas.setFillColor(GRAY)
    canvas.drawString(48, 29, "MELLO BOT | Análise de valor e KPIs | MVP")
    canvas.drawRightString(A4[0] - 48, 29, str(doc.page))
    if doc.page > 1:
        canvas.setFont("Body", 8)
        canvas.drawString(48, A4[1] - 30, "Evidências do piloto e critérios de acompanhamento")


def main():
    style = styles()
    output = ROOT / "output/pdf/MELLO_BOT_Analise_de_Valor_e_KPIs.pdf"
    output.parent.mkdir(parents=True, exist_ok=True)
    story = [Spacer(1, 63), Paragraph("MELLO BOT", style["h1"]),
             Paragraph("Análise de valor<br/>e indicadores do MVP", ParagraphStyle("cover", parent=style["h1"], fontSize=30, leading=37)),
             Spacer(1, 16), Paragraph("Evidências técnicas, seis análises prontas para apresentação e catálogo de 14 KPIs.", style["body"]),
             Paragraph("10 de outubro de 2026", style["body"]), Spacer(1, 23)]
    cards = [[Paragraph("<b>1.611 exceções</b><br/>equivalentes à referência", style["body"]), Paragraph("<b>623 notas em comum</b><br/>valores dentro da tolerância", style["body"])],
             [Paragraph("<b>Seis contratos</b><br/>na biblioteca reutilizável", style["body"]), Paragraph("<b>35,16% menos tempo</b><br/>no ensaio de saldo de 300 mil linhas", style["body"])]]
    table = Table(cards, colWidths=[WIDTH / 2] * 2)
    table.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#EDF4F8")), ("VALIGN", (0, 0), (-1, -1), "TOP"), ("TOPPADDING", (0, 0), (-1, -1), 16), ("BOTTOMPADDING", (0, 0), (-1, -1), 14), ("LEFTPADDING", (0, 0), (-1, -1), 15)]))
    story += [table, Spacer(1, 25), Paragraph("Resultados medidos são apresentados separadamente de metas e benefícios que ainda precisam de coleta operacional. Os valores das exceções não comprovam perdas financeiras.", style["body"]),
              Spacer(1, 15), Paragraph("Parte 1 - Proposta de valor e análises do piloto<br/>Parte 2 - Indicadores, metas propostas e visões recorrentes", style["body"]), PageBreak()]
    sources = [Spacer(1, 10), Paragraph("<b>Fontes e reprodução.</b> Documento consolidado a partir dos relatórios ANALISE_DE_VALOR.md e CATALOGO_KPIS.md. Evidências no repositório: reports/value/metrics.json, reports/pilot/comparison.json, reports/pilot/input_profile.json e reports/benchmarks/. Atualize os agregados com scripts/analyze_value.py; revise as narrativas antes de exportar uma nova versão.", ParagraphStyle("sources", parent=style["body"], fontSize=8.5, leading=12))]
    story[-1:-1] = sources
    story += markdown((ROOT / "reports/ANALISE_DE_VALOR.md").read_text(encoding="utf-8"), style)
    story += [Spacer(1, 24)]
    story += markdown((ROOT / "reports/CATALOGO_KPIS.md").read_text(encoding="utf-8"), style)

    doc = SimpleDocTemplate(str(output), pagesize=A4, rightMargin=48, leftMargin=48, topMargin=52, bottomMargin=58,
                            title="MELLO BOT - Análise de Valor e KPIs", author="MELLO BOT", subject="Evidências e indicadores do MVP")
    doc.build(story, onFirstPage=footer, onLaterPages=footer)
    print(str(output))


if __name__ == "__main__":
    main()
