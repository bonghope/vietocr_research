"""Build an editable-source, two-column Vietnamese research draft PDF."""
import json,html
from pathlib import Path
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.enums import TA_JUSTIFY,TA_CENTER,TA_LEFT
from reportlab.platypus import BaseDocTemplate,PageTemplate,Frame,Paragraph,Spacer,Table,TableStyle,Image,KeepTogether,NextPageTemplate
from PIL import Image as PILImage
ROOT=Path(__file__).resolve().parent/'paper'
content=json.loads((ROOT/'paper_content.json').read_text(encoding='utf-8'))
for name,file in [('Times','times.ttf'),('Times-Bold','timesbd.ttf'),('Times-Italic','timesi.ttf'),('Times-BoldItalic','timesbi.ttf')]:
    pdfmetrics.registerFont(TTFont(name,str(Path(r'C:\Windows\Fonts')/file)))
pdfmetrics.registerFontFamily('Times',normal='Times',bold='Times-Bold',italic='Times-Italic',boldItalic='Times-BoldItalic')
W,H=A4;M=38;GAP=20;CW=(W-2*M-GAP)/2
styles={
    'body':ParagraphStyle('body',fontName='Times',fontSize=9,leading=11.2,alignment=TA_JUSTIFY,firstLineIndent=10,spaceAfter=5,splitLongWords=True),
    'heading':ParagraphStyle('heading',fontName='Times-Bold',fontSize=10,leading=12,spaceBefore=8,spaceAfter=5,keepWithNext=True),
    'caption':ParagraphStyle('caption',fontName='Times-Italic',fontSize=8,leading=9.8,alignment=TA_CENTER,spaceAfter=4),
    'cell':ParagraphStyle('cell',fontName='Times',fontSize=7,leading=8.5),
    'header':ParagraphStyle('header',fontName='Times-Bold',fontSize=7,leading=8.5),
    'title':ParagraphStyle('title',fontName='Times-Bold',fontSize=15,leading=18,alignment=TA_CENTER),
    'english_title':ParagraphStyle('english_title',fontName='Times-Bold',fontSize=12,leading=14.5,alignment=TA_CENTER),
    'author':ParagraphStyle('author',fontName='Times-Bold',fontSize=10,leading=12,alignment=TA_CENTER),
    'affiliation':ParagraphStyle('affiliation',fontName='Times',fontSize=10,leading=12,alignment=TA_CENTER),
    'status':ParagraphStyle('status',fontName='Times-Italic',fontSize=8,leading=10,alignment=TA_CENTER,textColor=colors.HexColor('#475569')),
    'reference':ParagraphStyle('reference',fontName='Times',fontSize=8,leading=10,spaceAfter=5,splitLongWords=True),
}
def para(text,kind='body'):return Paragraph(html.escape(text),styles[kind])
title=para(content['title'],'title');_,TH=title.wrap(W-2*M,H)
english_title=para(content['title_en'],'english_title');_,EH=english_title.wrap(W-2*M,H)
author=para(content['author'],'author');_,AH=author.wrap(W-2*M,H)
affiliation=para(content['affiliation'],'affiliation');_,FH=affiliation.wrap(W-2*M,H)
first_top=H-M-TH-EH-AH-FH-36
def footer(canvas,doc):
    canvas.saveState();canvas.setFont('Times',8)
    canvas.setFillColor(colors.HexColor('#64748b'));canvas.drawString(M,22,'VietOCR - bản thảo thực nghiệm')
    canvas.drawRightString(W-M,22,str(doc.page));canvas.restoreState()
def first_page(canvas,doc):
    footer(canvas,doc)
    y=H-M
    title.drawOn(canvas,M,y-TH);y-=TH+7
    english_title.drawOn(canvas,M,y-EH);y-=EH+10
    author.drawOn(canvas,M,y-AH);y-=AH+3
    affiliation.drawOn(canvas,M,y-FH)
def frames(top):
    return [Frame(M,38,CW,top-38,leftPadding=0,rightPadding=0,topPadding=0,bottomPadding=0,id='left'),
            Frame(M+CW+GAP,38,CW,top-38,leftPadding=0,rightPadding=0,topPadding=0,bottomPadding=0,id='right')]
target=ROOT/'Ban_thao_nghien_cuu_VietOCR.pdf'
doc=BaseDocTemplate(str(target),pagesize=A4,leftMargin=M,rightMargin=M,topMargin=M,bottomMargin=38,
                    title=content['title'],author=content['author'],pageCompression=1)
doc.addPageTemplates([PageTemplate(id='first',frames=frames(first_top),onPage=first_page),PageTemplate(id='later',frames=frames(H-M),onPage=footer)])
story=[NextPageTemplate('later'),para('Tóm tắt','heading'),para(content['abstract']),
       para('Từ khóa: OCR tiếng Việt; VietOCR pretrained; làm mượt; tái lấy mẫu; đánh giá theo cặp.')]
reference_section=False;figure_number=0
for item in content['sections']:
    kind=item['kind']
    if kind=='heading':
        reference_section=item['text']=='Tài liệu tham khảo';story.append(para(item['text'],'heading'))
    elif kind=='paragraph':story.append(para(item['text'],'reference' if reference_section else 'body'))
    elif kind=='table':
        headers=item['headers'];n=len(headers)
        if n==4:widths=[CW*.22,CW*.31,CW*.22,CW*.25]
        elif n==5:widths=[CW*.27,CW*.19,CW*.18,CW*.18,CW*.18]
        else:widths=[CW/n]*n
        rows=[[para(s,'header') for s in headers]]+[[para(s,'cell') for s in row] for row in item['rows']]
        table=Table(rows,colWidths=widths,repeatRows=1,hAlign='CENTER')
        table.setStyle(TableStyle([('VALIGN',(0,0),(-1,-1),'TOP'),('BACKGROUND',(0,0),(-1,0),colors.HexColor('#edf2f7')),
                                  ('LINEABOVE',(0,0),(-1,0),.6,colors.black),('LINEBELOW',(0,0),(-1,0),.5,colors.black),
                                  ('LINEBELOW',(0,-1),(-1,-1),.5,colors.black),('LEFTPADDING',(0,0),(-1,-1),3),
                                  ('RIGHTPADDING',(0,0),(-1,-1),3),('TOPPADDING',(0,0),(-1,-1),3),('BOTTOMPADDING',(0,0),(-1,-1),3)]))
        caption=para(item['caption'],'caption')
        # All draft tables fit in one column and stay with their captions.
        story.append(KeepTogether([Spacer(1,5),caption,table,Spacer(1,6)]))
    elif kind=='figure':
        name=Path(item['file']).name
        files=[ROOT/f'heldout_{m}.png' for m in ['transformer','seq2seq']] if name=='heldout_test.png' else [ROOT/f'font_{m}.png' for m in ['transformer','seq2seq']]
        for file in files:
            figure_number+=1
            with PILImage.open(file) as im:width,height=im.size
            plot=Image(str(file),width=CW,height=CW*height/width)
            label=('So sánh cấu hình' if name=='heldout_test.png' else 'Kết quả theo font')+' - '+file.stem.rsplit('_',1)[1]
            story.append(KeepTogether([Spacer(1,5),plot,para(f'Hình {figure_number}. {label}.','caption'),Spacer(1,5)]))
doc.build(story)
print('PDF',target)
