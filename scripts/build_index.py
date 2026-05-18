"""
专利光学参数索引构建器
扫描所有公司镜头专利，批量提取光学参数，建立可搜索索引
"""
import json, re, sys, io, time
from pathlib import Path
from collections import defaultdict

if sys.platform == 'win32':
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')

try:
    import fitz
except ImportError:
    print("[ERROR] 请安装 PyMuPDF: pip install pymupdf")
    sys.exit(1)

BASE_DIR = Path(r"D:\claudetest\专利")
INDEX_PATH = Path(__file__).parent.parent / "index" / "patent_index.json"

# ── 关键词分类 ──

APPLICATION_KW = {
    '安防监控': ['监控', '安防', 'surveillance', 'security', 'monitoring'],
    '车载': ['车载', 'vehicle', 'automotive', 'car', '车载', 'ADAS', '后视'],
    '手机/模组': ['手机', 'mobile', 'phone', '模组', 'module', '微型'],
    '红外热成像': ['红外', 'infrared', 'thermal', 'LWIR', 'MWIR', 'SWIR', '热成像', '夜视'],
    '投影': ['投影', 'projection', 'projector'],
    '机器视觉/工业': ['工业', '检测', 'inspection', 'machine vision', '测量'],
    '航拍/无人机': ['航拍', '无人机', 'drone', 'aerial', '云台', 'gimbal'],
    '全景/360': ['全景', 'panoramic', '360', '鱼眼', 'fisheye', '环视'],
    '内窥镜/医疗': ['内窥镜', 'endoscope', '医疗', 'medical'],
    '显微': ['显微', 'microscope'],
    '望远': ['望远', 'telescope', '长焦', 'telephoto'],
}

STRUCTURE_KW = {
    '非球面': ['非球面', 'aspheric'],
    '自由曲面': ['自由曲面', 'freeform', 'free-form'],
    '折衍混合': ['衍射', 'diffractive', 'DOE', '折衍'],
    '变焦': ['变焦', 'zoom', 'varifocal', '变倍'],
    '定焦': ['定焦', 'fixed focus', 'prime lens'],
    '玻璃透镜': ['玻璃', 'glass'],
    '塑料透镜': ['塑料', 'plastic', 'resin'],
    '双远心': ['远心', 'telecentric'],
    '反射式': ['反射', 'catadioptric', 'reflective'],
}


def extract_params(text):
    """从专利文本提取所有可量化参数和分类"""
    result = {
        'focal_length': None,
        'f_number': None,
        'fov': None,
        'ttl': None,
        'epd': None,
        'imgh': None,
        'lens_count': None,
        'application': [],
        'structure': [],
        'has_inequalities': False,
    }

    # 焦距
    m = re.search(r'(?:有效焦距|焦距)\s*(?:f|EFL)?\s*[：:＝=]+\s*([\d.]+)\s*(?:mm|毫米)?', text)
    if not m:
        m = re.search(r'focal\s*length\s*[：:＝=]+\s*([\d.]+)', text, re.I)
    if m:
        result['focal_length'] = float(m.group(1))

    # F数
    m = re.search(r'(?:F\s*(?:数|值|no|number)|Fno|光圈[数值])\s*[：:＝=]+\s*([\d.]+)', text)
    if not m:
        m = re.search(r'F\s*(?:数|值|no|number)\s*(?:为|是|满足)\s*([\d.]+)', text)
    if m:
        result['f_number'] = float(m.group(1))

    # 视场角
    m = re.search(r'(?:视场角|FOV|全视场角|最大视场角)\s*[：:＝=]+\s*([\d.]+)\s*[°度]?', text)
    if not m:
        m = re.search(r'(?:FOV|Field\s*of\s*[Vv]iew)\s*[：:＝=]+\s*([\d.]+)', text, re.I)
    if m:
        result['fov'] = float(m.group(1))

    # 半视场角
    if result['fov'] is None:
        m = re.search(r'Semi[-\s]?FOV[：:＝=]?\s*([\d.]+)\s*[°度]?', text)
        if m:
            result['fov'] = float(m.group(1)) * 2  # 转全视场角

    # TTL
    m = re.search(r'(?:光学总长|TTL|总长)\s*[：:＝=]?\s*([\d.]+)\s*(?:mm|毫米)?', text)
    if m:
        result['ttl'] = float(m.group(1))

    # 透镜数量
    lens_nums = re.findall(r'第([一二三四五六七八九十\d]+)\s*(?:透镜|镜片)', text)
    if lens_nums:
        cn_map = {'一':1,'二':2,'三':3,'四':4,'五':5,'六':6,'七':7,'八':8,'九':9,'十':10}
        nums = set()
        for n in lens_nums:
            if n in cn_map:
                nums.add(cn_map[n])
            elif n.isdigit():
                nums.add(int(n))
        if nums:
            result['lens_count'] = max(nums)

    # 应用分类
    text_lower = text[:5000].lower()
    for app, kws in APPLICATION_KW.items():
        if any(kw.lower() in text_lower for kw in kws):
            result['application'].append(app)

    # 结构特征
    for feat, kws in STRUCTURE_KW.items():
        if any(kw.lower() in text_lower for kw in kws):
            result['structure'].append(feat)

    # 是否有不等式约束条件
    ineq_count = len(re.findall(r'[\d.]+\s*[<>≤≥]\s*.+?\s*[<>≤≥]\s*[\d.]+', text[:3000]))
    result['has_inequalities'] = ineq_count >= 2

    return result


def build_index(force=False):
    """构建所有镜头专利的索引"""
    if INDEX_PATH.exists() and not force:
        with open(INDEX_PATH, 'r', encoding='utf-8') as f:
            existing = json.load(f)
        print(f"[INFO] 索引已存在 ({len(existing.get('patents', []))} 条)，使用 --force 重建")
        return existing

    companies = sorted([
        d for d in BASE_DIR.iterdir()
        if d.is_dir() and d.name not in ['知乎博主', '__pycache__']
    ], key=lambda x: x.name)

    patent_index = {
        'version': '2.0',
        'built_at': time.strftime('%Y-%m-%d %H:%M:%S'),
        'total': 0,
        'companies': {},
        'patents': []
    }

    total_processed = 0
    total_failed = 0

    for comp_dir in companies:
        lens_dir = comp_dir / '镜头光学设计'
        if not lens_dir.exists():
            continue

        comp_name = comp_dir.name

        # Load patents.json for metadata
        json_path = comp_dir / 'patents.json'
        patents_meta = {}
        if json_path.exists():
            with open(json_path, 'r', encoding='utf-8') as f:
                meta_data = json.load(f)
            for p in meta_data.get('patents', []):
                pn = (p.get('patent_number') or p.get('pub_num') or '').strip()
                if pn:
                    patents_meta[pn] = {
                        'title': p.get('title', ''),
                        'is_lens': p.get('is_lens', True),
                    }

        pdfs = list(lens_dir.glob('*.pdf'))
        comp_count = 0

        for pdf in pdfs:
            entry = {
                'company': comp_name,
                'filename': pdf.name,
                'patent_number': None,
                'title': None,
                'params': {},
            }

            # Extract patent number from filename
            m = re.search(r'((?:CN|US|JP|WO|EP|KR)\d{6,11}[ABU]?\d?)', pdf.stem)
            if m:
                entry['patent_number'] = m.group(1)
                if m.group(1) in patents_meta:
                    entry['title'] = patents_meta[m.group(1)].get('title', '')

            # If no patent number found, use first 60 chars of filename as title
            if not entry['title']:
                entry['title'] = pdf.stem[:120]

            # Extract text and analyze
            try:
                doc = fitz.open(str(pdf))
                # Read first 8 pages (covers claims + most description)
                pages_text = []
                for i in range(min(8, doc.page_count)):
                    page_text = doc[i].get_text().strip()
                    if len(page_text) > 50:
                        pages_text.append(page_text)
                doc.close()

                if pages_text:
                    full_text = '\n\n'.join(pages_text)
                    params = extract_params(full_text)
                    entry['params'] = params
                else:
                    entry['params'] = {'error': 'no_text'}
                    total_failed += 1

            except Exception as e:
                entry['params'] = {'error': str(e)[:100]}
                total_failed += 1

            patent_index['patents'].append(entry)
            comp_count += 1
            total_processed += 1

            if total_processed % 50 == 0:
                print(f"  已处理: {total_processed} ({comp_name})")

        patent_index['companies'][comp_name] = comp_count
        print(f"  {comp_name}: {comp_count} 个专利")

    patent_index['total'] = total_processed

    # Save index
    INDEX_PATH.parent.mkdir(parents=True, exist_ok=True)
    with open(INDEX_PATH, 'w', encoding='utf-8') as f:
        json.dump(patent_index, f, ensure_ascii=False, indent=2)

    print(f"\n索引构建完成: {total_processed} 个专利, {total_failed} 个失败")
    print(f"索引文件: {INDEX_PATH}")

    # Stats
    lens_with_params = sum(
        1 for p in patent_index['patents']
        if p['params'].get('focal_length') or p['params'].get('fov')
    )
    print(f"有光学参数: {lens_with_params}/{total_processed}")

    return patent_index


if __name__ == '__main__':
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument('--force', action='store_true', help='强制重建索引')
    args = parser.parse_args()
    build_index(force=args.force)
