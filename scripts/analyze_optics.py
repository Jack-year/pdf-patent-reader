"""
光学设计专利参数提取工具
从专利文本中自动识别和提取镜头光学设计参数
"""
import re, json, sys, io, argparse
from pathlib import Path

if sys.platform == 'win32':
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')

# ── 参数正则模式 ──────────────────────────────

PARAM_PATTERNS = {
    # 透镜材料
    'lens_count': [
        r'(?:包括|由|comprising)\s*(?:了)?\s*(?:第一|第二|第三|第四|第五|第六|第七|第八|第九|第十)(?:透镜|镜片|lens)',
        r'(\d+)[片枚个]\s*(?:透镜|镜片)',
    ],
    'focal_length': [
        r'(?:有效焦距|焦距)\s*(?:f|EFL)?\s*[：:＝=]+\s*([\d.]+)\s*(?:mm|毫米)?',
        r'焦距\s*f\s*[：:＝=]+\s*([\d.]+)\s*(?:mm|毫米)?',
        r'focal\s*length\s*[：:＝=]+\s*([\d.]+)\s*(?:mm)?',
    ],
    'f_number': [
        r'(?:F\s*(?:数|值|no|number)|Fno|光圈[数值])\s*[：:＝=]+\s*([\d.]+)',
        r'F\s*(?:数|值|no|number)\s*(?:为|是|满足)\s*([\d.]+)',
    ],
    'fov': [
        r'(?:视场角|FOV|Field\s*of\s*[Vv]iew)\s*[：:=]?\s*([\d.]+)\s*[°度]?',
        r'(?:全视场角|最大视场角|半视场角)\s*[：:=]?\s*([\d.]+)\s*[°度]?',
        r'Semi[-\s]?FOV[：:=]?\s*([\d.]+)\s*[°度]?',
    ],
    'ttl': [
        r'(?:光学总长|TTL|总长|总长度)\s*[：:=]?\s*([\d.]+)\s*(?:mm|毫米)?',
        r'轴上距离\s*TTL[：:=]?\s*([\d.]+)',
    ],
    'epd': [
        r'(?:入[射瞳]直径|EPD)\s*[：:=]?\s*([\d.]+)\s*(?:mm|毫米)?',
    ],
    'imgh': [
        r'(?:像高|成像[面圆]|ImgH|Image\s*[Hh]eight)\s*[：:=]?\s*([\d.]+)\s*(?:mm|毫米)?',
        r'有效像素区域对角线长[的一半]?\s*(?:ImgH)?[：:=]?\s*([\d.]+)',
    ],
    'wavelength': [
        r'(?:工作波长|波长)\s*[：:=]?\s*([\d.]+)\s*(?:μm|nm|微米|纳米)?',
        r'wavelength[：:=]?\s*([\d.]+)\s*(?:μm|nm)?',
    ],
    'back_focal_length': [
        r'(?:后焦距|BFL|back\s*focal)\s*[：:=]?\s*([\d.]+)\s*(?:mm|毫米)?',
        r'后工作距[：:=]?\s*([\d.]+)\s*(?:mm|毫米)?',
    ],
}

# 透镜元件参数
LENS_ELEMENT_RE = re.compile(
    r'(?:第([一二三四五六七八九十\d]+)\s*(?:透镜|镜片|lens)|'
    r'(?:第一|第二|第三|第四|第五|第六|第七|第八|第九|第十)(?:透镜|镜片))',
    re.MULTILINE
)

# 光焦度
POWER_RE = re.compile(
    r'(?:第[一二三四五六七八九十\d]+\s*(?:透镜|镜片))(?:.*?)(具有)?\s*'
    r'(正|负|positive|negative)\s*(?:光焦度|折射力|屈光度|power)',
    re.IGNORECASE
)

# 折射率 Nd / 阿贝数 Vd
ND_VD_RE = re.compile(
    r'(?:折射率|Nd?|refractive\s*index)\s*[Nn]?\s*(\d+)\s*[：:=]?\s*([\d.]+).*?'
    r'(?:阿贝|Vd?|Abbe)\s*[Vv]?\s*(\d+)\s*[：:=]?\s*([\d.]+)',
    re.DOTALL
)

# 曲率半径
CURVATURE_RE = re.compile(
    r'(?:R\d+|曲率半径\s*R?\s*(\d+))\s*[：:=]?\s*([\d.-]+)\s*(?:mm|毫米)?'
)

# 非球面
ASPHERIC_RE = re.compile(
    r'(非球面|aspheric|自由曲面|free\s*form|偶次非球面|高次非球面)',
    re.IGNORECASE
)

# 不等式条件
INEQ_RE = re.compile(
    r'([\d.]+)\s*(<|<=|≤|>|>=|≥)\s*([A-Za-z\(\)\s+\-*/.Σ∑Δθω]+)\s*'
    r'(<|<=|≤|>|>=|≥)\s*([\d.]+)',
    re.MULTILINE
)


def extract_patent_meta(text):
    """提取专利元信息"""
    meta = {}

    patterns = {
        'patent_number': r'(?:专利号|授权公告号|申请公布号|Patent\s*No\.?)\s*[：:]?\s*([A-Z]{2}\s*\d+[A-Z]?\d*)',
        'application_number': r'(?:申请号|Application\s*No\.?)\s*[：:]?\s*([\d.]+)',
        'title': r'(?:\(54\)\s*(?:发明名称|实用新型名称))\s*\n?\s*(.+?)(?:\n|$)',
        'applicant': r'(?:\(71\)\s*申请人|\(73\)\s*专利权人)\s*\n?\s*(.+?)(?:\n|$)',
        'inventors': r'(?:\(72\)\s*发明人)\s*\n?\s*(.+?)(?:\n|$)',
        'filing_date': r'(?:\(22\)\s*申请日)\s*\n?\s*([\d.]+)',
        'ipc': r'(?:\(51\)\s*Int\.?Cl\.?)\s*\n?\s*(.+?)(?:\n\s*(?:\(|$))',
        'abstract': r'(?:\(57\)\s*摘要)\s*\n?\s*(.+?)(?:\n\s*(?:权利|$))',
    }

    for key, pat in patterns.items():
        m = re.search(pat, text, re.MULTILINE | re.DOTALL)
        if m:
            meta[key] = m.group(1).strip().replace('\n', ' ')

    return meta


def extract_inequalities(text):
    """提取所有参数不等式条件"""
    lines = text.split('\n')
    inequalities = []

    for line in lines:
        line = line.strip()
        if not line:
            continue
        # Count comparison operators
        ops = re.findall(r'[<>≤≥]', line)
        if len(ops) >= 2:
            # Clean and normalize
            cleaned = re.sub(r'\s+', ' ', line)
            if len(cleaned) < 200:
                inequalities.append(cleaned)

    return inequalities


def extract_lens_structure(text):
    """提取透镜结构描述"""
    structure = []

    # Find "包括" section describing lens arrangement
    desc_match = re.search(
        r'(?:包括|由.*?组成|comprising)[：:]*\s*(.+?)(?:其中|满足|characterized)',
        text[:5000], re.DOTALL
    )
    if desc_match:
        desc = desc_match.group(1).strip()[:500]
        structure.append({'type': 'overview', 'text': desc})

    # Find individual lens descriptions
    for i in range(1, 11):
        ch = ['一', '二', '三', '四', '五', '六', '七', '八', '九', '十'][i-1] if i <= 10 else str(i)
        pat = re.compile(
            rf'(?:第{ch}(?:透镜|镜片)(?:.*?)(?:(?:具有)?\s*(正|负)\s*(?:光焦度))?'
            rf'(?:.*?)(?:(?:物侧面|物体侧|object\s*side).*?(?:凸|凹|convex|concave))?'
            rf'(?:.*?)(?:(?:像侧面|像侧|image\s*side).*?(?:凸|凹|convex|concave))?'
            rf')',
            re.DOTALL
        )
        m = pat.search(text[:10000])
        if m:
            structure.append({
                'type': f'lens_{i}',
                'text': m.group(0).strip()[:300]
            })

    return structure


def analyze(pdf_path_or_text):
    """综合分析专利文本提取所有光学参数"""
    path = Path(pdf_path_or_text)

    # Determine if input is a file path or raw text
    if path.suffix.lower() == '.pdf' and path.exists():
        # Extract text first
        from extract_patent import extract_text_pymupdf, extract_full_text
        result = extract_text_pymupdf(str(path))
        text = extract_full_text(result)
    elif path.exists() and path.suffix.lower() == '.txt':
        text = path.read_text(encoding='utf-8', errors='replace')
    else:
        text = pdf_path_or_text  # Assume raw text

    meta = extract_patent_meta(text)

    # Extract parameters
    params = {}
    for param_name, patterns in PARAM_PATTERNS.items():
        for pat in patterns:
            matches = re.findall(pat, text, re.IGNORECASE)
            if matches:
                values = [float(m) if isinstance(m, str) and re.match(r'^[\d.]+$', m) else m
                          for m in matches]
                params[param_name] = values[0] if len(values) == 1 else values
                break

    # Extract inequalities
    inequalities = extract_inequalities(text)

    # Extract lens structure
    lens_structure = extract_lens_structure(text)

    # Check for special features
    special = {}
    special['aspheric'] = bool(ASPHERIC_RE.search(text))
    special['glass'] = bool(re.search(r'玻璃|glass', text, re.I))
    special['plastic'] = bool(re.search(r'塑料|树脂|plastic|resin', text, re.I))
    special['ir'] = bool(re.search(r'红外|infrared|LWIR|MWIR|SWIR|thermal', text, re.I))
    special['zoom'] = bool(re.search(r'变焦|变倍|zoom|varifocal', text, re.I))
    special['fixed_focus'] = bool(re.search(r'定焦|fixed\s*focus|prime', text, re.I))

    return {
        'meta': meta,
        'parameters': params,
        'inequalities': inequalities[:20],  # Cap at 20
        'lens_structure': lens_structure,
        'special_features': special,
    }


def main():
    parser = argparse.ArgumentParser(description='光学专利参数提取')
    parser.add_argument('input', help='PDF路径 或 文本文件路径')
    parser.add_argument('--output', choices=['json', 'text'], default='text')
    parser.add_argument('--lang', choices=['cn', 'en', 'auto'], default='auto')

    args = parser.parse_args()

    result = analyze(args.input)

    if args.output == 'json':
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        # Text formatted output
        print("=" * 60)
        print("  专利光学参数分析")
        print("=" * 60)

        meta = result['meta']
        if meta.get('title'):
            print(f"\n  发明名称: {meta['title']}")
        if meta.get('patent_number'):
            print(f"  专利号: {meta['patent_number']}")
        if meta.get('applicant'):
            print(f"  申请人: {meta['applicant']}")
        if meta.get('ipc'):
            print(f"  IPC分类: {meta['ipc']}")
        if meta.get('filing_date'):
            print(f"  申请日: {meta['filing_date']}")

        params = result['parameters']
        if params:
            print(f"\n  ── 光学参数 ──")
            for k, v in params.items():
                print(f"  {k}: {v}")

        special = result['special_features']
        if special:
            active = [k for k, v in special.items() if v]
            if active:
                print(f"\n  ── 特殊特征 ──")
                print(f"  {', '.join(active)}")

        ineqs = result['inequalities']
        if ineqs:
            print(f"\n  ── 设计约束条件 ({len(ineqs)}条) ──")
            for ieq in ineqs[:10]:
                print(f"  {ieq}")

        struct = result['lens_structure']
        if struct:
            print(f"\n  ── 透镜结构 ──")
            for s in struct:
                print(f"  [{s['type']}] {s['text'][:120]}")

        if meta.get('abstract'):
            print(f"\n  ── 摘要 ──")
            print(f"  {meta['abstract'][:300]}")


if __name__ == '__main__':
    main()
