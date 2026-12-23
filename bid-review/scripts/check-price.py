"""
校验报价数据一致性（启发式初筛，结果需人工复核）。
用法: python check-price.py <投标文件纯文本.txt> <审查标准清单.json> [--min-amount N]
"""

import argparse
import json
import re

MIN_LARGE_AMOUNT = 500000  # 总价候选的最小金额（元）；小项目用 --min-amount 调低
MIN_LINE_ITEMS = 15        # 开标一览表分项数达到该值才尝试汇总


def load_json(filepath):
    with open(filepath, encoding='utf-8') as f:
        return json.load(f)


def load_text(filepath):
    with open(filepath, encoding='utf-8') as f:
        return f.read()


def extract_budget_limit(standards):
    """从标准清单 meta.budget_limit 解析最高限价（元），兼容 '220万元' 与 '2200000.00' 写法。"""
    raw = str(standards.get('meta', {}).get('budget_limit', '') or '')
    m = re.search(r'([\d,]+(?:\.\d+)?)', raw)
    if not m:
        return None
    value = float(m.group(1).replace(',', ''))
    if '万' in raw:
        value *= 10000
    return int(value)


def main():
    parser = argparse.ArgumentParser(description="校验报价数据一致性（启发式）")
    parser.add_argument("text_file", help="投标文件纯文本.txt")
    parser.add_argument("standards_file", help="审查标准清单.json")
    parser.add_argument("--min-amount", type=int, default=MIN_LARGE_AMOUNT,
                        help="总价候选的最小金额（元），默认 %(default)s")
    args = parser.parse_args()

    text = load_text(args.text_file)
    standards = load_json(args.standards_file)

    budget_limit = extract_budget_limit(standards)
    if budget_limit:
        print(f"最高限价: {budget_limit:,} 元")
    else:
        print("[WARN] 无法从标准清单提取最高限价")

    issues = []

    # 1. 检查大小写金额
    m_func = re.search(r'大写[：:]\s*([^元]+元).*?小写[：:]\s*[\¥￥]?\s*([\d,]+\.?\d*)', text)
    if m_func:
        uppercase = m_func.group(1).strip()
        lowercase = float(m_func.group(2).replace(',', ''))
        print(f"报价函 - 大写: {uppercase}")
        print(f"报价函 - 小写: {lowercase:,.0f}")
        if '万' not in uppercase:
            issues.append("[WARN] 大写金额格式缺少'万'字")

    # 2. 检查总价 vs 限价
    m_price = re.findall(r'[¥￥]\s*([\d,]+\.?\d*)', text)
    if m_price:
        candidates = [float(p.replace(',', '')) for p in m_price]
        candidates = [c for c in candidates if c >= args.min_amount]
        if candidates:
            bid_total = max(candidates)
            print(f"\n检测到投标总价: {bid_total:,.0f} 元")
            if budget_limit and bid_total > budget_limit:
                issues.append(f"[FAIL] 报价 {bid_total:,.0f} 超过限价 {budget_limit:,}")
        else:
            print(f"\n[WARN] 未发现 ≥ {args.min_amount:,} 元的金额（小项目可用 --min-amount 调低）")

    # 3. 检查分项价格汇总
    m_kb = re.search(r'开标一览表', text)
    if m_kb:
        start = m_kb.start()
        kb_section = text[start:min(start + 5000, len(text))]
        item_prices = re.findall(r'(\d{3,6})\.00', kb_section)
        if len(item_prices) >= MIN_LINE_ITEMS:
            item_sum = sum(int(p) for p in item_prices)
            print(f"\n开标一览表分项价格提取: {len(item_prices)} 项, 合计 {item_sum:,}")
            big_prices = sorted([int(p) for p in item_prices], reverse=True)[:5]
            print(f"前5大金额: {big_prices}")

    # 4. 检查多处总价一致性
    total_refs = re.findall(r'(?:总价|合计|投标报价).*?(\d{3,7})\.?0?0?\s*(?:元|$)', text)
    if total_refs:
        totals = set(int(t) for t in total_refs if int(t) >= args.min_amount)
        if len(totals) > 1:
            issues.append(f"[FAIL] 多处总价不一致: {totals}")
        elif len(totals) == 1:
            print(f"\n全文总价一致: {list(totals)[0]:,} 元")

    print()
    if issues:
        for issue in issues:
            print(issue)
        print(f"\n共发现 {len(issues)} 个问题")
    else:
        print("[PASS] 报价校验通过（深度校验需人工复核）")


if __name__ == "__main__":
    main()
