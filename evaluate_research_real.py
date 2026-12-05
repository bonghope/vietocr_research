import json,gc,time,hashlib,msvcrt
from pathlib import Path
import torch
torch.set_num_threads(2)
from PIL import Image
from vietocr.tool.config import Cfg
from vietocr.tool.predictor import Predictor
from confirmatory_vietocr import evaluate,MODELS,DATA,OUT

def main():
    lock=(DATA/'confirmatory.lock').open('a+b');lock.seek(0)
    if not lock.read(1):lock.write(b'0');lock.flush()
    lock.seek(0);msvcrt.locking(lock.fileno(),msvcrt.LK_NBLCK,1)
    synthetic=json.loads((DATA/'confirmatory_protocol.json').read_text(encoding='utf-8'))
    assert all((OUT/f'test__{model}__{key}.json').exists() for model in MODELS for key in synthetic['test_conditions']), 'Finish synthetic inference first'
    rows=json.loads((DATA/'real/manifest.json').read_text(encoding='utf-8'))
    chosen=json.loads((DATA/'selection.json').read_text(encoding='utf-8'))['chosen_sigma']
    protocol=dict(n_lines=len(rows),n_documents=len({r['doc_id'] for r in rows}),sigma=chosen,selection='frozen development choice, no external tuning',
                  model_sha256=synthetic['models'],
                  conditions=['lanczos_none','lanczos_pre','lanczos_post'],
                  manifest_sha256=hashlib.sha256((DATA/'real/manifest.json').read_bytes()).hexdigest(),
                  labels='AI visual transcription with exact match to source-provider page transcript; independent author verification pending')
    path=DATA/'real_protocol.json';text=json.dumps(protocol,indent=2)
    if path.exists():assert path.read_text(encoding='utf-8')==text
    else:path.write_text(text,encoding='utf-8')
    for row in rows:assert hashlib.sha256((DATA/'real'/row['image']).read_bytes()).hexdigest()==row['sha256']
    for model,config in MODELS.items():
        assert hashlib.sha256((config.parent/Cfg.load_config_from_file(str(config))['weights']).read_bytes()).hexdigest()==synthetic['models'][model]
        cfg=Cfg.load_config_from_file(str(config))
        cfg['weights']=str(config.parent/cfg['weights'])
        p=Predictor(cfg)
        p.predict(Image.open(DATA/'real'/rows[0]['image']).convert('RGB'))
        for key in protocol['conditions']:
            resampler,order=key.split('_');evaluate(model,p,'real',rows,key,resampler,order,chosen if order!='none' else 0)
        del p;gc.collect();torch.cuda.empty_cache()
    (DATA/'status.json').write_text(json.dumps(dict(state='inference_done',synthetic_test_images=800,external_lines=len(rows),external_documents=9)),encoding='utf-8')
    print('DONE external evaluation',flush=True)

if __name__=='__main__':main()
