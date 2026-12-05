import json,csv,collections,unicodedata,html,importlib.metadata,re
from pathlib import Path
import numpy as np
from jiwer import cer,wer,process_characters
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
ROOT=Path(__file__).resolve().parent
DATA=ROOT/'vietocr_research';OUT=DATA/'paper';OUT.mkdir(exist_ok=True)
models=['transformer','seq2seq']
conditions=['lanczos_none','lanczos_pre','lanczos_post','bicubic_none','bicubic_pre','bilinear_none','bilinear_pre']
data={}
for stage,keys in [('test',conditions),('real',conditions[:3])]:
    manifest=json.loads((DATA/stage/'manifest.json').read_text(encoding='utf-8'))
    for model in models:
        for key in keys:
            r=json.loads((DATA/'results'/f'{stage}__{model}__{key}.json').read_text(encoding='utf-8'))
            assert [p['id'] for p in r['pairs']]==[p['id'] for p in manifest]
            assert [p['reference'] for p in r['pairs']]==[p['reference'] for p in manifest]
            refs=[p['reference'] for p in r['pairs']];preds=[p['prediction'] for p in r['pairs']]
            assert abs(cer(refs,preds)-r['metrics']['cer'])<1e-10
            assert abs(wer(refs,preds)-r['metrics']['wer'])<1e-10
            assert abs(sum(a==b for a,b in zip(refs,preds))/len(refs)-r['metrics']['exact_match'])<1e-10
            data[(stage,model,key)]=r
with (OUT/'all_metrics.csv').open('w',encoding='utf-8-sig',newline='') as f:
    writer=csv.DictWriter(f,fieldnames=['stage','model','condition','n','cer','wer','exact_match','mean_ms']);writer.writeheader()
    for (stage,model,key),r in data.items():writer.writerow(dict(stage=stage,model=model,condition=key,**r['metrics']))

def error_vector(pairs):
    vals=[]
    for p in pairs:
        result=process_characters(p['reference'],p['prediction'])
        vals.append(result.substitutions+result.deletions+result.insertions)
    return np.array(vals)

def paired(stage,model,base,target):
    a=data[(stage,model,base)];b=data[(stage,model,target)]
    groups=[p['text_group'] for p in a['pairs']];unique=list(dict.fromkeys(groups))
    sums=[]
    ae=error_vector(a['pairs']);be=error_vector(b['pairs'])
    for group in unique:
        ids=[i for i,g in enumerate(groups) if g==group]
        denominator=sum(len(a['pairs'][i]['reference']) for i in ids)
        exact=sum(int(b['pairs'][i]['prediction']==b['pairs'][i]['reference'])-int(a['pairs'][i]['prediction']==a['pairs'][i]['reference']) for i in ids)
        sums.append([sum(be[ids]-ae[ids]),denominator,exact,len(ids)])
    sums=np.asarray(sums,dtype=float)
    rng=np.random.default_rng(2026101303)
    samples=rng.integers(0,len(unique),size=(2000,len(unique)))
    totals=sums[samples].sum(axis=1)
    ci=np.quantile(totals[:,0]/totals[:,1],[.025,.975]).tolist()
    em_ci=np.quantile(totals[:,2]/totals[:,3],[.025,.975]).tolist()
    return dict(stage=stage,model=model,base=base,target=target,n_groups=len(unique),
                cer_delta=b['metrics']['cer']-a['metrics']['cer'],cer_ci95=ci,
                exact_delta=b['metrics']['exact_match']-a['metrics']['exact_match'],exact_ci95=em_ci)
comparisons=[]
for model in models:
    for base,target in [('lanczos_none','lanczos_pre'),('lanczos_pre','lanczos_post'),('lanczos_none','bicubic_none'),('lanczos_none','bilinear_none')]:
        comparisons.append(paired('test',model,base,target))
    comparisons.append(paired('real',model,'lanczos_none','lanczos_pre'))
(OUT/'paired_statistics.json').write_text(json.dumps(comparisons,indent=2),encoding='utf-8')

tone_marks={'\u0300','\u0301','\u0303','\u0309','\u0323'}
def remove_tone(s):return unicodedata.normalize('NFC',''.join(c for c in unicodedata.normalize('NFD',s) if c not in tone_marks)).lower()
def remove_marks(s):return ''.join(c for c in unicodedata.normalize('NFD',s.lower()) if unicodedata.category(c)!='Mn').replace('đ','d')
def categories(pairs):
    counter=collections.Counter();confusions=collections.Counter()
    expected_substitutions=0
    for p in pairs:
        r=process_characters(p['reference'],p['prediction'])
        expected_substitutions+=r.substitutions
        counter['insertions']+=r.insertions;counter['deletions']+=r.deletions
        for chunk in r.alignments[0]:
            if chunk.type!='substitute':continue
            before=p['reference'][chunk.ref_start_idx:chunk.ref_end_idx]
            after=p['prediction'][chunk.hyp_start_idx:chunk.hyp_end_idx]
            if len(before)!=len(after):counter['complex_substitution']+=max(len(before),len(after));continue
            for a,b in zip(before,after):
                confusions[(a,b)]+=1
                if a.lower()==b.lower():category='case'
                elif remove_tone(a)==remove_tone(b):category='tone'
                elif remove_marks(a)==remove_marks(b):category='vowel_shape_or_d_stroke'
                elif a.isspace() or b.isspace():category='spacing'
                elif unicodedata.category(a)[0] in 'PS' or unicodedata.category(b)[0] in 'PS':category='punctuation_symbol'
                else:category='other_substitution'
                counter[category]+=1
    assert sum(n for k,n in counter.items() if k not in ['insertions','deletions'])==expected_substitutions
    return dict(counts=dict(counter),top_confusions=[dict(reference=a,prediction=b,count=n) for (a,b),n in confusions.most_common(10)])
errors={}
for model in models:
    for key in ['lanczos_none','lanczos_pre']:errors[model+'__'+key]=categories(data[('test',model,key)]['pairs'])
(OUT/'error_analysis.json').write_text(json.dumps(errors,ensure_ascii=False,indent=2),encoding='utf-8')

fig,axes=plt.subplots(1,2,figsize=(12,5))
short=['Lanczos','Lanczos + pre','Lanczos + post','Bicubic','Bicubic + pre','Bilinear','Bilinear + pre']
for ax,model in zip(axes,models):
    values=[100*data[('test',model,k)]['metrics']['exact_match'] for k in conditions]
    bars=ax.barh(short,values,color=['#64748b','#2563eb','#0d9488','#64748b','#2563eb','#64748b','#2563eb'])
    ax.invert_yaxis();ax.set_xlim(0,110);ax.set_title(model);ax.set_xlabel('Exact line match (%)')
    ax.bar_label(bars,labels=[f'{v:.2f}' for v in values],padding=3)
fig.suptitle('Held-out synthetic test: 200 texts × 4 fonts = 800 images')
fig.tight_layout();fig.savefig(OUT/'heldout_test.png',dpi=180)
fig,axes=plt.subplots(1,2,figsize=(10,4))
for ax,model in zip(axes,models):
    names=['Arial','Times New Roman','Calibri','Verdana'];x=np.arange(4);width=.36
    for shift,key,label in [(-.18,'lanczos_none','Baseline'),(.18,'lanczos_pre','Dev-selected smoothing')]:
        values=[100*data[('test',model,key)]['by_font'][n]['exact_match'] for n in names]
        bars=ax.bar(x+shift,values,width,label=label);ax.bar_label(bars,labels=[f'{v:.1f}' for v in values],fontsize=7,padding=2)
    ax.set_xticks(x,names,rotation=20);ax.set_ylim(0,110);ax.set_title(model);ax.set_ylabel('Exact line match (%)');ax.legend(fontsize=7)
fig.tight_layout();fig.savefig(OUT/'font_test.png',dpi=180)
for model in models:
    fig,ax=plt.subplots(figsize=(5,4.6))
    values=[100*data[('test',model,k)]['metrics']['exact_match'] for k in conditions]
    bars=ax.barh(short,values,color=['#64748b','#2563eb','#0d9488','#64748b','#2563eb','#64748b','#2563eb'])
    ax.invert_yaxis();ax.set_xlim(0,112);ax.set_title(model,fontsize=13);ax.set_xlabel('Exact line match (%)',fontsize=11)
    ax.tick_params(labelsize=11);ax.bar_label(bars,labels=[f'{v:.2f}' for v in values],padding=3,fontsize=10)
    fig.tight_layout();fig.savefig(OUT/f'heldout_{model}.png',dpi=220)
    fig,ax=plt.subplots(figsize=(5,4.6));names=['Arial','Times New Roman','Calibri','Verdana'];x=np.arange(4)
    for shift,key,label in [(-.18,'lanczos_none','Baseline'),(.18,'lanczos_pre','Selected smoothing')]:
        vals=[100*data[('test',model,key)]['by_font'][n]['exact_match'] for n in names]
        bars=ax.bar(x+shift,vals,.36,label=label);ax.bar_label(bars,labels=[f'{v:.1f}' for v in vals],fontsize=9,padding=2)
    ax.set_xticks(x,names,rotation=25,ha='right',fontsize=10);ax.set_ylim(0,115);ax.set_title(model,fontsize=13)
    ax.set_ylabel('Exact line match (%)',fontsize=11);ax.legend(fontsize=9)
    fig.tight_layout();fig.savefig(OUT/f'font_{model}.png',dpi=220)

selection=json.loads((DATA/'selection.json').read_text(encoding='utf-8'))
sigma=selection['chosen_sigma']
title='Ảnh hưởng của làm mượt và tái lấy mẫu đến nhận dạng chữ in tiếng Việt: thực nghiệm với hai mô hình VietOCR pretrained'
sections=[]
def heading(s):sections.append(dict(kind='heading',text=s))
def paragraph(s):sections.append(dict(kind='paragraph',text=s))
def table(caption,headers,rows):sections.append(dict(kind='table',caption=caption,headers=headers,rows=rows))
def figure(caption,file):sections.append(dict(kind='figure',caption=caption,file=file))
baseline=data[('test','transformer','lanczos_none')]['metrics'];smooth=data[('test','transformer','lanczos_pre')]['metrics']
seqbase=data[('test','seq2seq','lanczos_none')]['metrics'];seqsmooth=data[('test','seq2seq','lanczos_pre')]['metrics']
abstract=(f'Nghiên cứu đánh giá độ nhạy của OCR chữ in tiếng Việt với làm mượt và bộ lọc tái lấy mẫu, sử dụng hai checkpoint VietOCR pretrained và giữ nguyên trọng số. Tập phát triển gồm 100 câu, dựng thành 200 ảnh ở hai font; tập kiểm thử gồm 200 câu khác, dựng ở bốn font thành 800 ảnh. Mức làm mượt được chọn trên tập phát triển trước kiểm thử. Với Gaussian sigma {sigma:g}, tỷ lệ đúng toàn dòng của Transformer tăng từ {baseline["exact_match"]:.2%} lên {smooth["exact_match"]:.2%}, còn Seq2Seq tăng từ {seqbase["exact_match"]:.2%} lên {seqsmooth["exact_match"]:.2%}. Nghiên cứu so sánh Lanczos, Bicubic, Bilinear và vị trí làm mượt trước/sau resize, kèm bootstrap theo nhóm câu và phân tích lỗi dấu tiếng Việt. Kiểm tra bổ sung trên 44 dòng từ 9 ảnh scan được báo cáo riêng và mang tính sơ bộ. Kết quả giới hạn ở dữ liệu và checkpoint được kiểm tra, không chứng minh khả năng tổng quát trên mọi tài liệu.')
heading('I. Giới thiệu')
paragraph('OCR tiếng Việt phải phân biệt các ký tự gần nhau về hình dạng, dấu thanh và dấu cấu tạo nguyên âm. Trong quy trình sử dụng mô hình pretrained, ảnh dòng thường được đưa về một chiều cao cố định; vì vậy biểu diễn pixel đầu vào thay đổi ngay cả khi nội dung và trọng số không đổi. Bài toán nghiên cứu ở đây là đo mức độ nhạy với các lựa chọn làm mượt và tái lấy mẫu, thay vì mặc định ảnh sắc nét hơn sẽ được nhận dạng tốt hơn.')
paragraph('Một thực nghiệm thăm dò trước đó trên 500 ảnh ở hai font cho thấy mờ nhẹ có thể cải thiện nhận dạng. Tuy nhiên, các tham số đã được quan sát trên bộ đó nên kết quả không đủ làm đánh giá cuối. Nghiên cứu hiện tại loại toàn bộ câu của bộ thăm dò khỏi quá trình phát triển và kiểm thử, thêm hai font chỉ xuất hiện ở test, và dùng một checkpoint Seq2Seq làm đối chứng.')
paragraph('Nghiên cứu cung cấp ba phần: quy trình chọn mức làm mượt chỉ trên tập phát triển; phép so sánh có kiểm soát giữa các bộ lọc resize và vị trí làm mượt; đánh giá theo cặp, phân tích lỗi và kiểm tra nhỏ trên ảnh scan thật. Đây là đóng góp thực nghiệm và quy trình tái lập, không đề xuất một kiến trúc OCR mới hoặc tuyên bố một thuật toán xử lý ảnh mới.')
heading('II. Nghiên cứu liên quan')
paragraph('El Harraj và Raissouni [1] nghiên cứu cải thiện OCR bằng tiền xử lý tài liệu, gồm điều chỉnh độ sáng/tương phản, chuyển mức xám, unsharp masking và nhị phân hóa. Công trình đó cho thấy tiền xử lý là hướng đã có nghiên cứu; vì vậy việc áp dụng các phép lọc phổ biến tự nó không đủ chứng minh tính mới. Công trình hiện tại tập trung vào độ nhạy của hai checkpoint pretrained với làm mượt nhẹ và tái lấy mẫu trên chữ in tiếng Việt.')
paragraph('Nguyen và cộng sự [2] giới thiệu VinText và phương pháp nhận dạng chữ ngoài cảnh có hướng dẫn từ điển. Nghiên cứu đó liên quan đến bài toán chữ tiếng Việt nhưng khác miền dữ liệu và hệ thống. Chúng tôi không sử dụng số liệu của VinText như kết quả cho bộ chữ in hiện tại. VietOCR [3] cung cấp các checkpoint VGG-Transformer và VGG-Seq2Seq; cả hai được sử dụng trực tiếp, không huấn luyện lại. Triển khai GaussianBlur và các bộ lọc resize dùng Pillow [4].')
heading('III. Dữ liệu và thiết kế thực nghiệm')
paragraph('Văn bản tổng hợp được lấy từ nguồn synthetic-vi-news-ocr [5], revision 9673f6c525b33da184a3182bef797cf9ffe33db3. Chỉ dùng phần chữ in có tên ảnh dạng số để lấy câu; nội dung theo phong cách tin tức không được coi là thông tin thực tế đã xác minh. Các câu được chuẩn hóa NFC và khoảng trắng, loại các câu đã dùng trong bộ thăm dò, rồi chia bằng seed 2026101302. Không có câu chuẩn hóa trùng nhau giữa tập phát triển và test.')
table('Bảng I. Quy mô và vai trò các tập dữ liệu',['Tập','Nhóm độc lập','Số ảnh/dòng','Vai trò'],[
['Phát triển','100 câu','200 ảnh','Chọn sigma'],['Test tổng hợp','200 câu','800 ảnh','Đánh giá cuối'],['Scan bổ sung','9 tài liệu','44 dòng','Kiểm tra sơ bộ']])
paragraph('Mỗi câu phát triển được dựng ở Arial và Times New Roman. Mỗi câu test được dựng ở đủ Arial, Times New Roman, Calibri và Verdana; do đó các so sánh theo font dùng cùng nội dung. Calibri và Verdana không tham gia chọn tham số. Không biết các font/câu này có xuất hiện trong dữ liệu pretrained hay không, nên không gọi chúng là font chưa từng được model thấy. Ảnh được dựng bằng Pillow ở cỡ 32 px, nền trắng/chữ đen, padding 4 px; đã kiểm tra font có đủ glyph.')
paragraph('Phần scan sử dụng nguồn vn-ocr-documents-eval [6], gồm chín trang văn bản hành chính. Các vùng dòng được tạo bằng deskew theo hình chiếu, ngưỡng mức xám 155, vùng dọc 29–65% chiều cao trang và tối đa 12 ứng viên mỗi trang. Trước inference, loại ứng viên gộp nhiều dòng/nhiều cột; nhãn dòng được trợ lý AI chép từ ảnh và chỉ giữ khi khớp nguyên văn một đoạn trong nhãn trang do bên cung cấp công bố. Có 44 dòng được giữ, 11 ứng viên bị loại. Chưa có kiểm tra nhãn độc lập bởi tác giả; phần này là pilot, không phải benchmark đã hoàn tất kiểm định nhãn.')
heading('IV. Phương pháp và chỉ số')
paragraph('Hai model chạy FP32, greedy decoding, chiều cao đầu vào 32 px và chiều rộng tối đa 512 theo cấu hình VietOCR gốc. Chiều rộng được tính theo tỷ lệ ảnh, làm tròn lên bội số 10 rồi giới hạn trong [32,512]. Không thay đổi trọng số hoặc từ vựng. Các khác biệt giữa hai checkpoint không được quy hoàn toàn cho kiến trúc decoder vì chưa kiểm soát dữ liệu và quy trình pretrained của chúng.')
paragraph('Tập phát triển xét sigma thuộc {0, 0.4, 0.7, 1.0}, làm mượt trước Lanczos. Sigma được chọn bằng CER trung bình của hai model; nếu hòa chọn mức nhỏ hơn. Kết quả chọn được ghi vào selection.json trước khi chạy test. Không dùng nhãn test hoặc nhãn scan để chọn mức lọc. Mức chọn là tốt nhất trong lưới đã xét, không phải tối ưu toàn cục.')
devrows=[]
for s in [0,.4,.7,1.0]:devrows.append([str(s),f'{selection["dev_scores"]["transformer"][str(float(s))]*100:.3f}',f'{selection["dev_scores"]["seq2seq"][str(float(s))]*100:.3f}',f'{selection["mean_dev_cer"][str(float(s))]*100:.3f}'])
table('Bảng II. CER (%) trên tập phát triển',['Sigma','Transformer','Seq2Seq','Trung bình'],devrows)
paragraph('Test tổng hợp xét bảy cấu hình: Lanczos không lọc, Lanczos với làm mượt trước, Lanczos với làm mượt sau, Bicubic không lọc/có lọc trước, và Bilinear không lọc/có lọc trước. Với lọc sau resize, sigma_x = sigma × W_out/W_in và sigma_y = sigma × H_out/H_in để giữ mức làm mượt tương ứng về kích thước vật lý; tính riêng hai trục khi chiều rộng bị giới hạn. Ảnh đã resize được đưa vào predictor ở đúng kích thước đầu vào, nên bước resize mặc định tiếp theo không đổi kích thước.')
paragraph('CER = (S + D + I) / N_char; WER được tính tương tự trên token tách theo khoảng trắng. Đúng toàn dòng yêu cầu dự đoán khớp toàn bộ nhãn sau chuẩn hóa; giữ nguyên viết hoa, dấu câu và dấu tiếng Việt. Tốc độ là chi phí bình quân theo batch 8 trên RTX 3050 Laptop, gồm đọc ảnh, tiền xử lý và inference; không phải latency một ảnh hoặc benchmark thời gian công bố của tác giả.')
paragraph('Khoảng tin cậy dùng 2.000 lần bootstrap [7] theo nhóm câu: một lần lấy câu giữ cả bốn ảnh font, tránh coi 800 ảnh là 800 mẫu độc lập. Với scan, đơn vị lấy mẫu là tài liệu. CI 95% chỉ phản ánh bộ dữ liệu này và chưa hiệu chỉnh cho nhiều phép so sánh; các phân tích thứ cấp mang tính thăm dò. CI chứa 0 không chứng minh hai phương pháp tương đương.')
heading('V. Kết quả kiểm thử tổng hợp')
for model in models:
    rows=[]
    for key in conditions:
        m=data[('test',model,key)]['metrics'];rows.append([key.replace('_',' / '),f'{m["cer"]*100:.3f}',f'{m["wer"]*100:.3f}',f'{m["exact_match"]*100:.2f}'])
    table(f'Bảng kết quả {model} trên cùng 800 ảnh',['Cấu hình','CER (%)','WER (%)','Đúng dòng (%)'],rows)
paragraph(f'Với Lanczos, Transformer giảm CER từ {baseline["cer"]:.3%} xuống {smooth["cer"]:.3%}, đồng thời đúng toàn dòng tăng {100*(smooth["exact_match"]-baseline["exact_match"]):.2f} điểm phần trăm. Seq2Seq giảm CER từ {seqbase["cer"]:.3%} xuống {seqsmooth["cer"]:.3%}; đúng toàn dòng tăng {100*(seqsmooth["exact_match"]-seqbase["exact_match"]):.2f} điểm phần trăm. Hai model đều hưởng lợi trên bộ tổng hợp mới khi dùng mức chọn ở tập phát triển.')
figure('Hình 1. So sánh bảy cấu hình trên test tổng hợp.',str(OUT/'heldout_test.png'))
statrows=[]
for c in comparisons:
    if c['stage']!='test':continue
    lo,hi=np.array(c['cer_ci95'])*100
    statrows.append([c['model'],c['base'].replace('_',' / ')+' → '+c['target'].replace('_',' / '),f'{c["cer_delta"]*100:+.3f}',f'[{lo:+.3f}; {hi:+.3f}]'])
table('Bảng III. Delta CER và CI theo nhóm câu; baseline xem paired_statistics.json',['Model','So sánh','Delta (điểm %)','CI 95%'],statrows)
timingrows=[]
for model in models:
    for key in ['lanczos_none','lanczos_pre']:
        duration=data[('test',model,key)]['metrics']['mean_ms']
        timingrows.append([model,key.replace('_',' / '),f'{duration:.2f}',f'{1000/duration:.2f}'])
table('Thời gian bình quân theo batch trên test',['Model','Cấu hình','ms/ảnh','ảnh/giây'],timingrows)
paragraph('Thông lượng trong bảng là 1000 chia cho thời gian bình quân theo batch của một lượt đo, không phải tốc độ xử lý một ảnh đơn lẻ. Chưa lặp benchmark nhiều lần để ước lượng bất định của thời gian và chưa thử thiết bị di động; không dùng bảng này để kết luận đáp ứng real-time cho một hệ thống end-to-end.')
fontrows=[]
for model in models:
    for font in ['Arial','Times New Roman','Calibri','Verdana']:
        a=data[('test',model,'lanczos_none')]['by_font'][font];b=data[('test',model,'lanczos_pre')]['by_font'][font]
        fontrows.append([model,font,f'{a["cer"]*100:.3f} → {b["cer"]*100:.3f}',f'{a["exact_match"]*100:.1f} → {b["exact_match"]*100:.1f}'])
table('Bảng IV. So sánh cùng 200 câu trong từng font',['Model','Font','CER (%) trước → sau','Đúng dòng (%) trước → sau'],fontrows)
figure('Hình 2. Kết quả theo font; hai font chỉ tham gia test.',str(OUT/'font_test.png'))
paragraph('Chỉ đổi từ Lanczos sang Bilinear, không thêm blur, cũng thay đổi mạnh kết quả. Vì vậy phép làm mượt không nên được đánh giá tách khỏi resampler. Kết quả lọc trước và lọc sau với sigma đã đổi theo tỷ lệ khá gần nhau; điều này hỗ trợ tính nhạy với biểu diễn pixel đầu vào nhưng chưa cô lập một cơ chế nhân quả duy nhất, chẳng hạn aliasing, độ sắc nét hoặc sự tương thích với ảnh pretrained.')
heading('VI. Phân tích lỗi ký tự')
errorrows=[]
for name,r in errors.items():
    c=r['counts'];errorrows.append([name.replace('__',' / '),str(c.get('tone',0)),str(c.get('vowel_shape_or_d_stroke',0)),str(c.get('case',0)),str(c.get('insertions',0)+c.get('deletions',0))])
table('Bảng V. Số thao tác lỗi trên test tổng hợp',['Cấu hình','Dấu thanh','Dấu nguyên âm/đ','Hoa/thường','Chèn+xóa'],errorrows)
paragraph('Phân loại lỗi dựa trên căn chỉnh Levenshtein và Unicode NFD. Ưu tiên: khác hoa/thường; khác dấu thanh nhưng giữ dấu cấu tạo nguyên âm; khác dấu cấu tạo hoặc đ/d; khoảng trắng; dấu câu/ký hiệu; thay thế khác. Đây là phân loại theo quy tắc, không phải gán nhãn ngôn ngữ học bởi chuyên gia. Các lỗi phức hợp được ghi riêng. JSON lưu cả thống kê và các cặp ký tự nhầm lẫn phổ biến để kiểm tra lại.')
confusionrows=[]
for name,r in errors.items():
    for c in r['top_confusions'][:3]:confusionrows.append([name.replace('__',' / '),c['reference']+' → '+c['prediction'],str(c['count'])])
table('Các cặp ký tự nhầm lẫn phổ biến trên test',['Cấu hình','Nhãn → dự đoán','Số lần'],confusionrows)
heading('VII. Kiểm tra sơ bộ trên scan thật')
realrows=[]
for model in models:
    for key in conditions[:3]:
        m=data[('real',model,key)]['metrics'];realrows.append([model,key.replace('lanczos_',''),f'{m["cer"]*100:.3f}',f'{m["wer"]*100:.3f}',f'{m["exact_match"]*100:.2f}'])
table('Bảng VI. 44 dòng crop từ 9 tài liệu; nhãn cần tác giả xác nhận',['Model','Lọc','CER (%)','WER (%)','Đúng dòng (%)'],realrows)
for model in models:
    a=data[('real',model,'lanczos_none')]['metrics'];b=data[('real',model,'lanczos_pre')]['metrics']
    c=next(c for c in comparisons if c['stage']=='real' and c['model']==model)
    lo,hi=np.array(c['cer_ci95'])*100
    paragraph(f'{model}: delta CER với làm mượt trước là {100*(b["cer"]-a["cer"]):+.3f} điểm phần trăm, CI theo tài liệu [{lo:+.3f}; {hi:+.3f}]. Chỉ có chín nhóm tài liệu nên khoảng này cần được diễn giải thận trọng, đặc biệt do nhãn dòng chưa có kiểm tra tác giả độc lập.')
paragraph('Phần scan không dùng để chọn tham số và được báo cáo riêng với phần tổng hợp. Nó chỉ là kiểm tra bổ sung trên các crop hợp lệ theo quy trình đã mô tả, không phải đánh giá end-to-end cả trang, không bao gồm lỗi phát hiện vùng chữ, và không đại diện mọi ảnh scan. Những ứng viên nhiều dòng/nhiều cột hoặc không khớp nhãn nguồn đã được loại trước khi xem dự đoán, với lý do lưu trong excluded.json.')
heading('VIII. Thảo luận, giới hạn và khả năng tái lập')
paragraph('Kết quả cho thấy pipeline nhập ảnh của một checkpoint pretrained có thể ảnh hưởng đáng kể đến độ chính xác. Làm mượt làm giảm lỗi trên chữ dựng rõ ở cả hai checkpoint; tuy nhiên không suy diễn ảnh mờ luôn tốt. Một giả thuyết là phép lọc làm đầu vào gần phân bố ảnh pretrained hơn hoặc giảm nét gắt khi resize. Các phép đối chứng hiện tại chưa phân biệt hoàn toàn các giải thích này.')
paragraph('Dữ liệu tổng hợp chỉ gồm bốn font, cỡ chữ và nền được kiểm soát, văn bản từ cùng một nguồn. Tách câu chính xác không loại bỏ sự tương đồng của các mẫu câu theo chủ đề, và chưa biết giao nhau với dữ liệu pretrained. Phần scan nhỏ, có lựa chọn vùng và cần tác giả kiểm tra nhãn. Chưa có ảnh chụp đa thiết bị, nhiều cỡ chữ, giấy cũ hoặc handwriting. Chưa đủ cơ sở tuyên bố ưu thế trên benchmark rộng hoặc kết quả sẵn sàng triển khai thực tế.')
paragraph('Hai checkpoint có cùng họ backbone VGG nhưng quy trình pretrained chưa được kiểm soát, nên so sánh chỉ phản ánh hai cấu hình được cung cấp. Lưới sigma hữu hạn và điểm chọn nằm ở biên trên của lưới; đây không phải chứng minh tối ưu toàn cục. Các CI thứ cấp chưa điều chỉnh nhiều so sánh. Thời gian batch chịu ảnh hưởng chiều rộng và nhóm ảnh, không dùng để kết luận độ trễ end-to-end.')
paragraph('Mã nguồn, protocol, hash ảnh và model, manifest, selection.json, JSONL từng batch và toàn bộ dự đoán được lưu kèm. Quy trình kiểm tra lại CER/WER/đúng dòng từ dự đoán trước khi tạo bảng. Tập phát triển và test mới không dùng 500 câu của thực nghiệm thăm dò. Dữ liệu và các kết quả cũ được giữ làm lịch sử thăm dò, không gộp vào số mẫu kiểm thử chính.')
heading('IX. Kết luận')
paragraph('Nghiên cứu đã thực hiện lựa chọn tham số trên tập phát triển, kiểm thử theo câu và font, đối chứng hai checkpoint và khảo sát resampler/vị trí lọc. Làm mượt mức chọn giúp giảm CER trên bộ chữ in tổng hợp mới; bộ lọc resize cũng là yếu tố quan trọng. Kiểm tra scan nhỏ được tách riêng và chưa đủ để xác nhận khả năng tổng quát. Hướng tiếp theo là xác nhận nhãn scan bởi tác giả, mở rộng tập tài liệu và font độc lập, đồng thời kiểm tra thêm cỡ chữ và các cơ chế suy giảm thực tế. Không cần huấn luyện lại model để thực hiện các phép đánh giá này.')
heading('Tài liệu tham khảo')
references=[
'[1] A. El Harraj và N. Raissouni, “OCR accuracy improvement on document images through a novel pre-processing approach,” Signal & Image Processing: An International Journal, vol. 6, no. 4, 2015. DOI: 10.5121/sipij.2015.6401. https://arxiv.org/abs/1509.03456',
'[2] N. Nguyen và cộng sự, “Dictionary-guided Scene Text Recognition,” CVPR, pp. 7379–7388, 2021. DOI: 10.1109/CVPR46437.2021.00730. https://github.com/VinAIResearch/dict-guided',
'[3] pbcquoc, VietOCR: Transformer OCR, mã nguồn và model pretrained. https://github.com/pbcquoc/vietocr',
'[4] Pillow, ImageFilter và các bộ lọc resampling; thí nghiệm dùng Pillow 11.3.0. https://pillow.readthedocs.io/en/stable/reference/ImageFilter.html',
'[5] ihbkaiser, synthetic-vi-news-ocr, revision 9673f6c525b33da184a3182bef797cf9ffe33db3. https://huggingface.co/datasets/ihbkaiser/synthetic-vi-news-ocr',
'[6] V.-A. Nguyen và Neural Research Lab, vn-ocr-documents-eval, 2026. Revision và nguồn từng trang lưu trong real/source.json, metadata_source.jsonl. https://huggingface.co/datasets/nrl-ai/vn-ocr-documents-eval',
'[7] B. Efron, “Bootstrap Methods: Another Look at the Jackknife,” The Annals of Statistics, vol. 7, no. 1, pp. 1–26, 1979. DOI: 10.1214/aos/1176344552. https://doi.org/10.1214/aos/1176344552']
for ref in references:paragraph(ref)
table_number=0
roman=['I','II','III','IV','V','VI','VII','VIII','IX','X']
for item in sections:
    if item['kind']=='table':
        caption=re.sub(r'^Bảng\s+[IVX]+\.\s*|^Bảng\s+','',item['caption'])
        item['caption']='Bảng '+roman[table_number]+'. '+caption
        table_number+=1
content=dict(title=title,title_en='Effects of Smoothing and Resampling on Vietnamese Printed Text Recognition: Experiments with Two Pretrained VietOCR Models',abstract=abstract,sections=sections,author='Nguyễn Thị Khánh Linh, Nguyễn Đức Mạnh, Vũ Đức Tài',affiliation='Học viện Công nghệ Bưu chính Viễn thông (PTIT)',status='Báo cáo môn học theo dạng bài báo - bản thảo để rà soát')
(OUT/'paper_content.json').write_text(json.dumps(content,ensure_ascii=False,indent=2),encoding='utf-8')
markdown=['# '+title,'','## '+content['title_en'],'','**'+content['author']+'**','',content['affiliation'],'','## Tóm tắt','',abstract,'']
for item in sections:
    if item['kind']=='heading':markdown+=['## '+item['text'],'']
    elif item['kind']=='paragraph':markdown+=[item['text'],'']
    elif item['kind']=='figure':markdown+=['!['+item['caption']+']('+Path(item['file']).name+')','']
    else:
        markdown += [item['caption'],'','| '+' | '.join(item['headers'])+' |','| '+' | '.join('---' for _ in item['headers'])+' |']
        markdown += ['| '+' | '.join(row)+' |' for row in item['rows']];markdown+=['']
(OUT/'Ban_thao_nghien_cuu_VietOCR.md').write_text('\n'.join(markdown),encoding='utf-8')
(OUT/'environment.json').write_text(json.dumps({p:importlib.metadata.version(p) for p in ['vietocr','torch','torchvision','Pillow','jiwer','numpy']},indent=2),encoding='utf-8')
realmanifest=json.loads((DATA/'real/manifest.json').read_text(encoding='utf-8'))
review=['<!doctype html><html lang="vi"><meta charset="utf-8"><title>Rà soát nhãn scan</title><style>body{font:16px system-ui;margin:24px}section{padding:15px;border-bottom:1px solid #ddd}img{max-width:100%}</style><h1>Rà soát 44 nhãn dòng scan</h1><p>Nhãn được trợ lý AI chép từ ảnh và khớp nhãn trang nguồn. Cần tác giả xác nhận trực tiếp trước khi gửi công bố; chưa có hai người gán nhãn độc lập.</p>']
for row in realmanifest:review.append(f"<section><h2>{row['id']}</h2><img src='../real/{row['image']}'><p>{html.escape(row['reference'])}</p><p>Góc deskew: {row['deskew_angle']}; bbox: {row['bbox']}</p></section>")
(OUT/'Ra_soat_nhan_scan.html').write_text(''.join(review)+'</html>',encoding='utf-8')
print('AUDIT PASSED',len(data),'condition/model results; grouped bootstrap and error analysis saved')
print('REPORT',OUT/'Ban_thao_nghien_cuu_VietOCR.md')
for stage in ['test','real']:
    for model in models:
        for key in ['lanczos_none','lanczos_pre']:print(stage,model,key,data[(stage,model,key)]['metrics'])
