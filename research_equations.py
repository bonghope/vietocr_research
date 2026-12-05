"""Display equations only; this module does not change experiment metrics."""
import re
from reportlab.platypus import Flowable
from reportlab.pdfbase import pdfmetrics

EQUATIONS={
 'sigma_x':('σ_x','σ × W_out','W_in'),
 'sigma_y':('σ_y','σ × H_out','H_in'),
 'cer':('CER','S + D + I','N_char'),
 'wer':('WER','S + D + I','N_word'),
 'exact':('Exact match','N_correct','N_images'),
}

def tokens(s):
    return re.findall(r'[A-Za-zσ]+(?:_[A-Za-z]+)?|[^A-Za-zσ]',s)

def math_width(s,size):
    total=0
    for token in tokens(s):
        if '_' in token:
            main,sub=token.split('_',1)
            total+=pdfmetrics.stringWidth(main,'Times-Italic',size)+pdfmetrics.stringWidth(sub,'Times',size*.7)
        else:total+=pdfmetrics.stringWidth(token,'Times',size)
    return total

def draw_math(canvas,s,x,y,size):
    for token in tokens(s):
        if '_' in token:
            main,sub=token.split('_',1);canvas.setFont('Times-Italic',size);canvas.drawString(x,y,main)
            x+=pdfmetrics.stringWidth(main,'Times-Italic',size)
            canvas.setFont('Times',size*.7);canvas.drawString(x,y-size*.25,sub)
            x+=pdfmetrics.stringWidth(sub,'Times',size*.7)
        else:
            canvas.setFont('Times',size);canvas.drawString(x,y,token)
            x+=pdfmetrics.stringWidth(token,'Times',size)

class DisplayEquation(Flowable):
    def __init__(self,key,width,number=None):
        super().__init__();self.key=key;self.width=width;self.height=37;self.number=number
    def draw(self):
        c=self.canv;lhs,num,den=EQUATIONS[self.key];size=10
        prefix=lhs+' = ';pw=math_width(prefix,size)
        fw=max(math_width(num,size),math_width(den,size))+10
        x=(self.width-pw-fw)/2;y=17
        draw_math(c,prefix,x,y-2,size)
        fx=x+pw
        draw_math(c,num,fx+(fw-math_width(num,size))/2,y+7,size)
        c.setLineWidth(.6);c.line(fx,y+3,fx+fw,y+3)
        draw_math(c,den,fx+(fw-math_width(den,size))/2,y-10,size)
        if self.number is not None:
            c.setFont('Times',9);c.drawRightString(self.width,y-2,f'({self.number})')
