"""
专利PDF文本提取工具
支持: 文本型PDF直接提取 / 扫描型PDF OCR识别
"""
import sys, os, io, argparse, json, re
from pathlib import Path

# Fix Windows console encoding
if sys.platform == 'win32':
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')

try:
    import fitz  # PyMuPDF
except ImportError:
    print("[ERROR] 请安装 PyMuPDF: pip install pymupdf")
    sys.exit(1)

OCR_AVAILABLE = False
try:
    import pytesseract
    from PIL import Image
    # Auto-detect tesseract path on Windows
    if sys.platform == 'win32':
        import os
        possible_paths = [
            r'C:\Program Files\Tesseract-OCR\tesseract.exe',
            r'C:\Program Files (x86)\Tesseract-OCR\tesseract.exe',
        ]
        for tp in possible_paths:
            if os.path.exists(tp):
                pytesseract.pytesseract.tesseract_cmd = tp
                break
    OCR_AVAILABLE = True
except ImportError:
    pass


def has_text(page, threshold=50):
    """检查页面是否包含足够文本（非纯扫描图片）"""
    text = page.get_text().strip()
    return len(text) > threshold


def extract_text_pymupdf(pdf_path, start_page=0, end_page=None):
    """用PyMuPDF提取文本层内容"""
    doc = fitz.open(str(pdf_path))
    result = {
        'total_pages': doc.page_count,
        'has_text': False,
        'text_pages': 0,
        'image_pages': 0,
        'content': [],
        'method': 'pymupdf'
    }

    end = min(end_page or doc.page_count, doc.page_count)

    for i in range(start_page, end):
        page = doc[i]
        text = page.get_text('text', sort=True)
        if has_text(page):
            result['text_pages'] += 1
            result['has_text'] = True
            result['content'].append({
                'page': i + 1,
                'type': 'text',
                'text': text.strip()
            })
        else:
            result['image_pages'] += 1
            result['content'].append({
                'page': i + 1,
                'type': 'image',
                'text': ''
            })

    doc.close()
    return result


def extract_with_ocr(pdf_path, dpi=200, lang='chi_sim+eng'):
    """对扫描版PDF进行OCR"""
    if not OCR_AVAILABLE:
        return None

    doc = fitz.open(str(pdf_path))
    result = {
        'total_pages': doc.page_count,
        'has_text': False,
        'text_pages': 0,
        'image_pages': 0,
        'content': [],
        'method': 'ocr'
    }

    for i in range(doc.page_count):
        page = doc[i]
        if has_text(page):
            text = page.get_text('text', sort=True)
            result['text_pages'] += 1
            result['content'].append({
                'page': i + 1,
                'type': 'text',
                'text': text.strip()
            })
        else:
            result['image_pages'] += 1
            # Convert page to image
            mat = page.get_pixmap(dpi=dpi)
            img = Image.frombytes("RGB", [mat.width, mat.height], mat.samples)
            try:
                text = pytesseract.image_to_string(img, lang=lang)
                text = text.strip()
                if text:
                    result['has_text'] = True
                    result['text_pages'] += 1
                result['content'].append({
                    'page': i + 1,
                    'type': 'ocr',
                    'text': text
                })
            except Exception as e:
                result['content'].append({
                    'page': i + 1,
                    'type': 'ocr_error',
                    'text': '',
                    'error': str(e)
                })

    doc.close()
    return result


def extract_full_text(result):
    """合并所有页面文本"""
    return '\n\n'.join(
        p['text'] for p in result['content'] if p['text'].strip()
    )


def main():
    parser = argparse.ArgumentParser(description='专利PDF文本提取')
    parser.add_argument('pdf_path', help='PDF文件路径')
    parser.add_argument('--output', choices=['text', 'json', 'pages'], default='text',
                        help='输出格式: text=全文, json=结构化, pages=分页')
    parser.add_argument('--start', type=int, default=0, help='起始页(0-based)')
    parser.add_argument('--end', type=int, default=None, help='结束页')
    parser.add_argument('--ocr', action='store_true', help='强制使用OCR')
    parser.add_argument('--dpi', type=int, default=200, help='OCR分辨率')
    parser.add_argument('--lang', default='chi_sim+eng', help='OCR语言')
    parser.add_argument('--check-only', action='store_true', help='仅检查PDF是否可读')

    args = parser.parse_args()
    pdf_path = Path(args.pdf_path)

    if not pdf_path.exists():
        print(f"[ERROR] 文件不存在: {pdf_path}")
        sys.exit(1)

    if args.check_only:
        doc = fitz.open(str(pdf_path))
        page0 = doc[0]
        text_len = len(page0.get_text().strip())
        has_txt = text_len > 50
        total_pages = doc.page_count
        doc.close()
        print(json.dumps({
            'file': str(pdf_path),
            'pages': total_pages,
            'has_text': has_txt,
            'first_page_chars': text_len,
            'needs_ocr': not has_txt
        }, ensure_ascii=False))
        return

    # Extract text
    if args.ocr:
        result = extract_with_ocr(pdf_path, args.dpi, args.lang)
    else:
        result = extract_text_pymupdf(pdf_path, args.start, args.end)

    # Check is image-based → auto OCR
    if not result['has_text'] and not args.ocr and args.output in ('text', 'pages'):
        if OCR_AVAILABLE:
            print("[INFO] 检测到扫描版PDF，自动切换OCR...", file=sys.stderr)
            result = extract_with_ocr(pdf_path, args.dpi, args.lang)
        else:
            print("[WARN] 扫描版PDF且未安装OCR (pytesseract + Tesseract)", file=sys.stderr)

    if args.output == 'json':
        # Strip large text for JSON output
        for p in result['content']:
            if 'text' in p and len(p['text']) > 5000:
                p['text'] = p['text'][:5000] + f'... [截断, 原文{p["page"]}页共{len(p["text"])}字]'
        print(json.dumps(result, ensure_ascii=False, indent=2))
    elif args.output == 'pages':
        for p in result['content']:
            if p['text'].strip():
                print(f"\n{'='*60}")
                print(f"  第 {p['page']} / {result['total_pages']} 页 [{p['type']}]")
                print(f"{'='*60}\n")
                print(p['text'])
    else:  # text
        full = extract_full_text(result)
        print(full)


if __name__ == '__main__':
    main()
