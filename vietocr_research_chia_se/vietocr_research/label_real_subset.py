"""Visual line transcriptions cross-checked against the source page transcript.
No VietOCR prediction is used to create or filter these labels.
"""
import json,hashlib,unicodedata
from pathlib import Path
ROOT=Path(__file__).resolve().parent/'real'
norm=lambda s:' '.join(unicodedata.normalize('NFC',s).split())
labels={
'real_qd_729_ttg':[
'Căn cứ Luật Tổ chức Chính phủ ngày 19 tháng 02 năm 2025;',
'Căn cứ Luật Tổ chức chính quyền địa phương ngày 16 tháng 6 năm 2025;',
None,
'Bộ Nội vụ tại Tờ trình số 252/TTr-BNV ngày 17 tháng 4 năm 2026.',
'QUYẾT ĐỊNH:',
'Thành ủy Đà Nẵng nhiệm kỳ 2025 - 2030.'],
'real_cv_3722_metro':[
'Thường trực Chính phủ Phạm Gia Túc có ý kiến như sau:',None,
'Văn phòng Chính phủ thông báo để các Bộ, cơ quan biết, thực hiện./.'],
'real_nq_115_ba_vi':[
'Căn cứ Luật Tổ chức chính quyền địa phương ngày 16 tháng 6 năm 2025;',
'Căn cứ Nghị quyết số 02-NQ/TW ngày 17 tháng 3 năm 2026 của Bộ Chính',
'trị về xây dựng và phát triển Thủ đô Hà Nội trong kỷ nguyên mới;',
'Căn cứ Nghị định số 39/2022/NĐ-CP ngày 18 tháng 6 năm 2022 của Chính',
'phủ ban hành Quy chế làm việc của Chính phủ;',
'Theo đề nghị của Bộ trưởng Bộ Nông nghiệp và Môi trường tại Tờ trình số',
'4017/TTr-BNNMT ngày 23 tháng 4 năm 2026 và Báo cáo số 4123/BC-BNNMT',
'ngày 26 tháng 4 năm 2026; của Ủy ban nhân dân Thành phố Hà Nội tại Tờ trình',
'số 83/TTr-UBND ngày 31 tháng 3 năm 2026, các văn bản số 1407/UBND-NNMT',
'ngày 05 tháng 4 năm 2026, số 1446/UBND-NNMT ngày 07 tháng 4 năm 2026 và',
'Báo cáo số 139/BC-UBND ngày 23 tháng 4 năm 2026;',
'Trên cơ sở kết quả biểu quyết của các Thành viên Chính phủ.'],
'real_qd_707_ttg':[
'Thái Bình Dương về chống rửa tiền (APG) đối với Việt Nam',
'THỦ TƯỚNG CHÍNH PHỦ',
'Căn cứ Luật Tổ chức Chính phủ ngày 18 tháng 02 năm 2025;',
'Căn cứ Luật Ngân hàng Nhà nước Việt Nam ngày 16 tháng 6 năm 2010;',
'Căn cứ Luật Phòng, chống rửa tiền ngày 15 tháng 11 năm 2022;',
'Căn cứ Luật Phòng, chống khủng bố ngày 12 tháng 6 năm 2013;',
'Căn cứ Nghị định số 81/2019/NĐ-CP ngày 01 tháng 11 năm 2019 của',
'Chính phủ về phòng, chống phổ biến vũ khí hủy diệt hàng loạt;',
'Theo đề nghị của Thống đốc Ngân hàng Nhà nước Việt Nam tại Tờ trình'],
'real_tt_21_bct_fuel':[None,'số 80/2023/NĐ-CP;',
'Theo đề nghị của Cục trưởng Cục Quản lý và Phát triển thị trường trong'],
'real_hanoi_qd_2280_water':[
'Căn cứ Luật Xây dựng ngày 18/6/2014; Luật sửa đổi, bổ sung một số điều',
'của Luật Xây dựng ngày 17/6/2020;',
'Căn cứ Thông báo số 212-TB/TU ngày 23/01/2026 của Thành ủy Hà Nội;',
'Thành phố mùa mưa năm 2026.',
'QUYẾT ĐỊNH:',
'Điều 2. Quyết định này có hiệu lực từ ngày ký.'],
'real_hanoi_tb_453_flag':[
'đúng quy định./.',None,None,None,
'- Chủ tịch UBND Thành phố;',
'- Các Phó Chủ tịch UBND Thành phố;',
'- UB MTTQ VN TP và các đoàn thể TP;',
'- Các Sở, ban, ngành Thành phố;',
'- UBND các phường, xã;'],
'real_hanoi_kh_173_festival':[
'I. MỤC ĐÍCH, YÊU CẦU',
'1. Mục đích',
'- Festival Thăng Long - Hà Nội lần thứ II, năm 2026 được tổ chức nhằm tôn'],
'real_tt_37_bca_vehicle':[
'112/2025/QH15;',
'Căn cứ Luật Trật tự, an toàn giao thông đường bộ số 36/2024/QH15;',
'Theo đề nghị của Cục trưởng Cục Cảnh sát giao thông;',
'VÀ THÔNG TƯ SỐ 51/2025/TT-BCA NGÀY 30 THÁNG 6 NĂM 2025']}
candidates=json.loads((ROOT/'candidate_manifest.json').read_text(encoding='utf-8'))
source={r['doc_id']:r for r in [json.loads(s) for s in (ROOT/'metadata_source.jsonl').read_text(encoding='utf-8').splitlines()]}
accepted=[];excluded=[]
for row in candidates:
    i=int(row['id'].rsplit('_',1)[1]);label=labels[row['doc_id']][i]
    if label is None:
        excluded.append(dict(**row,reason='multiline or multiple columns in candidate crop'));continue
    label=norm(label)
    # Only source-supported labels enter the quantitative external check.
    supported=label in norm(source[row['doc_id']]['text'])
    if not supported:
        excluded.append(dict(**row,reference=label,reason='visual label not an exact substring of provider page transcript; requires human review'));continue
    accepted.append(dict(**row,reference=label,font='real_scan',text_group=row['doc_id'],
                         sha256=hashlib.sha256((ROOT/row['image']).read_bytes()).hexdigest(),
                         label_provenance='AI visual transcription, exact source-page transcript match; author review still required'))
(ROOT/'manifest.json').write_text(json.dumps(accepted,ensure_ascii=False,indent=2),encoding='utf-8')
(ROOT/'excluded.json').write_text(json.dumps(excluded,ensure_ascii=False,indent=2),encoding='utf-8')
(ROOT/'visual_labels.json').write_text(json.dumps(labels,ensure_ascii=False,indent=2),encoding='utf-8')
print('ACCEPTED',len(accepted),'documents',len({r['doc_id'] for r in accepted}),'EXCLUDED',len(excluded))
for row in excluded:
    if row.get('reference'):print('REVIEW',row['id'],row['reference'])
