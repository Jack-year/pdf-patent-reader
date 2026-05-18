"""
专利一键入库 - 输入专利号或 URL，自动完成下载→分类→重命名→入库→更新索引
"""
import json, re, os, sys, io, time, argparse
from pathlib import Path
from playwright.sync_api import sync_playwright
import requests

if sys.platform == 'win32':
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')

BASE_DIR = Path(r"D:\claudetest\专利")
SKILL_DIR = Path(__file__).parent.parent
PAT_RE = re.compile(r'((?:CN|US|JP|WO|EP|KR)\d{6,11}[ABU]?\d?)')
PDF_URL_RE = re.compile(r'https?://patentimages\.storage\.googleapis\.com/[^\s\"\'<>]+\.pdf')
ILLEGAL_CHARS = re.compile(r'[<>:"/\\|?*\n\r\t]')

LENS_KEYWORDS_EN = [
    'lens', 'optical', 'zoom lens', 'imaging lens', 'camera lens',
    'photographic lens', 'wide-angle', 'wide angle', 'telephoto',
    'fisheye', 'fish-eye', 'fish eye', 'prime lens', 'fixed focus',
    'variable focus', 'varifocal', 'lens assembly', 'lens barrel',
    'lens group', 'lens element', 'lens system', 'objective lens',
    'ocular lens', 'eyepiece', 'aperture', 'lens design', 'lens mount',
    'lens module', 'lens unit', 'imaging optics', 'projection lens',
    'projection optics', 'anamorphic', 'catadioptric', 'dioptric',
    'aspheric', 'aspherical', 'focus lens', 'surveillance lens',
    'security lens', 'monitoring lens', 'vehicle lens', 'car camera',
    'automotive lens', 'infrared lens', 'ir lens', 'thermal lens',
    'night vision lens', 'endoscope lens', 'microscope lens',
    'projector lens', 'cinema lens', 'broadcast lens', 'drone camera',
    'aerial camera', 'gimbal camera', 'panoramic lens', '360 lens',
    'folded optics', 'periscope lens', 'folded lens',
    'freeform lens', 'free-form lens', 'diffractive',
    'super lens', 'metalens', 'meta-lens', 'liquid lens',
    'focal length', 'field of view', 'f-number',
]

LENS_KEYWORDS_CN = [
    '镜头', '透镜', '光学', '变焦', '对焦', '调焦', '聚焦',
    '广角', '长焦', '短焦', '定焦', '鱼眼',
    '安防镜头', '监控镜头', '车载镜头', '工业镜头',
    '目镜', '物镜', '投影镜头', '显微镜头', '望远镜头',
    '内窥镜', '手机镜头', '摄像镜头', '照相镜头',
    '光圈', '像差', '畸变', '色差', '清晰度',
    '非球面', '自由曲面', '折衍混合', '衍射',
    '变倍', '倍率', '焦距', '视场', '视场角',
    '光学系统', '成像系统', '光路', '透镜组',
    '镜片', '镜筒', '镜框', '透镜系统',
    '全景', '环视', '航拍', '云台相机',
    '红外镜头', '日夜', '共焦',
    '光学设计', '光学结构', '镜组',
]

HEADERS = {
    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36',
    'Accept-Language': 'zh-CN,zh;q=0.9,en;q=0.8',
}

# ── 公司名映射（专利 assignee → 文件夹名）──
COMPANY_MAP = {
    'dji': '大疆',
    'shenzhen dji': '大疆',
    'insta360': '影石',
    'union optech': '中山联合光电',
    'sunny optical': '舜宇',
    'yutong optical': '宇瞳',
    'o-film': '欧菲光',
    'nikon': '尼康',
    'canon': '佳能',
    'sony': '索尼',
    'fujifilm': '富士',
    'ricoh': '理光',
    'forecam': '福光',
    '福建福光': '福光',
    '浙江舜宇': '舜宇',
    '东莞市宇瞳': '宇瞳',
    '中山联合': '中山联合光电',
    '联合光电': '中山联合光电',
    '欧菲光': '欧菲光',
    '大疆': '大疆',
    '影石': '影石',
    '尼康': '尼康',
    '株式会社尼康': '尼康',
    'キヤノン': '佳能',
    'ソニー': '索尼',
    '富士フイルム': '富士',
    'リコー': '理光',
    '株式会社リコー': '理光',
}


def extract_patent_number(input_str):
    """从输入字符串中提取专利号"""
    m = PAT_RE.search(input_str.strip().replace(' ', ''))
    return m.group(1) if m else None


def is_lens_related(title, abstract):
    """判断是否镜头/光学相关专利"""
    text = f"{title or ''} {abstract or ''}".lower()
    for kw in LENS_KEYWORDS_EN:
        if kw.lower() in text:
            return True
    combined = f"{title or ''} {abstract or ''}"
    for kw in LENS_KEYWORDS_CN:
        if kw in combined:
            return True
    return False


def safe_name(name):
    name = ILLEGAL_CHARS.sub('', name)
    name = re.sub(r'\s+', ' ', name).strip()
    if len(name) > 180:
        name = name[:180]
    return name


def get_chinese_title(page, patent_number):
    """从 /zh 页面获取中文发明名称"""
    try:
        url = f'https://patents.google.com/patent/{patent_number}/zh'
        page.goto(url, timeout=25000, wait_until='networkidle')
        time.sleep(1.5)
        content = page.content()
        title_match = re.search(r'<title>([^<]+)</title>', content)
        if title_match:
            raw = title_match.group(1).strip()
            raw = re.sub(rf'^{re.escape(patent_number)}\s*[-–—]*\s*', '', raw)
            raw = re.sub(r'\s*[-–]\s*Google Patents\s*$', '', raw).strip()
            raw = re.sub(r'\s*[-–]\s*$', '', raw).strip()
            # Verify it has Chinese characters
            if re.search(r'[一-鿿]', raw):
                return raw
    except Exception:
        pass
    return None


def get_patent_info(page, patent_number):
    """获取专利详细信息"""
    url = f'https://patents.google.com/patent/{patent_number}/en'
    info = {
        'patent_number': patent_number,
        'title_en': '',
        'title_cn': '',
        'abstract': '',
        'pdf_url': '',
        'assignee': '',
        'filing_date': '',
        'ipc': '',
    }

    try:
        page.goto(url, timeout=35000, wait_until='networkidle')
        time.sleep(2)
        content = page.content()

        # PDF URL
        m = PDF_URL_RE.search(content)
        if m:
            info['pdf_url'] = m.group(0)

        # English title
        title_m = re.search(r'<title>([^<]+)</title>', content)
        if title_m:
            raw = title_m.group(1).strip()
            raw = re.sub(rf'^{re.escape(patent_number)}\s*[-–—]*\s*', '', raw)
            raw = re.sub(r'\s*[-–]\s*Google Patents\s*$', '', raw).strip()
            info['title_en'] = raw

        # Abstract
        abs_m = re.search(r'<meta\s+name="description"\s+content="([^"]+)"', content)
        if abs_m:
            info['abstract'] = abs_m.group(1).strip()

        # Assignee -- multiple patterns for different page formats
        assignee = ''
        # Pattern 1: JSON-LD structured data
        jsonld_m = re.search(r'"assignee"\s*:\s*"[^"]*name"\s*:\s*"([^"]+)"', content)
        # Pattern 2: HTML meta or text
        for pat in [
            r'<dt[^>]*>\s*(?:Assignee|Applicant|Current Assignee)\s*[：:]*\s*</dt>\s*<dd[^>]*>\s*<a[^>]*>\s*([^<]+)',
            r'(?:Assignee|Applicant|Current Assignee)\s*[：:]\s*<a[^>]*>\s*([^<]+)',
            r'<span[^>]*>\s*(?:Assignee|Current Assignee)\s*[：:]?\s*</span>\s*<span[^>]*>\s*([^<]+)',
            r'"(?:assignee|applicant)"[^"]*"[^"]*"\s*:\s*"([^"]{2,80})"',
            r'<dd[^>]*itemprop="assignee"[^>]*>\s*<a[^>]*>\s*([^<]+)',
            r'<a[^>]*href="[^"]*assignee[^"]*"[^>]*>\s*([^<]{2,80})\s*</a>',
            r'"assigneeName(?:Current)?":"([^"]{2,80})"',
        ]:
            m = re.search(pat, content, re.I)
            if m:
                assignee = m.group(1).strip()
                if len(assignee) > 2:
                    break
        info['assignee'] = re.sub(r'<[^>]+>', '', assignee).strip()

        # Filing date
        date_m = re.search(r'(\d{4}[-/]\d{2}[-/]\d{2})\s*(?:Application|Priority|Filing|Filed)', content, re.I)
        if date_m:
            info['filing_date'] = date_m.group(1)

        # IPC
        ipc_matches = re.findall(r'(G02B\s*\d+[A-Z]?/\d+)', content)
        if ipc_matches:
            info['ipc'] = ', '.join(set(ipc_matches))[:200]

    except Exception as e:
        print(f"  [WARN] 获取详情出错: {e}")

    return info


def find_company_folder(assignee):
    """根据专利受让人匹配已有公司文件夹"""
    if not assignee:
        return None
    assignee_lower = assignee.lower().strip()

    # 精确匹配
    for key, folder in COMPANY_MAP.items():
        if key in assignee_lower or assignee_lower in key:
            company_dir = BASE_DIR / folder
            if company_dir.exists():
                return company_dir

    return None


def update_patents_json(company_dir, company_name, entry):
    """更新公司的 patents.json"""
    json_path = company_dir / "patents.json"
    data = {"company": company_name, "patents": [], "total": 0}

    if json_path.exists():
        try:
            with open(json_path, 'r', encoding='utf-8') as f:
                data = json.load(f)
        except Exception:
            pass

    # Check for duplicate
    existing = {p.get('patent_number', '') or p.get('pub_num', '') for p in data.get('patents', [])}
    if entry['patent_number'] in existing:
        return False

    data['patents'].append({
        'patent_number': entry['patent_number'],
        'title': entry.get('title_cn') or entry.get('title_en', ''),
        'is_lens': entry['is_lens'],
        'pub_num': entry['patent_number'],
        'assignee': entry.get('assignee', ''),
    })
    data['total'] = len(data['patents'])

    with open(json_path, 'w', encoding='utf-8') as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    return True


def add_patent(patent_input, company=None, force_company=False):
    """
    一键添加专利到库
    返回: (success, message, patent_info)
    """
    pn = extract_patent_number(patent_input)
    if not pn:
        return False, f"无法从输入中提取专利号: {patent_input}", None

    print(f"\n{'='*60}")
    print(f"  专利一键入库")
    print(f"  专利号: {pn}")
    print(f"{'='*60}")

    with sync_playwright() as pw:
        browser = pw.chromium.launch(headless=True)
        context = browser.new_context(locale='zh-CN')
        page = context.new_page()

        # ── Step 1: 获取专利信息 ──
        print(f"\n  [1/6] 获取专利详情...")
        info = get_patent_info(page, pn)

        # Get Chinese title
        print(f"  [2/6] 获取中文发明名称...")
        cn_title = get_chinese_title(page, pn)
        if cn_title:
            info['title_cn'] = cn_title
        context.close()
        browser.close()

    if not info['pdf_url']:
        return False, f"未找到 PDF 下载链接", info

    # ── Step 2: 确定目标公司 ──
    print(f"  [3/6] 确定目标文件夹...")
    target_company_dir = None
    company_name = None

    if force_company and company:
        target_company_dir = BASE_DIR / company
        if target_company_dir.exists():
            company_name = company
        else:
            return False, f"指定公司文件夹不存在: {company}（可选: {[d.name for d in BASE_DIR.iterdir() if d.is_dir() and d.name not in ['知乎博主', '__pycache__']]}）", info

    if not target_company_dir:
        target_company_dir = find_company_folder(info.get('assignee', ''))
        if target_company_dir:
            company_name = target_company_dir.name

    if not target_company_dir:
        # List existing companies for user reference
        existing = sorted([
            d.name for d in BASE_DIR.iterdir()
            if d.is_dir() and d.name not in ['知乎博主', '__pycache__']
        ])
        msg = (f"无法自动识别公司（assignee: {info.get('assignee', 'N/A')}），"
               f"请用 --company 指定。已有公司: {', '.join(existing)}")
        return False, msg, info

    print(f"  → 目标文件夹: {company_name}")

    # ── Step 3: 判断是否镜头专利 ──
    print(f"  [4/6] 判断专利类型...")
    title_text = info.get('title_cn') or info.get('title_en') or ''
    is_lens = is_lens_related(title_text, info.get('abstract', ''))
    tag = '[镜头]' if is_lens else '[其他]'
    print(f"  → 类型: {tag}")

    # ── Step 4: 确定文件名并下载 ──
    print(f"  [5/6] 下载 PDF...")
    final_title = info.get('title_cn') or info.get('title_en') or pn
    safe_title = safe_name(final_title)
    if not safe_title or len(safe_title) < 3:
        safe_title = pn

    subfolder = '镜头光学设计' if is_lens else '其他专利'
    target_dir = target_company_dir / subfolder
    target_dir.mkdir(parents=True, exist_ok=True)

    pdf_path = target_dir / f"{safe_title}.pdf"

    # Handle name conflicts
    if pdf_path.exists():
        for i in range(1, 100):
            alt = target_dir / f"{safe_title}_{i}.pdf"
            if not alt.exists():
                pdf_path = alt
                break

    # Download
    try:
        r = requests.get(info['pdf_url'], timeout=90,
                         headers={**HEADERS, 'Referer': 'https://patents.google.com/'})
        if r.status_code == 200 and r.content[:4] == b'%PDF':
            pdf_path.write_bytes(r.content)
            file_size_kb = len(r.content) / 1024
            print(f"  → 下载完成: {pdf_path.name} ({file_size_kb:.0f} KB)")
        else:
            return False, f"PDF 下载失败 (HTTP {r.status_code})", info
    except Exception as e:
        return False, f"下载出错: {e}", info

    # ── Step 5: 更新 patents.json ──
    print(f"  [6/6] 更新 patents.json...")
    entry = {
        'patent_number': pn,
        'title_cn': info.get('title_cn', ''),
        'title_en': info.get('title_en', ''),
        'assignee': info.get('assignee', ''),
        'is_lens': is_lens,
        'filing_date': info.get('filing_date', ''),
        'ipc': info.get('ipc', ''),
    }
    is_new = update_patents_json(target_company_dir, company_name, entry)
    print(f"  → {'新增记录' if is_new else '记录已存在，跳过'}")

    # Done
    print(f"\n{'='*60}")
    print(f"  [OK] 入库完成!")
    print(f"  专利号: {pn}")
    print(f"  发明名称: {final_title[:80]}")
    print(f"  公司: {company_name}")
    print(f"  分类: {'镜头光学设计' if is_lens else '其他专利'}")
    print(f"  文件: {pdf_path}")
    print(f"{'='*60}")

    return True, "入库成功", entry


def main():
    parser = argparse.ArgumentParser(
        description='专利一键入库 - 输入专利号或 Google Patents URL，自动下载入库',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
示例:
  python add_patent.py CN215297810U
  python add_patent.py US2021001234A1
  python add_patent.py "https://patents.google.com/patent/CN112285884A/zh"
  python add_patent.py CN119781148A --company 宇瞳
  python add_patent.py CN119781148A --company 福光 --force
        """
    )
    parser.add_argument('patent', help='专利号 (如 CN215297810U) 或 Google Patents URL')
    parser.add_argument('--company', '-c', help='目标公司文件夹名（如：舜宇、宇瞳、福光）')
    parser.add_argument('--force', '-f', action='store_true', help='强制使用 --company 指定的文件夹')
    parser.add_argument('--no-index', action='store_true', help='不重建搜索索引')

    args = parser.parse_args()

    success, message, info = add_patent(
        args.patent,
        company=args.company,
        force_company=args.force,
    )

    if not success:
        print(f"\n  [FAIL] {message}")
        sys.exit(1)
    else:
        # Rebuild index
        if not args.no_index:
            idx_path = SKILL_DIR / "index" / "patent_index.json"
            if idx_path.exists():
                print(f"\n  [INFO] 更新搜索索引...")
                try:
                    from build_index import build_index
                    build_index(force=True)
                except Exception as e:
                    print(f"  [WARN] 索引更新失败（可稍后手动重建）: {e}")
            else:
                print(f"\n  [TIP] 搜索索引尚未建立，运行: python scripts/build_index.py")


if __name__ == '__main__':
    main()
