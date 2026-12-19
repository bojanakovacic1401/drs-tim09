from io import BytesIO
from pathlib import Path
from xml.sax.saxutils import escape
from reportlab.lib import colors
from reportlab.lib.enums import TA_RIGHT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, KeepTogether
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont

GREEN = colors.HexColor('#235b42')
PALE = colors.HexColor('#edf3ed')
INK = colors.HexColor('#18352b')


def fonts():
    directory = Path(__file__).resolve().parent.parent / 'assets' / 'fonts'
    if 'Hiking' not in pdfmetrics.getRegisteredFontNames():
        pdfmetrics.registerFont(TTFont('Hiking', str(directory / 'DejaVuSans.ttf')))
        pdfmetrics.registerFont(TTFont('HikingBold', str(directory / 'DejaVuSans-Bold.ttf')))
        pdfmetrics.registerFontFamily('Hiking', normal='Hiking', bold='HikingBold')


def build_pdf(snapshot):
    fonts()
    stream = BytesIO()
    document = SimpleDocTemplate(stream, pagesize=A4, rightMargin=42, leftMargin=42,
        topMargin=44, bottomMargin=46, title='Izveštaj platforme za planinarske staze', author='DRS Planinarske staze')
    body = ParagraphStyle('Body', fontName='Hiking', fontSize=10, leading=15, textColor=INK, spaceAfter=8)
    heading = ParagraphStyle('Heading', parent=body, fontName='HikingBold', fontSize=15, leading=20, spaceBefore=15, spaceAfter=9)
    title = ParagraphStyle('Title', parent=heading, fontSize=23, leading=29, textColor=GREEN, spaceBefore=2)
    small = ParagraphStyle('Small', parent=body, fontSize=8.5, leading=12, textColor=colors.HexColor('#526b5b'))
    white = ParagraphStyle('TableHeader', parent=small, fontName='HikingBold', textColor=colors.white, spaceAfter=0)
    cell = ParagraphStyle('Cell', parent=body, fontSize=9, leading=13, spaceAfter=0)
    number = ParagraphStyle('Number', parent=cell, alignment=TA_RIGHT)
    def p(text, style=body):
        return Paragraph(escape(str(text)), style)
    def table(rows, widths, header=False):
        result = Table(rows, colWidths=widths, repeatRows=1 if header else 0, hAlign='LEFT')
        commands = [('VALIGN', (0,0), (-1,-1), 'TOP'), ('LEFTPADDING',(0,0),(-1,-1),10),
                    ('RIGHTPADDING',(0,0),(-1,-1),10), ('TOPPADDING',(0,0),(-1,-1),9),
                    ('BOTTOMPADDING',(0,0),(-1,-1),9), ('LINEBELOW',(0,0),(-1,-1),0.4,colors.HexColor('#d7e1d7'))]
        if header:
            commands += [('BACKGROUND',(0,0),(-1,0),GREEN), ('ROWBACKGROUNDS',(0,1),(-1,-1),[colors.white, PALE])]
        else:
            commands += [('BACKGROUND',(0,0),(-1,-1),PALE)]
        result.setStyle(TableStyle(commands))
        return result
    width = A4[0] - 84
    when = snapshot['generated_at'][:19].replace('T', ' ') + ' UTC'
    story = [p('PLANINARSKE STAZE I USPONI', small), p('Izveštaj platforme', title),
             p('Pregled podataka u trenutku generisanja', body), p('Generisano ' + when, small), Spacer(1,10)]
    counts = snapshot['counts']
    summary = [['Korisnici ukupno (planinari i autori)', counts['users']], ['Planinari', counts['hikers']],
               ['Autori', counts['authors']], ['Objavljene staze', counts['trails']],
               ['Zabeleženi prelasci', counts['completions']]]
    story.append(table([[p(label, cell), p(value, number)] for label,value in summary], [width*0.78,width*0.22]))
    story.append(p('Top pet autora', heading))
    if snapshot['top_authors']:
        rows = [[p('Autor',white),p('Prosek',white),p('Ocene',white),p('Staze',white)]]
        for a in snapshot['top_authors']:
            rows.append([p(a['first_name']+' '+a['last_name'],cell),
                         p(f"{a['average_rating']:.2f}" if a['rating_count'] else '-',number),
                         p(a['rating_count'],number),p(a['trail_count'],number)])
        story.append(table(rows,[width*0.53,width*0.17,width*0.15,width*0.15],header=True))
        story.append(Spacer(1,8))
        story.append(p('Rangiranje po proseku svih ocena autorovih staza, zatim broju ocena i ID-u autora.',small))
    else:
        story.append(p('Još nema autora na platformi.'))
    most = snapshot['most_visited_range']
    section = [p('Najposećeniji planinski masiv', heading)]
    section.append(p(most['name'] if most else 'Još nema zabeleženih prelazaka.'))
    if most:
        section.append(p(f"Zabeleženih prelazaka: {most['completions']}"))
    story.append(KeepTogether(section))
    story.append(p('Masivi se grupišu nezavisno od velikih slova i okolnih razmaka. Pri istom broju prelazaka prikazan je prvi masiv abecedno. Administratorski nalozi su izuzeti iz ukupnog broja korisnika.',small))
    def footer(canvas, doc):
        canvas.saveState()
        canvas.setStrokeColor(colors.HexColor('#d7e1d7'))
        canvas.line(42,35,A4[0]-42,35)
        canvas.setFont('Hiking',8)
        canvas.setFillColor(INK)
        canvas.drawString(42,22,'DRS 2026/2027 | Administratorski izveštaj')
        canvas.drawRightString(A4[0]-42,22,f'Strana {doc.page}')
        canvas.restoreState()
    document.build(story,onFirstPage=footer,onLaterPages=footer)
    return stream.getvalue()
