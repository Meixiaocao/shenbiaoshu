"""
检查纯文本中的编号跳号问题。
用法: python check-numbering.py <纯文本文件>
"""

import sys
import os
import re


def extract_number_lines(text):
    """从文本中找出所有看起来像编号开头行的行。"""
    patterns = [
        # (一)、(二) 或 1)、2) 或 (1)、(2)
        (r'^[\s]*[(（]\s*(\d+|[一二三四五六七八九十百千]+|[a-zA-Z])\s*[)）]', 'paren'),
        # 一、二、三、 或 1. 2. 3.
        (r'^[\s]*(\d+|[一二三四五六七八九十百千]+)\s*[、，\.．]\s*', 'dot'),
        # 1.1、1.1.1 型
        (r'^[\s]*(\d+(?:\.\d+)+)\s*', 'hierarchical'),
        # 第X章/第X节/第X条
        (r'^[\s]*第\s*(\d+|[一二三四五六七八九十百千]+)\s*(章|节|条|部分|篇)', 'chapter'),
        # 1. 2. (数字+句点+空格)
        (r'^[\s]*(\d+)\s*[\.．]\s+', 'numbered'),
    ]

    lines = text.split('\n')
    results = []

    for lineno, line in enumerate(lines, 1):
        stripped = line.strip()
        if not stripped:
            continue
        for pattern, ptype in patterns:
            m = re.match(pattern, stripped)
            if m:
                num_str = m.group(1) if m.lastindex else m.group(0)
                results.append({
                    'line': lineno,
                    'text': stripped[:120],
                    'num_str': num_str.strip(),
                    'type': ptype,
                })
                break

    return results


def chinese_to_int(s):
    """中文数字转整数，只处理常见编号用字。"""
    mapping = {
        '一': 1, '二': 2, '三': 3, '四': 4, '五': 5,
        '六': 6, '七': 7, '八': 8, '九': 9, '十': 10,
        '十一': 11, '十二': 12, '十三': 13, '十四': 14, '十五': 15,
        '十六': 16, '十七': 17, '十八': 18, '十九': 19, '二十': 20,
        '二十一': 21, '二十二': 22, '二十三': 23, '二十四': 24, '二十五': 25,
        '二十六': 26, '二十七': 27, '二十八': 28, '二十九': 29, '三十': 30,
        '零': 0, '百': 100, '千': 1000,
    }
    if s in mapping:
        return mapping[s]
    # 十X = 1X
    if s.startswith('十') and len(s) == 2:
        ones = mapping.get(s[1], 0)
        if ones:
            return 10 + ones
        return 10
    # X十 = X*10
    if s.endswith('十') and len(s) == 2:
        tens = mapping.get(s[0], 0)
        if tens:
            return tens * 10
    return None


def parse_number(num_str, ptype):
    """将编号字符串解析为可比较的层级元组。"""
    if ptype in ('hierarchical',):
        parts = num_str.split('.')
        try:
            return tuple(int(p) for p in parts)
        except ValueError:
            return None
    if ptype in ('dot', 'paren', 'numbered', 'chapter'):
        if num_str.isdigit():
            return (int(num_str),)
        val = chinese_to_int(num_str)
        if val is not None:
            return (val,)
        if re.match(r'^[a-zA-Z]$', num_str):
            return (ord(num_str.upper()) - ord('A') + 1,)
    return None


def check_gaps_in_sequence(items):
    """检查编号是否有跳号。只检查同一类型的连续项。"""
    issues = []
    parsed_items = []
    for item in items:
        parsed = parse_number(item['num_str'], item['type'])
        if parsed is not None:
            parsed_items.append((parsed, item))

    if len(parsed_items) < 2:
        return issues

    for i in range(1, len(parsed_items)):
        prev_val, prev_item = parsed_items[i - 1]
        curr_val, curr_item = parsed_items[i]

        # 只比较同级（元组长度相同）
        if len(prev_val) != len(curr_val):
            continue

        if curr_val[0] <= prev_val[0]:
            continue

        diff = curr_val[0] - prev_val[0]
        if diff > 1:
            issues.append(
                "[跳号] 第{}行→第{}行: \"{}\" → \"{}\"（跳过了{}个编号）\n  前: {}\n  后: {}".format(
                    prev_item['line'], curr_item['line'],
                    prev_item['num_str'], curr_item['num_str'],
                    diff - 1,
                    prev_item['text'], curr_item['text']
                )
            )

    return issues


def main():
    if len(sys.argv) < 2:
        print("用法: python check-numbering.py <纯文本文件>")
        sys.exit(1)

    filepath = sys.argv[1]
    if not os.path.exists(filepath):
        print("文件不存在: {}".format(filepath))
        sys.exit(1)

    with open(filepath, encoding='utf-8') as f:
        text = f.read()

    items = extract_number_lines(text)

    if not items:
        print("[check-numbering] 未检测到编号模式")
        return

    print("检测到 {} 行含编号模式\n".format(len(items)))

    issues = check_gaps_in_sequence(items)

    if not issues:
        print("未发现编号问题")
        return

    for issue in issues:
        print(issue)
        print()

    print("共发现 {} 个问题".format(len(issues)))


if __name__ == "__main__":
    main()
