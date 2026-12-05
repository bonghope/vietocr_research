"""Development-only parameter selection, held-out text/font tests, two models."""
import json,time,hashlib,math,gc,os,msvcrt,ctypes
from pathlib import Path
import torch
torch.set_num_threads(2)
from PIL import Image,ImageFilter
from vietocr.tool.config import Cfg
from vietocr.tool.predictor import Predictor
from research_metrics import metrics,norm
ROOT=Path(__file__).resolve().parent
DATA=ROOT
OUT=DATA/'results';OUT.mkdir(exist_ok=True)
MODELS={'transformer':ROOT/'models/transformer/config.yml','seq2seq':ROOT/'models/seq2seq/config.yml'}
GRID=[0.0,0.4,0.7,1.0]

def resize(image,resampler):
    width=max(32,min(512,math.ceil(int(32*image.width/image.height)/10)*10))
    return image.resize((width,32),getattr(Image.Resampling,resampler.upper()))

def prepare(image,resampler,order,sigma):
    original_size=image.size
    if order=='pre' and sigma:image=image.filter(ImageFilter.GaussianBlur(sigma))
    image=resize(image,resampler)
    if order=='post' and sigma:
        # Equivalent physical blur under unequal x/y scale, including width clamp.
        image=image.filter(ImageFilter.GaussianBlur((sigma*image.width/original_size[0],sigma*image.height/original_size[1])))
    return image

def load_model(name):
    print('LOAD',name,flush=True)
    cfg=Cfg.load_config_from_file(str(MODELS[name]));cfg['dataset']['image_max_width']=512
    cfg['weights']=str(MODELS[name].parent/cfg['weights'])
    return Predictor(cfg)

def evaluate(model_name,predictor,stage,rows,key,resampler,order,sigma):
    target=OUT/f'{stage}__{model_name}__{key}.json'
    if target.exists():return json.loads(target.read_text(encoding='utf-8'))
    log=target.with_suffix('.jsonl')
    pairs=[json.loads(s) for s in log.read_text(encoding='utf-8').splitlines()] if log.exists() else []
    assert [p['id'] for p in pairs]==[r['id'] for r in rows[:len(pairs)]]
    folder=DATA/stage
    for start in range(len(pairs),len(rows),8):
        selected=rows[start:start+8];images=[]
        torch.cuda.synchronize();began=time.perf_counter()
        for row in selected:
            with Image.open(folder/row['image']) as im:image=im.convert('RGB')
            image=prepare(image,resampler,order,sigma);images.append(image)
            if start==0:image.save(OUT/f'example_{stage}_{key}_{row["id"]}.png')
        predictions=predictor.predict_batch(images)
        torch.cuda.synchronize();duration=(time.perf_counter()-began)*1000/len(selected)
        new=[dict(**row,prediction=norm(p),elapsed_ms=duration) for row,p in zip(selected,predictions)]
        with log.open('a',encoding='utf-8') as f:
            for row in new:f.write(json.dumps(row,ensure_ascii=False)+'\n')
        pairs.extend(new)
        (DATA/'status.json').write_text(json.dumps(dict(state='running',phase=stage,model=model_name,condition=key,completed=len(pairs),n=len(rows),pid=os.getpid())),encoding='utf-8')
        if len(pairs)%80==0 or len(pairs)==len(rows):print(stage,model_name,key,len(pairs),'/',len(rows),flush=True)
    result=dict(model=model_name,stage=stage,condition=key,resampler=resampler,order=order,sigma=sigma,
                metrics=metrics(pairs),by_font={n:metrics([p for p in pairs if p['font']==n]) for n in sorted({p['font'] for p in pairs})},pairs=pairs)
    target.write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
    print('RESULT',stage,model_name,key,result['metrics'],flush=True)
    return result

def main():
    lock=(DATA/'confirmatory.lock').open('a+b');lock.seek(0)
    if not lock.read(1):lock.write(b'0');lock.flush()
    lock.seek(0);msvcrt.locking(lock.fileno(),msvcrt.LK_NBLCK,1)
    ctypes.windll.kernel32.SetThreadExecutionState(0x80000001)
    try:
        dev=json.loads((DATA/'dev/manifest.json').read_text(encoding='utf-8'))
        test=json.loads((DATA/'test/manifest.json').read_text(encoding='utf-8'))
        assert not {r['reference'].casefold() for r in dev}&{r['reference'].casefold() for r in test}
        settings=dict(grid=GRID,selection='min mean CER over two frozen models on dev only; tie smaller sigma',
                      models={name:hashlib.sha256((path.parent/Cfg.load_config_from_file(str(path))['weights']).read_bytes()).hexdigest() for name,path in MODELS.items()},
                      dev_sha=hashlib.sha256((DATA/'dev/manifest.json').read_bytes()).hexdigest(),
                      test_sha=hashlib.sha256((DATA/'test/manifest.json').read_bytes()).hexdigest(),batch=8,
                      test_conditions=['lanczos_none','lanczos_pre','lanczos_post','bicubic_none','bicubic_pre','bilinear_none','bilinear_pre'],
                      post_blur='sigma x input resize scale separately along x/y',max_width=512,height=32,precision='FP32',decode='greedy')
        protocol=DATA/'confirmatory_protocol.json';text=json.dumps(settings,indent=2)
        if protocol.exists():assert protocol.read_text(encoding='utf-8')==text
        else:protocol.write_text(text,encoding='utf-8')
        for stage,rows in [('dev',dev),('test',test)]:
            for row in rows:assert hashlib.sha256((DATA/stage/row['image']).read_bytes()).hexdigest()==row['sha256']
        scores={}
        for name in MODELS:
            predictor=load_model(name)
            predictor.predict(Image.open(DATA/'dev'/dev[0]['image']).convert('RGB'))
            scores[name]={sigma:evaluate(name,predictor,'dev',dev,f'sigma_{sigma}','lanczos','pre',sigma)['metrics']['cer'] for sigma in GRID}
            del predictor;gc.collect();torch.cuda.empty_cache()
        means={sigma:sum(scores[name][sigma] for name in MODELS)/len(MODELS) for sigma in GRID}
        chosen=min(GRID,key=lambda sigma:(means[sigma],sigma))
        selection=dict(chosen_sigma=chosen,dev_scores=scores,mean_dev_cer=means,rule=settings['selection'],test_used=False)
        path=DATA/'selection.json'
        if path.exists():assert json.loads(path.read_text(encoding='utf-8'))==json.loads(json.dumps(selection))
        else:path.write_text(json.dumps(selection,indent=2),encoding='utf-8')
        print('SELECTED before test',chosen,means,flush=True)
        for name in MODELS:
            predictor=load_model(name)
            predictor.predict(Image.open(DATA/'test'/test[0]['image']).convert('RGB'))
            for key in settings['test_conditions']:
                resampler,order=key.split('_');evaluate(name,predictor,'test',test,key,resampler,order,chosen if order!='none' else 0)
            del predictor;gc.collect();torch.cuda.empty_cache()
        (DATA/'status.json').write_text(json.dumps(dict(state='synthetic_done',selected_sigma=chosen,models=2,n_test_images=len(test),n_test_texts=200)),encoding='utf-8')
        print('DONE development and held-out synthetic evaluation',flush=True)
    except BaseException as error:
        (DATA/'status.json').write_text(json.dumps(dict(state='failed',error=str(error))),encoding='utf-8');raise
    finally:ctypes.windll.kernel32.SetThreadExecutionState(0x80000000)

if __name__=='__main__':main()
