"""
光学专利智能搜索 - 根据用户输入的系统要求推荐相近专利
"""
import json, re, sys, io, argparse, math
from pathlib import Path

if sys.platform == 'win32':
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')

INDEX_PATH = Path(__file__).parent.parent / "index" / "patent_index.json"
BASE_DIR = Path(r"D:\claudetest\专利")


def load_index():
    """加载专利索引"""
    if not INDEX_PATH.exists():
        print("[ERROR] 索引不存在，请先运行: python scripts/build_index.py")
        sys.exit(1)
    with open(INDEX_PATH, 'r', encoding='utf-8') as f:
        return json.load(f)


def score_patent(patent, requirements):
    """
    根据用户需求评分，分数越高越匹配。
    每项满足得 1.0，部分满足得比例分。
    """
    params = patent.get('params', {})
    if not params or 'error' in params:
        return 0.0, {}

    scores = {}
    total_weight = 0.0
    score = 0.0

    # ── 焦距范围匹配 ──
    target_fl = requirements.get('focal_length')
    fl_tolerance = requirements.get('focal_length_tolerance', 0.3)
    if target_fl:
        actual_fl = params.get('focal_length')
        weight = 2.0
        total_weight += weight
        if actual_fl:
            ratio = actual_fl / target_fl
            if 1 - fl_tolerance <= ratio <= 1 + fl_tolerance:
                scores['focal_length'] = 1.0
                score += weight
            elif 0.5 <= ratio <= 2.0:
                s = max(0, 1 - abs(ratio - 1) / 0.5)
                scores['focal_length'] = round(s, 2)
                score += weight * s
            else:
                scores['focal_length'] = 0.0
        else:
            scores['focal_length'] = 0.0

    # ── F数匹配 ──
    target_f = requirements.get('f_number')
    if target_f:
        actual_f = params.get('f_number')
        weight = 2.0
        total_weight += weight
        if actual_f:
            diff = abs(actual_f - target_f)
            if diff <= 0.3:
                scores['f_number'] = 1.0
                score += weight
            elif diff <= 1.0:
                s = max(0, 1 - (diff - 0.3) / 0.7)
                scores['f_number'] = round(s, 2)
                score += weight * s
            else:
                scores['f_number'] = 0.0
        else:
            scores['f_number'] = 0.0

    # ── 视场角匹配 ──
    target_fov = requirements.get('fov')
    if target_fov:
        actual_fov = params.get('fov')
        weight = 1.5
        total_weight += weight
        if actual_fov:
            ratio = actual_fov / target_fov
            if 0.8 <= ratio <= 1.25:
                scores['fov'] = 1.0
                score += weight
            elif 0.5 <= ratio <= 2.0:
                s = max(0, 1 - abs(ratio - 1))
                scores['fov'] = round(s, 2)
                score += weight * s
            else:
                scores['fov'] = 0.0
        else:
            scores['fov'] = 0.0

    # ── 透镜数量匹配 ──
    target_lc = requirements.get('lens_count')
    if target_lc:
        actual_lc = params.get('lens_count')
        weight = 1.0
        total_weight += weight
        if actual_lc:
            diff = abs(actual_lc - target_lc)
            if diff == 0:
                scores['lens_count'] = 1.0
                score += weight
            elif diff == 1:
                scores['lens_count'] = 0.7
                score += weight * 0.7
            elif diff == 2:
                scores['lens_count'] = 0.3
                score += weight * 0.3
            else:
                scores['lens_count'] = 0.0
        else:
            scores['lens_count'] = 0.0

    # ── 应用场景匹配 ──
    target_apps = requirements.get('application', [])
    if target_apps:
        actual_apps = set(params.get('application', []))
        weight = 1.5
        total_weight += weight
        if target_apps and actual_apps:
            matched = len(set(target_apps) & actual_apps)
            s = min(1.0, matched / max(len(target_apps), 1))
            scores['application'] = round(s, 2)
            score += weight * s
        else:
            scores['application'] = 0.0

    # ── 结构特征匹配 ──
    target_struct = requirements.get('structure', [])
    if target_struct:
        actual_struct = set(params.get('structure', []))
        weight = 1.5
        total_weight += weight
        if target_struct and actual_struct:
            matched = len(set(target_struct) & actual_struct)
            s = min(1.0, matched / max(len(target_struct), 1))
            scores['structure'] = round(s, 2)
            score += weight * s
        else:
            scores['structure'] = 0.0

    # ── 设计约束条件匹配 ──
    if requirements.get('has_inequalities'):
        weight = 0.5
        total_weight += weight
        if params.get('has_inequalities'):
            scores['has_inequalities'] = 1.0
            score += weight
        else:
            scores['has_inequalities'] = 0.0

    # ── 公司过滤 ──
    pref_companies = requirements.get('companies', [])
    if pref_companies:
        company = patent.get('company', '')
        if company not in pref_companies:
            scores['company'] = -1.0
            score -= 0.5

    # 归一化
    final_score = round(score / max(total_weight, 0.01), 3)
    return final_score, scores


def search(requirements, top_n=10):
    """搜索最匹配的专利"""
    index = load_index()

    results = []
    for patent in index['patents']:
        s, details = score_patent(patent, requirements)
        if s > 0:
            results.append((s, details, patent))

    # 按分数降序排列
    results.sort(key=lambda x: x[0], reverse=True)
    return results[:top_n]


def format_result(rank, score, details, patent):
    """格式化单个搜索结果"""
    params = patent.get('params', {})
    lines = []
    lines.append(f"\n{'─'*60}")
    lines.append(f"  #{rank}  匹配度: {score*100:.0f}%   |   {patent['company']}")

    # Title
    title = patent.get('title') or patent['filename']
    lines.append(f"  专利名称: {title}")
    if patent.get('patent_number'):
        lines.append(f"  专利号: {patent['patent_number']}")
    lines.append(f"  文件: {patent['filename']}")

    # Parameters table
    param_items = []
    if params.get('focal_length'):
        param_items.append(f"焦距={params['focal_length']}mm")
    if params.get('f_number'):
        param_items.append(f"F/{params['f_number']}")
    if params.get('fov'):
        param_items.append(f"FOV={params['fov']}°")
    if params.get('lens_count'):
        param_items.append(f"{params['lens_count']}片透镜")
    if params.get('ttl'):
        param_items.append(f"TTL={params['ttl']}mm")
    if param_items:
        lines.append(f"  参数: {' | '.join(param_items)}")

    # Application & structure
    apps = params.get('application', [])
    struct = params.get('structure', [])
    tags = apps + struct
    if tags:
        lines.append(f"  标签: {', '.join(tags)}")

    # Score details
    score_items = []
    for k, v in details.items():
        if isinstance(v, float) and v >= 0:
            score_items.append(f"{k}={v*100:.0f}%")
    if score_items:
        lines.append(f"  评分: {' | '.join(score_items)}")

    return '\n'.join(lines)


def main():
    parser = argparse.ArgumentParser(
        description='光学专利智能搜索',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog='''
示例:
  python search_patents.py --fl 4.0 --fno 1.8 --fov 80 --lens 6 --app 安防监控
  python search_patents.py --fl 50 --struct 非球面 玻璃透镜 --company 舜宇 佳能
  python search_patents.py --fov 120 --app 车载 --top 5
        '''
    )

    parser.add_argument('--fl', type=float, help='目标焦距 (mm)')
    parser.add_argument('--fl-tol', type=float, default=0.3, help='焦距容差 (比例, 默认0.3)')
    parser.add_argument('--fno', type=float, help='目标F数')
    parser.add_argument('--fov', type=float, help='目标视场角 (°)')
    parser.add_argument('--lens', type=int, help='透镜片数')
    parser.add_argument('--app', nargs='*', help='应用场景 (安防监控/车载/手机模组/红外热成像/投影/...)')
    parser.add_argument('--struct', nargs='*', help='结构特征 (非球面/自由曲面/变焦/定焦/玻璃透镜/塑料透镜/...)')
    parser.add_argument('--company', nargs='*', help='偏好公司')
    parser.add_argument('--top', type=int, default=10, help='返回结果数 (默认10)')
    parser.add_argument('--json', action='store_true', help='JSON格式输出')
    parser.add_argument('--rebuild-index', action='store_true', help='先重建索引再搜索')

    args = parser.parse_args()

    # Rebuild index if requested
    if args.rebuild_index:
        from build_index import build_index
        build_index(force=True)

    # Build requirements
    requirements = {}
    if args.fl:
        requirements['focal_length'] = args.fl
        requirements['focal_length_tolerance'] = args.fl_tol
    if args.fno:
        requirements['f_number'] = args.fno
    if args.fov:
        requirements['fov'] = args.fov
    if args.lens:
        requirements['lens_count'] = args.lens
    if args.app:
        requirements['application'] = args.app
    if args.struct:
        requirements['structure'] = args.struct
    if args.company:
        requirements['companies'] = args.company

    if not requirements:
        parser.print_help()
        print("\n[ERROR] 至少需要指定一个搜索参数")
        sys.exit(1)

    print(f"\n  搜索条件: {json.dumps(requirements, ensure_ascii=False)}")
    print(f"  {'─'*50}")

    # Search
    results = search(requirements, top_n=args.top)

    if not results:
        print("\n  [INFO] 没有找到匹配的专利，尝试放宽条件...")
        # Relax tolerance
        if 'focal_length_tolerance' in requirements:
            requirements['focal_length_tolerance'] = 0.5
        if 'focal_length' in requirements:
            requirements['focal_length'] *= 0.8  # Try nearby
        results = search(requirements, top_n=args.top)
        if not results:
            print("  [INFO] 仍未找到匹配专利")
            return

    if args.json:
        output = []
        for rank, (score, details, patent) in enumerate(results, 1):
            output.append({
                'rank': rank,
                'score': round(score * 100),
                'company': patent['company'],
                'title': patent.get('title') or patent['filename'],
                'patent_number': patent.get('patent_number'),
                'filename': patent['filename'],
                'params': patent.get('params', {}),
                'score_details': {k: round(v*100) for k, v in details.items() if isinstance(v, float)},
            })
        print(json.dumps(output, ensure_ascii=False, indent=2))
    else:
        for rank, (score, details, patent) in enumerate(results, 1):
            print(format_result(rank, score, details, patent))

        print(f"\n{'─'*60}")
        print(f"  共找到 {len(results)} 个匹配专利\n")


if __name__ == '__main__':
    main()
