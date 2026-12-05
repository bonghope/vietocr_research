import json,random,hashlib,unicodedata
from pathlib import Path
from PIL import Image,ImageDraw,ImageFont
from fontTools.ttLib import TTFont
ROOT=Path(__file__).resolve().parent
OUT=ROOT/'vietocr_research';OUT.mkdir(exist_ok=True)
norm=lambda s:' '.join(unicodedata.normalize('NFC',s).split())
raw=json.loads((ROOT/'vietocr_news/labels_source.json').read_text(encoding='utf-8'))
old=json.loads((ROOT/'vietocr_controlled_print/manifest.json').read_text(encoding='utf-8'))
seen={norm(r['reference']).casefold() for r in old}
pool=[]
for i,row in enumerate(raw):
    if not Path(row['image_path']).stem.isdigit():continue
    label=norm(row['label']);key=label.casefold()
    if key in seen:continue
    seen.add(key);pool.append(dict(source_index=i,reference=label))
random.Random(2026101302).shuffle(pool)
assert len(pool)>=300
dev,test=pool[:100],pool[100:300]
assert not {r['reference'].casefold() for r in dev}&{r['reference'].casefold() for r in test}
fonts=[('Arial','arial.ttf'),('Times New Roman','times.ttf'),('Calibri','calibri.ttf'),('Verdana','verdana.ttf')]
manifests={}
for split,texts,chosen in [('dev',dev,fonts[:2]),('test',test,fonts)]:
    directory=OUT/split;directory.mkdir(exist_ok=True);(directory/'images').mkdir(exist_ok=True)
    rows=[]
    for font_name,file in chosen:
        path=Path(r'C:\Windows\Fonts')/file
        cmap=TTFont(path).getBestCmap()
        assert all(ord(c) in cmap for t in texts for c in t['reference'] if not c.isspace()),f'Font missing glyph: {font_name}'
    for text_index,row in enumerate(texts):
        for font_index,(name,file) in enumerate(chosen):
            font=ImageFont.truetype(str(Path(r'C:\Windows\Fonts')/file),32)
            bbox=font.getbbox(row['reference']);pad=4
            im=Image.new('RGB',(bbox[2]-bbox[0]+2*pad,bbox[3]-bbox[1]+2*pad),'white')
            ImageDraw.Draw(im).text((pad-bbox[0],pad-bbox[1]),row['reference'],font=font,fill='black')
            identifier=f'{split}_{text_index:03d}_{font_index}'
            relative='images/'+identifier+'.png';path=directory/relative;im.save(path)
            rows.append(dict(id=identifier,text_group=text_index,font=name,image=relative,**row,sha256=hashlib.sha256(path.read_bytes()).hexdigest()))
    (directory/'manifest.json').write_text(json.dumps(rows,ensure_ascii=False,indent=2),encoding='utf-8')
    manifests[split]=dict(n_texts=len(texts),n_images=len(rows),fonts=[n for n,_ in chosen],manifest_sha256=hashlib.sha256((directory/'manifest.json').read_bytes()).hexdigest())
    print(split,manifests[split],flush=True)
audit=dict(seed=2026101302,old_text_overlap=0,dev_test_text_overlap=0,splits=manifests,
           source_revision='9673f6c525b33da184a3182bef797cf9ffe33db3',render=dict(font_size=32,padding=4),
           test_only_fonts=['Calibri','Verdana'],scope='new image/text groups relative to exploratory runs; unknown pretraining overlap')
(OUT/'data_audit.json').write_text(json.dumps(audit,indent=2),encoding='utf-8')
