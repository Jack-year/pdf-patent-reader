"""
本地专利PDF导入 — 支持单个PDF、文件夹批量导入、拖入操作
自动提取专利号 → 分类 → 入库 → 更新索引
"""
import json, re, os, sys, io, time, shutil, argparse
from pathlib import Path
from collections import Counter

if sys.platform == 'win32':
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')

BASE_DIR = Path(r"D:\claudetest\专利")
SKILL_DIR = Path(__file__).parent.parent
PAT_RE = re.compile(r'((?:CN|US|JP|WO|EP|KR)\d{6,11}[ABU]?\d?)')
ILLEGAL_CHARS = re.compile(r'[<>:"/\\|?*\n\r\t]')

COMPANY_MAP = {
    'dji': '大疆', 'shenzhen dji': '大疆',
    'insta360': '影石',
    'union optech': '中山联合光电', '中山联合': '中山联合光电', '联合光电': '中山联合光电',
    'sunny optical': '舜宇', '浙江舜宇': '舜宇',
    'yutong optical': '宇瞳', '东莞市宇瞳': '宇瞳', '宇瞳': '宇瞳',
    'o-film': '欧菲光', '欧菲光': '欧菲光',
    'nikon': '尼康', '株式会社尼康': '尼康',
    'canon': '佳能', 'キヤノン': '佳能',
    'sony': '索尼', 'ソニー': '索尼',
    'fujifilm': '富士', '富士フイルム': '富士',
    'ricoh': '理光', 'リコー': '理光', '株式会社リコー': '理光',
    'forecam': '福光', '福建福光': '福光',
}

LENS_KW = [
    'lens', 'optical', 'zoom', 'imaging', 'wide-angle', 'wide angle',
    'telephoto', 'fisheye', 'fish-eye', 'prime lens', 'fixed focus',
    'varifocal', 'lens assembl', 'lens barrel', 'lens group',
    'lens element', 'lens system', 'objective lens', 'ocular lens',
    'eyepiece', 'aperture', 'lens design', 'lens module', 'lens unit',
    'imaging optics', 'projection lens', 'aspheric', 'aspherical',
    'surveillance lens', 'security lens', 'monitoring lens',
    'vehicle lens', 'automotive lens', 'infrared lens', 'ir lens',
    'thermal lens', 'night vision lens', 'endoscope lens',
    'panoramic lens', 'folded optics', 'periscope lens',
    'freeform lens', 'diffractive', 'liquid lens',
    '镜头', '透镜', '光学', '变焦', '对焦', '调焦', '聚焦',
    '广角', '长焦', '短焦', '定焦', '鱼眼',
    '安防镜头', '监控镜头', '车载镜头', '工业镜头',
    '目镜', '物镜', '投影镜头', '显微镜头', '望远镜头',
    '内窥镜', '手机镜头', '摄像镜头', '照相镜头',
    '光圈', '像差', '畸变', '色差',
    '非球面', '自由曲面', '折衍混合', '衍射',
    '光学系统', '成像系统', '光路', '透镜组',
    '镜片', '镜筒', '镜框', '透镜系统',
    '全景', '环视', '航拍', '云台相机',
    '红外镜头', '日夜', '共焦',
    '光学设计', '光学结构', '镜组',
]


def extract_patent_number(name):
    """从文件名提取专利号"""
    m = PAT_RE.search(name.replace(' ', ''))
    return m.group(1) if m else None


def is_lens_by_name(name):
    """基于文件名/标题判断是否镜头相关"""
    name_lower = name.lower()
    for kw in LENS_KW:
        if kw.lower() in name_lower:
            return True
    return False


def safe_name(name):
    name = ILLEGAL_CHARS.sub('', name)
    name = re.sub(r'\s+', ' ', name).strip()
    if len(name) > 180:
        name = name[:180]
    return name


def detect_company_from_filename(name, pn):
    """从文件名或专利号检测公司"""
    name_lower = name.lower()

    # Check patent number prefix for country hint
    if pn and pn.startswith('CN'):
        # CN patent - check against company keyword map
        for key, folder in COMPANY_MAP.items():
            if key in name_lower:
                company_dir = BASE_DIR / folder
                if company_dir.exists():
                    return folder
    elif pn:
        # Non-CN patent - check Japanese companies
        for key, folder in COMPANY_MAP.items():
            company_dir = BASE_DIR / folder
            if company_dir.exists():
                # Check if this company folder has patents from this country
                json_path = company_dir / 'patents.json'
                if json_path.exists():
                    try:
                        with open(json_path, 'r', encoding='utf-8') as f:
                            data = json.load(f)
                        for p in data.get('patents', []):
                            existing_pn = p.get('patent_number', '')
                            if existing_pn.startswith(pn[:2]):
                                return folder
                    except Exception:
                        pass

    return None


def update_patents_json(company_dir, company_name, entries):
    """批量更新 patents.json"""
    json_path = company_dir / 'patents.json'
    data = {'company': company_name, 'patents': [], 'total': 0}

    if json_path.exists():
        try:
            with open(json_path, 'r', encoding='utf-8') as f:
                data = json.load(f)
        except Exception:
            pass

    existing = {p.get('patent_number', '') or p.get('pub_num', '') for p in data.get('patents', [])}
    added = 0

    for entry in entries:
        pn = entry.get('patent_number', '')
        if not pn or pn in existing:
            continue
        existing.add(pn)
        data['patents'].append({
            'patent_number': pn,
            'title': entry.get('title', ''),
            'is_lens': entry['is_lens'],
            'pub_num': pn,
            'assignee': entry.get('company', company_name),
        })
        added += 1

    data['total'] = len(data['patents'])

    with open(json_path, 'w', encoding='utf-8') as f:
        json.dump(data, f, ensure_ascii=False, indent=2)

    return added


def import_one(pdf_path, company, mode='copy'):
    """导入单个PDF"""
    pdf_path = Path(pdf_path)
    if not pdf_path.exists() or pdf_path.suffix.lower() != '.pdf':
        return None, f"不是有效的 PDF 文件: {pdf_path}"

    name = pdf_path.stem
    pn = extract_patent_number(name)

    # Classify
    is_lens = is_lens_by_name(name)
    subfolder = '镜头光学设计' if is_lens else '其他专利'

    # Determine company
    company_dir = None
    if company:
        company_dir = BASE_DIR / company
        if not company_dir.exists():
            return None, f"公司文件夹不存在: {company}。已有: {[d.name for d in BASE_DIR.iterdir() if d.is_dir() and d.name not in ['知乎博主', '__pycache__']]}"
    else:
        detected = detect_company_from_filename(name, pn)
        if detected:
            company_dir = BASE_DIR / detected
            company = detected

    if not company_dir:
        return None, f"无法确定目标公司，请用 --company 指定"

    # Target
    target_dir = company_dir / subfolder
    target_dir.mkdir(parents=True, exist_ok=True)
    target_name = safe_name(name)
    if not target_name or len(target_name) < 2:
        target_name = pdf_path.stem
    target = target_dir / f"{target_name}.pdf"

    # Handle conflicts
    if target.exists():
        for i in range(1, 1000):
            alt = target_dir / f"{target_name}_{i}.pdf"
            if not alt.exists():
                target = alt
                break

    # Copy or move
    try:
        if mode == 'move':
            shutil.move(str(pdf_path), str(target))
        else:
            shutil.copy2(str(pdf_path), str(target))
    except Exception as e:
        return None, f"文件操作失败: {e}"

    entry = {
        'patent_number': pn or '',
        'title': target_name,
        'is_lens': is_lens,
        'company': company,
    }

    return entry, target


def import_folder(folder_path, company=None, mode='copy', recursive=False):
    """导入文件夹中所有PDF"""
    folder = Path(folder_path)
    if not folder.is_dir():
        print(f"[ERROR] 不是有效的文件夹: {folder}")
        return [], []

    pattern = '**/*.pdf' if recursive else '*.pdf'
    pdf_files = list(folder.glob(pattern))
    print(f"\n  找到 {len(pdf_files)} 个 PDF 文件")

    if not pdf_files:
        return [], []

    results = []
    stats = Counter()
    batch_entries = {}

    for i, pdf in enumerate(pdf_files, 1):
        print(f"  [{i}/{len(pdf_files)}] {pdf.name[:70]}...", end=' ')

        entry, result = import_one(str(pdf), company, mode)
        if entry:
            results.append(entry)
            stats['success'] += 1
            tag = '[镜头]' if entry['is_lens'] else '[其他]'
            print(f"{tag} → {entry.get('company', '?')}")
            # Collect for batch JSON update
            c = entry.get('company', '')
            batch_entries.setdefault(c, []).append(entry)
        else:
            stats['failed'] += 1
            print(f"跳过: {result}")

    # Batch update patents.json
    for comp_name, entries in batch_entries.items():
        comp_dir = BASE_DIR / comp_name
        added = update_patents_json(comp_dir, comp_name, entries)
        if added:
            stats['json_added'] += added

    return results, stats


def main():
    parser = argparse.ArgumentParser(
        description='本地专利PDF导入 — 支持单个PDF、文件夹、拖入操作',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
示例:
  # 导入单个 PDF
  python import_local.py "D:\\Downloads\\CN123456789A_一种光学镜头.pdf" --company 宇瞳

  # 导入整个文件夹（所有 PDF）
  python import_local.py "D:/Downloads/专利文件" --company 福光

  # 递归导入文件夹（含子目录）
  python import_local.py "D:/Downloads/专利文件" --company 舜宇 --recursive

  # 移动模式（不保留原始文件）
  python import_local.py "D:/Downloads/专利文件" --company 大疆 --move

  # 不重建索引
  python import_local.py "D:/Downloads/专利文件" --company 尼康 --no-index
        """
    )
    parser.add_argument('path', help='PDF文件路径 或 包含PDF的文件夹路径')
    parser.add_argument('--company', '-c', help='目标公司文件夹名（如：舜宇、宇瞳、福光）')
    parser.add_argument('--move', action='store_true', help='移动文件而非复制（默认复制）')
    parser.add_argument('--recursive', '-r', action='store_true', help='递归处理子文件夹')
    parser.add_argument('--no-index', action='store_true', help='不重建搜索索引')

    args = parser.parse_args()
    source = Path(args.path)

    if not source.exists():
        print(f"[ERROR] 路径不存在: {source}")
        sys.exit(1)

    mode = 'move' if args.move else 'copy'
    start_time = time.time()

    if source.is_file():
        print(f"\n{'='*55}")
        print(f"  导入单个 PDF 文件")
        print(f"{'='*55}")
        entry, result = import_one(str(source), args.company, mode)
        if entry:
            tag = '[镜头]' if entry['is_lens'] else '[其他]'
            print(f"  [OK] {tag} → {entry.get('company', '?')}/{entry['title'][:60]}.pdf")
            # Update JSON
            if entry.get('company'):
                update_patents_json(
                    BASE_DIR / entry['company'],
                    entry['company'],
                    [entry]
                )
        else:
            print(f"  [FAIL] {result}")
            sys.exit(1)
    else:
        print(f"\n{'='*55}")
        print(f"  批量导入文件夹: {source.name}")
        print(f"  模式: {'移动' if args.move else '复制'}")
        if args.recursive:
            print(f"  范围: 递归（含子目录）")
        print(f"{'='*55}")
        results, stats = import_folder(str(source), args.company, mode, args.recursive)

    elapsed = time.time() - start_time

    # Summary
    print(f"\n{'='*55}")
    print(f"  导入完成 ({elapsed:.1f}s)")
    if source.is_dir():
        print(f"  成功: {stats.get('success', 0)}, 失败: {stats.get('failed', 0)}")
        print(f"  更新 patents.json: {stats.get('json_added', 0)} 条")
    print(f"{'='*55}")

    # Rebuild search index
    if not args.no_index:
        idx_path = SKILL_DIR / 'index' / 'patent_index.json'
        if idx_path.exists():
            print(f"\n  [INFO] 更新搜索索引...")
            try:
                from build_index import build_index
                build_index(force=True)
            except Exception as e:
                print(f"  [WARN] 索引更新失败: {e}")
        else:
            print(f"\n  [TIP] 搜索索引未建立，运行: python scripts/build_index.py")

    # Show available companies
    print(f"\n  可用公司文件夹:")
    for d in sorted(BASE_DIR.iterdir()):
        if d.is_dir() and d.name not in ['知乎博主', '__pycache__']:
            lens_n = len(list((d/'镜头光学设计').glob('*.pdf'))) if (d/'镜头光学设计').exists() else 0
            other_n = len(list((d/'其他专利').glob('*.pdf'))) if (d/'其他专利').exists() else 0
            print(f"    {d.name:<12s} 镜头={lens_n:>4d}  其他={other_n:>4d}")


if __name__ == '__main__':
    main()
