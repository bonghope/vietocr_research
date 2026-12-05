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
from research_equations import DisplayEquation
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
    elif kind=='paragraph':
        text=item['text']
        if 'sigma_x = sigma' in text:
            before,after=text.split(' Với lọc sau resize, ',1)
            after=after.split(' để giữ mức làm mượt',1)[1]
            story.append(para(before+' Với lọc sau resize, mức làm mượt được điều chỉnh theo từng trục:'))
            story.append(DisplayEquation('sigma_x',CW,1));story.append(DisplayEquation('sigma_y',CW,2))
            story.append(para('Trong đó σ là mức lọc trên ảnh gốc; W và H là chiều rộng và chiều cao; các chỉ số in và out chỉ ảnh trước và sau resize. Cách điều chỉnh này giữ mức làm mượt'+after))
        elif text.startswith('CER = '):
            story.append(para('Các chỉ số được tính trên toàn bộ cặp nhãn và dự đoán của tập đánh giá:'))
            story.append(DisplayEquation('cer',CW,3));story.append(DisplayEquation('wer',CW,4));story.append(DisplayEquation('exact',CW,5))
            story.append(para('S, D và I lần lượt là số thao tác thay thế, xóa và chèn; tính theo ký tự cho CER và theo token tách bằng khoảng trắng cho WER. Các chỉ số char và word của N chỉ tổng ký tự và token của nhãn; correct chỉ số ảnh đúng toàn dòng, images chỉ tổng số ảnh. Các tỷ lệ được nhân 100 khi trình bày theo phần trăm.'))
            story.append(para('Đúng toàn dòng'+text.split('Đúng toàn dòng',1)[1]))
        else:story.append(para(text,'reference' if reference_section else 'body'))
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
layout=[];i=0
while i<len(story):
    if isinstance(story[i],Paragraph) and story[i].style.name=='heading' and i+1<len(story) and isinstance(story[i+1],KeepTogether):
        layout.append(KeepTogether([story[i]]+story[i+1]._content));i+=2
    else:layout.append(story[i]);i+=1
doc.build(layout)
print('PDF',target)
