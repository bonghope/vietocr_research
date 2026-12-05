import json
from pathlib import Path
import numpy as np
from PIL import Image,ImageOps,ImageDraw
ROOT=Path(__file__).resolve().parent/'real'
rows=[json.loads(s) for s in (ROOT/'metadata_source.jsonl').read_text(encoding='utf-8').splitlines()]
OUT=ROOT/'candidates';OUT.mkdir(exist_ok=True)
all_rows=[]
for doc in rows:
    image=Image.open(ROOT/doc['file_name']).convert('RGB');w,h=image.size
    thumbnail=image.resize((round(w*.4),round(h*.4)))
    angles=np.arange(-3,3.01,.25)
    def alignment(angle):
        array=np.asarray(ImageOps.grayscale(thumbnail.rotate(float(angle),resample=Image.Resampling.BICUBIC,fillcolor='white')))
        region=array[int(array.shape[0]*.29):int(array.shape[0]*.65),int(array.shape[1]*.12):int(array.shape[1]*.94)]
        projection=(region<155).sum(axis=1)
        return float(np.sum(projection.astype(float)**2))
    angle=float(max(angles,key=alignment))
    image=image.rotate(angle,resample=Image.Resampling.BICUBIC,fillcolor='white')
    image.save(ROOT/(doc['doc_id']+'_deskewed.png'))
    gray=np.asarray(ImageOps.grayscale(image)); mask=gray<155
    x0,x1=int(w*.07),int(w*.97)
    score=mask[:,x0:x1].sum(axis=1)
    active=score>max(3,w*.004)
    indices=np.flatnonzero(active[int(h*.29):int(h*.65)])+int(h*.29)
    groups=np.split(indices,np.flatnonzero(np.diff(indices)>4)+1)
    candidates=[]
    for group in groups:
        if len(group)<8:continue
        if group[0]<=int(h*.29)+4 or group[-1]>=int(h*.65)-4:continue
        y0=max(0,int(group[0])-6);y1=min(h,int(group[-1])+7)
        if y1-y0>h*.04:continue
        columns=np.flatnonzero(mask[y0:y1,x0:x1].sum(axis=0)>1)
        if len(columns)==0:continue
        left=max(0,x0+int(columns[0])-4);right=min(w,x0+int(columns[-1])+5)
        if right-left<w*.12:continue
        index=len(candidates);name=f'{doc["doc_id"]}_{index:02d}.png'
        image.crop((left,y0,right,y1)).save(OUT/name)
        candidates.append(dict(id=f'{doc["doc_id"]}_{index:02d}',doc_id=doc['doc_id'],image='candidates/'+name,bbox=[left,y0,right,y1],source_image=doc['file_name'],deskew_angle=angle))
        if len(candidates)==12:break
    sheet=Image.new('RGB',(1600,len(candidates)*85),'#eeeeee');draw=ImageDraw.Draw(sheet)
    for i,r in enumerate(candidates):
        crop=Image.open(ROOT/r['image']);scale=min(1500/crop.width,60/crop.height)
        crop=crop.resize((round(crop.width*scale),round(crop.height*scale)),Image.Resampling.LANCZOS)
        sheet.paste(crop,(60,i*85+20));draw.text((5,i*85+20),str(i),fill='black')
    sheet.save(OUT/(doc['doc_id']+'_sheet.png'));all_rows+=candidates
    print(doc['doc_id'],len(candidates))
(ROOT/'candidate_manifest.json').write_text(json.dumps(all_rows,indent=2),encoding='utf-8')
