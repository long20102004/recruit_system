"""Xuất evidence/ft-compare-v8/chart_data.json: chấm lại dự đoán v8 đã lưu, không chạy mô hình.

    cd ai-service/extraction && .venv/bin/python ../../docs/reports/figures/src/chart_data_v8.py
"""
import json,sys
from collections import Counter
from pathlib import Path
sys.path.insert(0,'.')
from transformers import AutoTokenizer
from eval.allpdf_dataset import read_jsonl
from eval.chart_data import cv_f1
from eval.compare_v7 import load_predictions, values
from eval.dataset import load_split
from eval.metrics import score_sample
from eval.variants import VARIANTS, get_kb
from eval.chart_data_v7 import matching_values
D=Path('data'); EV=Path('../../evidence/ft-compare-v8'); ref=json.loads((EV/'gguf/results.json').read_text())['sets']['reviewed_unseen']
tok=AutoTokenizer.from_pretrained('unsloth/Qwen3-1.7B',local_files_only=True)
L={'real':[],'aug':[],'synth':[],'dev':[]}; tr=read_jsonl(D/'retrain_v8/full/train.jsonl')
for rows,dev in ((tr,0),(read_jsonl(D/'retrain_v8/full/dev.jsonl'),1)):
    for r in rows:
        k='dev' if dev else r['source'].split('_')[-1].split(':')[0] if r['source']!='real' else 'real'
        L[k].append(len(tok.encode(r['prompt']+r['completion'],add_special_tokens=False)))
out={'training':{'by_source':dict(sorted(Counter(r['source'] for r in tr).items())),'max_len':6144,'token_lengths':{k:sorted(v) for k,v in L.items()}},'per_cv':{'f1':{'A':{},'B':{}}}}
S=load_split(D/'retrain_v8/test50/gold.jsonl'); linker=getattr(get_kb(),'linker',None); out['per_cv']['n']=len(S)
for m in ('base','v8'):
    P=load_predictions(D/f'ft_compare/run_v8/gguf/{m}/test50/predictions.jsonl')
    for v in 'AB':
        sc=[score_sample(VARIANTS[v](P[s.id].get('data'),s.cv_text) if P[s.id]['status']==200 else None,s.gold,s.cv_text,linker=linker) for s in S]
        print(m,v,'khớp results.json:',matching_values(values(sc),ref['variants'][v]['values'][m]))
        out['per_cv']['f1'][v][m]=[cv_f1(x) for x in sc]
(EV/'chart_data.json').write_text(json.dumps(out,ensure_ascii=False)+'\n')
a=[x for k in('real','aug','synth') for x in L[k]]; print('token',min(a),max(a),sum(a)/len(a),len(a))
for v in 'AB':
    for m in('base','v8'):
        f=[x for x in out['per_cv']['f1'][v][m] if x is not None]; print(v,m,len(f),'>=0.8',sum(x>=.8 for x in f),'<0.5',sum(x<.5 for x in f),'mean',round(sum(f)/len(f),4))
