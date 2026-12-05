import unicodedata
from jiwer import cer,wer

def norm(s):
    return ' '.join(unicodedata.normalize('NFC',s).split())

def metrics(pairs):
    refs=[p['reference'] for p in pairs];preds=[p['prediction'] for p in pairs]
    return dict(n=len(pairs),cer=cer(refs,preds),wer=wer(refs,preds),
                exact_match=sum(a==b for a,b in zip(refs,preds))/len(refs),
                mean_ms=sum(p['elapsed_ms'] for p in pairs)/len(pairs))
