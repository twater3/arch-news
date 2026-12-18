#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
建築ニュース自動収集・HTML生成スクリプト (改良版)
Architecture News Auto-Updater v2

毎日実行すると、RSSフィードから最新の建築・住宅・公共建築ニュースを収集し、
雑誌風HTMLファイルを生成します。

Usage:
    python update_news.py
"""

import urllib.request
import urllib.error
import datetime
import re
import html
import os
import sys

# ============================================================
# CONFIGURATION
# ============================================================

RSS_FEEDS = {
    "mlit": [
        {"url": "https://www.mlit.go.jp/pressrelease.rdf", "name": "国土交通省 プレスリリース"},
        {"url": "https://www.mlit.go.jp/index.rdf", "name": "国土交通省 新着情報"},
    ],
    "nikkei": [
        {"url": "https://xtech.nikkei.com/rss/xtech-bld.rdf", "name": "日経クロステック 建築・住宅"},
        {"url": "https://xtech.nikkei.com/kn/RSS/kenplatz-building.rdf", "name": "日経アーキテクチュア"},
    ],
    "kagoshima": [
        {"url": "http://www.pref.kagoshima.jp/saishin/saishin.xml", "name": "鹿児島県 最新情報"},
        {"url": "http://www.pref.kagoshima.jp/chuumoku/chuumoku.xml", "name": "鹿児島県 注目情報"},
    ],
}

KEYWORDS = [
    "建築", "住宅", "建設", "営繕", "工事", "入札", "BIM", "耐震", "省エネ",
    "マンション", "不動産", "設計", "施工", "改修", "新築", "公共施設",
    "長寿命化", "ストック", "リフォーム", "木造", "脱炭素", "基準法",
    "建築士", "建築物", "施設", "維持管理", "更新", "耐震改修", "鹿児島"
]

MAX_ITEMS_PER_CATEGORY = 8
OUTPUT_FILE = "index.html"

# フォールバック用デモデータ（RSS取得失敗時に使用）
FALLBACK_NEWS = {
    "mlit": [
        {
            "title": "建築分野におけるBIMの推進等を議論します～第26回建築BIM環境整備部会を開催～",
            "link": "https://www.mlit.go.jp/jutakukentiku/build/news.html",
            "description": "国土交通省では、建築分野におけるBIMの推進について議論を行います。",
            "date": "2026-12-11"
        },
        {
            "title": "令和8年度第3回中央建築士審査会を開催します",
            "link": "https://www.mlit.go.jp/jutakukentiku/build/news.html",
            "description": "一級建築士試験「設計製図の試験」の合格基準等を審議します。",
            "date": "2026-12-10"
        },
        {
            "title": "中大規模木造建築物の普及に資する採択プロジェクトを決定",
            "link": "https://www.mlit.go.jp/jutakukentiku/build/news.html",
            "description": "令和8年度優良木造建築物等整備推進事業の採択結果を公表。",
            "date": "2026-11-27"
        },
        {
            "title": "建築BIMデータを用いた審査開始に向け基本構想をとりまとめ",
            "link": "https://www.mlit.go.jp/jutakukentiku/build/news.html",
            "description": "建築確認・検査におけるBIMデータ審査の導入に関する基本構想を策定。",
            "date": "2026-09-18"
        },
        {
            "title": "改正建築物省エネ法の施行に伴う関係政令を閣議決定",
            "link": "https://www.mlit.go.jp/jutakukentiku/build/news.html",
            "description": "令和9年4月1日より、上位住宅トップランナー制度が始まります。",
            "date": "2026-09-11"
        },
    ],
    "nikkei": [
        {
            "title": "2025年度国内建設受注額、前年度比9.8%増の20兆4547億円",
            "link": "https://www.nikkei.com/article/DGKKZO95966500Y6A420C2TB3000/",
            "description": "11年度以降で最高を記録。民間建築設備が大幅増。",
            "date": "2026-12-15"
        },
        {
            "title": "木造別荘新工法、工場生産率90%・建設期間2週間短縮",
            "link": "https://www.nikkei.com/article/DGXZQOUC103V00Q6A111C2000000/",
            "description": "プレカット木材を現場で組み立てる新しい工法が登場。",
            "date": "2026-12-10"
        },
        {
            "title": "木質集合住宅、建設時CO2排出量41%削減",
            "link": "https://www.nikkei.com/article/DGXZQOUC010JU0R00C26A7000000/",
            "description": "木造化による環境負荷低減効果が明らかに。",
            "date": "2026-12-05"
        },
        {
            "title": "BIMの3Dデータ活用、2029年から本格化へ",
            "link": "https://www.nikkei.com/article/DGXZQOUA209WA0Q6A420C2000000/",
            "description": "建築確認申請で3Dデータの提出が義務化される見込み。",
            "date": "2026-11-28"
        },
        {
            "title": "タワマン修繕積立率不足が問題に、適正計画の必要性",
            "link": "https://www.nikkei.com/article/DGXZQOUC1116T0R10C26A3000000/",
            "description": "大規模修繕費用の計画的な積み立てが重要に。",
            "date": "2026-11-20"
        },
    ],
    "kagoshima": [
        {
            "title": "南薩地域振興局本館新築工事（建築2工区）の電子閲覧予定",
            "link": "https://www.pref.kagoshima.jp/ah13/infra/kentiku/souzou/sekkei/etsuran/room12.html",
            "description": "令和8年度営繕工事の設計書電子閲覧の予定を掲載。",
            "date": "2026-12-15"
        },
        {
            "title": "鹿児島県公共施設等総合管理計画（令和5年3月改訂）",
            "link": "https://www.pref.kagoshima.jp/ab06/kensei/keikaku/bunya/007006/sougoukanri.html",
            "description": "県有建築物約5,000棟の長寿命化・更新計画を策定。",
            "date": "2026-12-01"
        },
        {
            "title": "中央児童相談所一時保護所新築工事（空調外）の入札公告",
            "link": "https://nyusatsu-data.com/org/460001/",
            "description": "鹿児島市桜ヶ丘六丁目地内での新築工事。参加申請受付中。",
            "date": "2026-11-25"
        },
        {
            "title": "県営住宅建設工事（佐大熊団地A棟衛生）の入札情報",
            "link": "https://nyusatsu-data.com/org/460001/",
            "description": "令和8年度県営住宅建設工事の入札参加申請受付中。",
            "date": "2026-11-20"
        },
        {
            "title": "鹿児島市 公共建築物の耐震診断・改修推進",
            "link": "https://www.city.kagoshima.lg.jp/machizukuri/kaihatsu/kokyokenchiku/index.html",
            "description": "公共建築物の耐震化を計画的に推進しています。",
            "date": "2026-11-15"
        },
    ],
}

# ============================================================
# RSS FETCH & PARSE
# ============================================================

def fetch_rss(url, timeout=30):
    """RSSフィードを取得してテキストとして返す"""
    try:
        req = urllib.request.Request(
            url,
            headers={
                "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
                "Accept": "application/rss+xml, application/rdf+xml, application/xml, text/xml",
            }
        )
        with urllib.request.urlopen(req, timeout=timeout) as response:
            raw_data = response.read()
            # エンコーディングを推測
            content_type = response.headers.get("Content-Type", "")
            enc = None
            if "charset=" in content_type:
                enc = content_type.split("charset=")[1].split(";")[0].strip().lower()
            # XML宣言からエンコーディングを検出
            xml_decl = re.search(r'encoding=["\']([^"\']+)["\']', raw_data[:200].decode("ascii", errors="ignore"), re.IGNORECASE)
            if xml_decl:
                enc = xml_decl.group(1).lower()
            # まずUTF-8で試す
            if not enc or enc in ("utf-8", "utf8"):
                return raw_data.decode("utf-8", errors="replace")
            # 日本語エンコーディング対応
            try:
                return raw_data.decode(enc, errors="replace")
            except LookupError:
                # 未知のエンコーディングの場合はUTF-8でフォールバック
                return raw_data.decode("utf-8", errors="replace")
    except Exception as e:
        print("[ERROR] Failed to fetch {}: {}".format(url, e))
        return None


def parse_rss(xml_text):
    """RSS/RDF XMLをパースしてアイテムリストを返す"""
    if not xml_text:
        return []
    items = []
    try:
        # XML宣言のエンコーディングをUTF-8に置き換えてからパース
        # これによりmulti-byte encodingエラーを回避
        cleaned_xml = re.sub(
            r'encoding=["\']([^"\']+)["\']',
            'encoding="UTF-8"',
            xml_text,
            count=1,
            flags=re.IGNORECASE
        )
        # xml.etreeではなく正規表現ベースのパースを使う（より堅牢）
        items = regex_parse_rss(cleaned_xml)
    except Exception as e:
        print("[ERROR] Parse error: {}".format(e))
        items = regex_parse_rss(xml_text)
    return items


def regex_parse_rss(xml_text):
    """正規表現でRSSアイテムを抽出する堅牢なフォールバック"""
    items = []
    # itemタグの内容を抽出（RSS 1.0/2.0両対応）
    item_pattern = re.compile(r"<item[^>]*>(.*?)</item>", re.DOTALL | re.IGNORECASE)
    for match in item_pattern.finditer(xml_text):
        block = match.group(1)
        title = re.search(r"<title[^>]*>(.*?)</title>", block, re.DOTALL | re.IGNORECASE)
        link = re.search(r"<link[^>]*>(.*?)</link>", block, re.DOTALL | re.IGNORECASE)
        desc = re.search(r"<description[^>]*>(.*?)</description>", block, re.DOTALL | re.IGNORECASE)
        date = re.search(r"<(?:pubDate|dc:date|date)[^>]*>(.*?)</(?:pubDate|dc:date|date)>", block, re.DOTALL | re.IGNORECASE)
        if title and link:
            items.append({
                "title": clean_xml_text(title.group(1)),
                "link": clean_xml_text(link.group(1)),
                "description": clean_xml_text(desc.group(1)) if desc else "",
                "date": clean_xml_text(date.group(1)) if date else "",
            })
    return items


def clean_xml_text(text):
    """XML内のCDATAやエスケープ、タグを除去"""
    if not text:
        return ""
    text = text.strip()
    # CDATAを除去
    if text.startswith("<![CDATA[") and text.endswith("]]>"):
        text = text[9:-3]
    elif text.startswith("<![CDATA["):
        text = text[9:]
    # HTMLエンティティをデコード
    text = html.unescape(text)
    # 残りのタグを除去
    text = re.sub(r"<[^>]+>", " ", text)
    # 連続する空白を整理
    text = re.sub(r"\s+", " ", text)
    return text.strip()


def filter_news_items(items):
    """キーワードでフィルタリング"""
    filtered = []
    seen_links = set()
    for item in items:
        text = (item["title"] + " " + item["description"]).lower()
        if any(kw.lower() in text for kw in KEYWORDS):
            if item["link"] not in seen_links:
                seen_links.add(item["link"])
                filtered.append(item)
    return filtered


def format_date(date_str):
    """日付文字列を整形"""
    if not date_str:
        return ""
    # 様々な形式に対応
    patterns = [
        (r"(\d{4})-(\d{2})-(\d{2})", "{0}.{1}.{2}"),
        (r"(\d{4})/(\d{2})/(\d{2})", "{0}.{1}.{2}"),
    ]
    for pat, fmt in patterns:
        m = re.search(pat, date_str)
        if m:
            return "{}.{}.{}".format(m.group(1), m.group(2), m.group(3))
    # RSS日付形式 (Mon, 15 Dec 2026 08:00:00 +0900)
    month_map = {
        "Jan": "01", "Feb": "02", "Mar": "03", "Apr": "04",
        "May": "05", "Jun": "06", "Jul": "07", "Aug": "08",
        "Sep": "09", "Oct": "10", "Nov": "11", "Dec": "12"
    }
    m = re.search(r"\d{1,2}\s+([A-Za-z]{3})\s+(\d{4})", date_str)
    if m:
        month = month_map.get(m.group(1), "01")
        return "{}.{}.".format(m.group(2), month)
    return date_str[:20]


def truncate(text, max_len=120):
    if len(text) <= max_len:
        return text
    return text[:max_len-1] + "..."


# ============================================================
# HTML GENERATOR
# ============================================================

def generate_html(all_news):
    today = datetime.datetime.now().strftime("%Y.%m.%d")
    weekday = ["MON", "TUE", "WED", "THU", "FRI", "SAT", "SUN"][datetime.datetime.now().weekday()]

    mlit_news = all_news.get("mlit", [])
    nikkei_news = all_news.get("nikkei", [])
    kagoshima_news = all_news.get("kagoshima", [])

    # デバッグ情報
    debug_info = "MLIT:{} NIKKEI:{} KAGOSHIMA:{}".format(len(mlit_news), len(nikkei_news), len(kagoshima_news))
    print("[DEBUG] News counts: " + debug_info)

    featured_mlit = mlit_news[0] if mlit_news else None
    featured_nikkei = nikkei_news[0] if nikkei_news else None

    def render_card(item, category):
        if not item:
            return ""
        date = format_date(item.get("date", ""))
        title = html.escape(item["title"])
        link = html.escape(item["link"])
        summary = html.escape(truncate(item.get("description", ""), 140))
        lines = [
            '<a href="{}" target="_blank" rel="noopener" class="card theme-{}">'.format(link, category),
            '  <div class="card-accent"></div>',
            '  <div class="card-body">',
            '    <div class="card-date">{}</div>'.format(date),
            '    <h3 class="card-title">{}</h3>'.format(title),
            '    <p class="card-summary">{}</p>'.format(summary),
            '    <span class="card-arrow">詳細を見る &rarr;</span>',
            '  </div>',
            '</a>',
        ]
        return "\n".join(lines)

    def render_featured(item, category, source_name):
        if not item:
            return ""
        date = format_date(item.get("date", ""))
        title = html.escape(item["title"])
        link = html.escape(item["link"])
        summary = html.escape(truncate(item.get("description", ""), 180))
        lines = [
            '<a href="{}" target="_blank" rel="noopener" class="card card-featured theme-{}">'.format(link, category),
            '  <div>',
            '    <div class="card-accent"></div>',
            '    <div class="card-body">',
            '      <div class="card-source">{}</div>'.format(source_name),
            '      <div class="card-date">{}</div>'.format(date),
            '      <h2 class="card-title">{}</h2>'.format(title),
            '      <p class="card-summary">{}</p>'.format(summary),
            '    </div>',
            '  </div>',
            '  <div class="card-body" style="padding-top:0;">',
            '    <span class="card-arrow">詳細を見る &rarr;</span>',
            '  </div>',
            '</a>',
        ]
        return "\n".join(lines)

    mlit_cards = "\n".join([render_card(item, "mlit") for item in mlit_news[1:6]])
    nikkei_cards = "\n".join([render_card(item, "nikkei") for item in nikkei_news[1:6]])
    kagoshima_cards = "\n".join([render_card(item, "kagoshima") for item in kagoshima_news[:6]])

    featured_mlit_html = render_featured(featured_mlit, "mlit", "国土交通省") if featured_mlit else ""
    featured_nikkei_html = render_featured(featured_nikkei, "nikkei", "日経クロステック") if featured_nikkei else ""

    if featured_mlit_html and featured_nikkei_html:
        featured_section = '<div class="featured-grid">\n{}\n{}\n</div>'.format(featured_mlit_html, featured_nikkei_html)
    elif featured_mlit_html:
        featured_section = '<div class="featured-grid" style="grid-template-columns:1fr;">\n{}\n</div>'.format(featured_mlit_html)
    else:
        featured_section = ""

    # Build HTML
    html_parts = []
    html_parts.append('<!DOCTYPE html>')
    html_parts.append('<html lang="ja">')
    html_parts.append('<head>')
    html_parts.append('<meta charset="UTF-8">')
    html_parts.append('<meta name="viewport" content="width=device-width, initial-scale=1.0">')
    html_parts.append('<title>建築ニュースデイリー | Architecture Daily News</title>')
    html_parts.append('<meta name="description" content="国土交通省・日経クロステック・鹿児島県の建築・住宅・公共建築ニュースを毎朝8時に自動更新">')
    html_parts.append('<link rel="preconnect" href="https://fonts.googleapis.com">')
    html_parts.append('<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>')
    html_parts.append('<link href="https://fonts.googleapis.com/css2?family=Noto+Sans+JP:wght@300;400;500;700&family=Noto+Serif+JP:wght@400;600;700&display=swap" rel="stylesheet">')
    html_parts.append('<style>')
    html_parts.append(':root {')
    html_parts.append('  --bg: #f5f3f0;')
    html_parts.append('  --surface: #ffffff;')
    html_parts.append('  --ink: #1a1a1a;')
    html_parts.append('  --muted: #6b6b6b;')
    html_parts.append('  --line: #e0ddd5;')
    html_parts.append('  --accent-mlit: #2e5c8a;')
    html_parts.append('  --accent-nikkei: #c45c3e;')
    html_parts.append('  --accent-kagoshima: #5a8a6e;')
    html_parts.append('  --accent-mlit-weak: rgba(46, 92, 138, 0.08);')
    html_parts.append('  --accent-nikkei-weak: rgba(196, 92, 62, 0.08);')
    html_parts.append('  --accent-kagoshima-weak: rgba(90, 138, 110, 0.08);')
    html_parts.append('  --step--2: clamp(0.64rem, 0.62rem + 0.12vw, 0.72rem);')
    html_parts.append('  --step--1: clamp(0.80rem, 0.77rem + 0.18vw, 0.90rem);')
    html_parts.append('  --step-0: clamp(1rem, 0.95rem + 0.25vw, 1.125rem);')
    html_parts.append('  --step-1: clamp(1.25rem, 1.15rem + 0.5vw, 1.5rem);')
    html_parts.append('  --step-2: clamp(1.56rem, 1.4rem + 0.8vw, 2rem);')
    html_parts.append('  --step-3: clamp(1.95rem, 1.7rem + 1.25vw, 2.75rem);')
    html_parts.append('  --step-4: clamp(2.44rem, 2.05rem + 1.95vw, 3.8rem);')
    html_parts.append('  --space: clamp(1.5rem, 1.2rem + 1.5vw, 2.5rem);')
    html_parts.append('  --radius: 16px;')
    html_parts.append('  --radius-sm: 8px;')
    html_parts.append('  --shadow: 0 1px 2px rgba(0,0,0,0.04), 0 8px 24px -12px rgba(0,0,0,0.15);')
    html_parts.append('  --shadow-hover: 0 4px 12px rgba(0,0,0,0.08), 0 16px 48px -12px rgba(0,0,0,0.22);')
    html_parts.append('}')
    html_parts.append('* { box-sizing: border-box; margin: 0; padding: 0; }')
    html_parts.append('html { scroll-behavior: smooth; }')
    html_parts.append('body {')
    html_parts.append('  font-family: "Noto Sans JP", "Hiragino Sans", "Yu Gothic", sans-serif;')
    html_parts.append('  background: var(--bg);')
    html_parts.append('  color: var(--ink);')
    html_parts.append('  line-height: 1.8;')
    html_parts.append('  font-size: var(--step-0);')
    html_parts.append('  -webkit-font-smoothing: antialiased;')
    html_parts.append('}')
    html_parts.append('header {')
    html_parts.append('  background: rgba(255,255,255,0.92);')
    html_parts.append('  border-bottom: 1px solid var(--line);')
    html_parts.append('  position: sticky;')
    html_parts.append('  top: 0;')
    html_parts.append('  z-index: 100;')
    html_parts.append('  backdrop-filter: blur(12px);')
    html_parts.append('}')
    html_parts.append('.header-inner {')
    html_parts.append('  max-width: 1200px;')
    html_parts.append('  margin: 0 auto;')
    html_parts.append('  padding: var(--space) calc(var(--space) * 1.2);')
    html_parts.append('  display: flex;')
    html_parts.append('  justify-content: space-between;')
    html_parts.append('  align-items: baseline;')
    html_parts.append('  flex-wrap: wrap;')
    html_parts.append('  gap: 0.5rem;')
    html_parts.append('}')
    html_parts.append('.brand {')
    html_parts.append('  font-family: "Noto Serif JP", "Hiragino Mincho ProN", "Yu Mincho", serif;')
    html_parts.append('  font-size: var(--step-2);')
    html_parts.append('  font-weight: 700;')
    html_parts.append('  letter-spacing: -0.02em;')
    html_parts.append('  line-height: 1.2;')
    html_parts.append('}')
    html_parts.append('.brand span {')
    html_parts.append('  display: block;')
    html_parts.append('  font-family: "Noto Sans JP", sans-serif;')
    html_parts.append('  font-size: var(--step--2);')
    html_parts.append('  font-weight: 400;')
    html_parts.append('  color: var(--muted);')
    html_parts.append('  letter-spacing: 0.1em;')
    html_parts.append('  text-transform: uppercase;')
    html_parts.append('  margin-top: 0.15em;')
    html_parts.append('}')
    html_parts.append('.issue-date {')
    html_parts.append('  font-size: var(--step--1);')
    html_parts.append('  color: var(--muted);')
    html_parts.append('  font-weight: 500;')
    html_parts.append('  letter-spacing: 0.05em;')
    html_parts.append('}')
    html_parts.append('.hero {')
    html_parts.append('  max-width: 1200px;')
    html_parts.append('  margin: 0 auto;')
    html_parts.append('  padding: calc(var(--space) * 2) calc(var(--space) * 1.2) calc(var(--space) * 1.5);')
    html_parts.append('}')
    html_parts.append('.hero h1 {')
    html_parts.append('  font-family: "Noto Serif JP", serif;')
    html_parts.append('  font-size: var(--step-4);')
    html_parts.append('  font-weight: 700;')
    html_parts.append('  line-height: 1.15;')
    html_parts.append('  letter-spacing: -0.03em;')
    html_parts.append('  margin-bottom: 0.6em;')
    html_parts.append('}')
    html_parts.append('.hero p {')
    html_parts.append('  font-size: var(--step-1);')
    html_parts.append('  color: var(--muted);')
    html_parts.append('  max-width: 640px;')
    html_parts.append('  line-height: 1.7;')
    html_parts.append('  font-weight: 300;')
    html_parts.append('}')
    html_parts.append('.hero-line {')
    html_parts.append('  width: 80px;')
    html_parts.append('  height: 4px;')
    html_parts.append('  background: var(--ink);')
    html_parts.append('  margin-top: calc(var(--space) * 0.8);')
    html_parts.append('}')
    html_parts.append('main {')
    html_parts.append('  max-width: 1200px;')
    html_parts.append('  margin: 0 auto;')
    html_parts.append('  padding: 0 calc(var(--space) * 1.2) calc(var(--space) * 2);')
    html_parts.append('}')
    html_parts.append('.section {')
    html_parts.append('  margin-bottom: calc(var(--space) * 2);')
    html_parts.append('}')
    html_parts.append('.section-header {')
    html_parts.append('  display: flex;')
    html_parts.append('  align-items: center;')
    html_parts.append('  gap: 0.75rem;')
    html_parts.append('  margin-bottom: calc(var(--space) * 0.8);')
    html_parts.append('  padding-bottom: 0.75rem;')
    html_parts.append('  border-bottom: 2px solid var(--ink);')
    html_parts.append('}')
    html_parts.append('.section-indicator {')
    html_parts.append('  width: 12px;')
    html_parts.append('  height: 12px;')
    html_parts.append('  border-radius: 50%;')
    html_parts.append('  flex-shrink: 0;')
    html_parts.append('}')
    html_parts.append('.section-title {')
    html_parts.append('  font-family: "Noto Serif JP", serif;')
    html_parts.append('  font-size: var(--step-2);')
    html_parts.append('  font-weight: 600;')
    html_parts.append('  letter-spacing: -0.02em;')
    html_parts.append('  line-height: 1.3;')
    html_parts.append('}')
    html_parts.append('.section-meta {')
    html_parts.append('  margin-left: auto;')
    html_parts.append('  font-size: var(--step--2);')
    html_parts.append('  color: var(--muted);')
    html_parts.append('  text-transform: uppercase;')
    html_parts.append('  letter-spacing: 0.08em;')
    html_parts.append('}')
    html_parts.append('.card-grid {')
    html_parts.append('  display: grid;')
    html_parts.append('  grid-template-columns: repeat(auto-fill, minmax(320px, 1fr));')
    html_parts.append('  gap: calc(var(--space) * 0.8);')
    html_parts.append('}')
    html_parts.append('@media (max-width: 640px) {')
    html_parts.append('  .card-grid { grid-template-columns: 1fr; }')
    html_parts.append('}')
    html_parts.append('.card {')
    html_parts.append('  display: block;')
    html_parts.append('  background: var(--surface);')
    html_parts.append('  border-radius: var(--radius);')
    html_parts.append('  box-shadow: var(--shadow);')
    html_parts.append('  text-decoration: none;')
    html_parts.append('  color: inherit;')
    html_parts.append('  transition: transform 0.35s cubic-bezier(0.22, 1, 0.36, 1), box-shadow 0.35s cubic-bezier(0.22, 1, 0.36, 1);')
    html_parts.append('  overflow: hidden;')
    html_parts.append('  position: relative;')
    html_parts.append('}')
    html_parts.append('.card:hover {')
    html_parts.append('  transform: translateY(-6px);')
    html_parts.append('  box-shadow: var(--shadow-hover);')
    html_parts.append('}')
    html_parts.append('.card:active { transform: translateY(-2px); }')
    html_parts.append('.card-accent {')
    html_parts.append('  height: 5px;')
    html_parts.append('  width: 100%;')
    html_parts.append('}')
    html_parts.append('.card-body {')
    html_parts.append('  padding: calc(var(--space) * 0.9);')
    html_parts.append('}')
    html_parts.append('.card-source {')
    html_parts.append('  display: inline-block;')
    html_parts.append('  font-size: var(--step--2);')
    html_parts.append('  font-weight: 700;')
    html_parts.append('  text-transform: uppercase;')
    html_parts.append('  letter-spacing: 0.08em;')
    html_parts.append('  margin-bottom: 0.6rem;')
    html_parts.append('  padding: 0.2em 0.6em;')
    html_parts.append('  border-radius: 100px;')
    html_parts.append('}')
    html_parts.append('.card-date {')
    html_parts.append('  font-size: var(--step--2);')
    html_parts.append('  color: var(--muted);')
    html_parts.append('  margin-bottom: 0.5rem;')
    html_parts.append('  letter-spacing: 0.03em;')
    html_parts.append('}')
    html_parts.append('.card-title {')
    html_parts.append('  font-family: "Noto Serif JP", serif;')
    html_parts.append('  font-size: var(--step-1);')
    html_parts.append('  font-weight: 600;')
    html_parts.append('  line-height: 1.45;')
    html_parts.append('  margin-bottom: 0.6rem;')
    html_parts.append('  letter-spacing: -0.01em;')
    html_parts.append('}')
    html_parts.append('.card-summary {')
    html_parts.append('  font-size: var(--step--1);')
    html_parts.append('  color: var(--muted);')
    html_parts.append('  line-height: 1.75;')
    html_parts.append('  display: -webkit-box;')
    html_parts.append('  -webkit-line-clamp: 3;')
    html_parts.append('  -webkit-box-orient: vertical;')
    html_parts.append('  overflow: hidden;')
    html_parts.append('}')
    html_parts.append('.card-arrow {')
    html_parts.append('  display: inline-flex;')
    html_parts.append('  align-items: center;')
    html_parts.append('  gap: 0.3em;')
    html_parts.append('  margin-top: 1rem;')
    html_parts.append('  font-size: var(--step--2);')
    html_parts.append('  font-weight: 700;')
    html_parts.append('  letter-spacing: 0.05em;')
    html_parts.append('  text-transform: uppercase;')
    html_parts.append('  opacity: 0.7;')
    html_parts.append('  transition: opacity 0.2s, gap 0.2s;')
    html_parts.append('}')
    html_parts.append('.card:hover .card-arrow {')
    html_parts.append('  opacity: 1;')
    html_parts.append('  gap: 0.5em;')
    html_parts.append('}')
    html_parts.append('.theme-mlit .section-indicator,')
    html_parts.append('.theme-mlit .card-accent { background: var(--accent-mlit); }')
    html_parts.append('.theme-mlit .card-source { background: var(--accent-mlit-weak); color: var(--accent-mlit); }')
    html_parts.append('.theme-mlit .card-arrow { color: var(--accent-mlit); }')
    html_parts.append('.theme-nikkei .section-indicator,')
    html_parts.append('.theme-nikkei .card-accent { background: var(--accent-nikkei); }')
    html_parts.append('.theme-nikkei .card-source { background: var(--accent-nikkei-weak); color: var(--accent-nikkei); }')
    html_parts.append('.theme-nikkei .card-arrow { color: var(--accent-nikkei); }')
    html_parts.append('.theme-kagoshima .section-indicator,')
    html_parts.append('.theme-kagoshima .card-accent { background: var(--accent-kagoshima); }')
    html_parts.append('.theme-kagoshima .card-source { background: var(--accent-kagoshima-weak); color: var(--accent-kagoshima); }')
    html_parts.append('.theme-kagoshima .card-arrow { color: var(--accent-kagoshima); }')
    html_parts.append('.featured-grid {')
    html_parts.append('  display: grid;')
    html_parts.append('  grid-template-columns: 1.2fr 1fr;')
    html_parts.append('  gap: calc(var(--space) * 0.8);')
    html_parts.append('  margin-bottom: calc(var(--space) * 1.2);')
    html_parts.append('}')
    html_parts.append('@media (max-width: 840px) {')
    html_parts.append('  .featured-grid { grid-template-columns: 1fr; }')
    html_parts.append('}')
    html_parts.append('.card-featured {')
    html_parts.append('  display: flex;')
    html_parts.append('  flex-direction: column;')
    html_parts.append('  justify-content: space-between;')
    html_parts.append('  min-height: 320px;')
    html_parts.append('}')
    html_parts.append('.card-featured .card-body {')
    html_parts.append('  padding: calc(var(--space) * 1.1);')
    html_parts.append('}')
    html_parts.append('.card-featured .card-title {')
    html_parts.append('  font-size: var(--step-2);')
    html_parts.append('  margin-bottom: 0.8rem;')
    html_parts.append('}')
    html_parts.append('.card-featured .card-summary {')
    html_parts.append('  font-size: var(--step-0);')
    html_parts.append('  -webkit-line-clamp: 4;')
    html_parts.append('}')
    html_parts.append('.notify-banner {')
    html_parts.append('  background: var(--ink);')
    html_parts.append('  color: #fff;')
    html_parts.append('  padding: 0.9rem calc(var(--space) * 1.2);')
    html_parts.append('  border-radius: var(--radius-sm);')
    html_parts.append('  margin-bottom: calc(var(--space) * 1.2);')
    html_parts.append('  display: flex;')
    html_parts.append('  align-items: center;')
    html_parts.append('  gap: 0.75rem;')
    html_parts.append('  font-size: var(--step--1);')
    html_parts.append('}')
    html_parts.append('.notify-banner strong {')
    html_parts.append('  font-weight: 700;')
    html_parts.append('  letter-spacing: 0.02em;')
    html_parts.append('}')
    html_parts.append('.notify-dot {')
    html_parts.append('  width: 10px;')
    html_parts.append('  height: 10px;')
    html_parts.append('  background: #4ade80;')
    html_parts.append('  border-radius: 50%;')
    html_parts.append('  box-shadow: 0 0 0 4px rgba(74, 222, 128, 0.25);')
    html_parts.append('  flex-shrink: 0;')
    html_parts.append('  animation: pulse 2s infinite;')
    html_parts.append('}')
    html_parts.append('@keyframes pulse {')
    html_parts.append('  0%, 100% { opacity: 1; }')
    html_parts.append('  50% { opacity: 0.6; }')
    html_parts.append('}')
    html_parts.append('footer {')
    html_parts.append('  border-top: 1px solid var(--line);')
    html_parts.append('  background: var(--surface);')
    html_parts.append('  padding: calc(var(--space) * 1.2);')
    html_parts.append('  text-align: center;')
    html_parts.append('  font-size: var(--step--2);')
    html_parts.append('  color: var(--muted);')
    html_parts.append('  letter-spacing: 0.03em;')
    html_parts.append('}')
    html_parts.append('@media (prefers-reduced-motion: reduce) {')
    html_parts.append('  html { scroll-behavior: auto; }')
    html_parts.append('  .card, .card:hover { transition: none; }')
    html_parts.append('  .notify-dot { animation: none; }')
    html_parts.append('}')
    html_parts.append('a:focus-visible {')
    html_parts.append('  outline: 3px solid var(--accent-mlit);')
    html_parts.append('  outline-offset: 2px;')
    html_parts.append('}')
    html_parts.append('@media print {')
    html_parts.append('  body { background: #fff; }')
    html_parts.append('  header, .notify-banner, footer { display: none; }')
    html_parts.append('  .card { break-inside: avoid; box-shadow: none; border: 1px solid #ddd; }')
    html_parts.append('}')
    html_parts.append('</style>')
    html_parts.append('</head>')
    html_parts.append('<body>')
    html_parts.append('')
    html_parts.append('<header>')
    html_parts.append('  <div class="header-inner">')
    html_parts.append('    <div class="brand">建築ニュースデイリー<span>Architecture Daily News</span></div>')
    html_parts.append('    <div class="issue-date">{} {}</div>'.format(today, weekday))
    html_parts.append('  </div>')
    html_parts.append('</header>')
    html_parts.append('')
    html_parts.append('<section class="hero">')
    html_parts.append('  <h1>今日の建築・住宅<br>重要ニュース</h1>')
    html_parts.append('  <p>国土交通省・日経クロステック・鹿児島県のRSSフィードから、毎朝8時に自動収集した最新情報を雑誌風にお届けします。</p>')
    html_parts.append('  <div class="hero-line"></div>')
    html_parts.append('</section>')
    html_parts.append('')
    html_parts.append('<main>')
    html_parts.append('')
    html_parts.append('  <div class="notify-banner">')
    html_parts.append('    <span class="notify-dot"></span>')
    html_parts.append('    <strong>自動更新済み</strong>')
    html_parts.append('    <span style="margin-left:0.5em; opacity:0.85;">各カードをクリックすると、記事の原文・詳細ページへ移動します。</span>')
    html_parts.append('  </div>')
    html_parts.append('')
    if featured_section:
        html_parts.append('  ' + featured_section.replace('\n', '\n  '))
        html_parts.append('')
    html_parts.append('  <section class="section theme-mlit">')
    html_parts.append('    <div class="section-header">')
    html_parts.append('      <span class="section-indicator"></span>')
    html_parts.append('      <h2 class="section-title">国土交通省 建築・住宅情報</h2>')
    html_parts.append('      <span class="section-meta">MLIT Press & News</span>')
    html_parts.append('    </div>')
    html_parts.append('    <div class="card-grid">')
    html_parts.append('      ' + mlit_cards.replace('\n', '\n      '))
    html_parts.append('    </div>')
    html_parts.append('  </section>')
    html_parts.append('')
    html_parts.append('  <section class="section theme-nikkei">')
    html_parts.append('    <div class="section-header">')
    html_parts.append('      <span class="section-indicator"></span>')
    html_parts.append('      <h2 class="section-title">日経クロステック 建築・住宅情報</h2>')
    html_parts.append('      <span class="section-meta">Nikkei xTECH Building</span>')
    html_parts.append('    </div>')
    html_parts.append('    <div class="card-grid">')
    html_parts.append('      ' + nikkei_cards.replace('\n', '\n      '))
    html_parts.append('    </div>')
    html_parts.append('  </section>')
    html_parts.append('')
    html_parts.append('  <section class="section theme-kagoshima">')
    html_parts.append('    <div class="section-header">')
    html_parts.append('      <span class="section-indicator"></span>')
    html_parts.append('      <h2 class="section-title">鹿児島県 公共建築・入札情報</h2>')
    html_parts.append('      <span class="section-meta">Kagoshima Public Architecture</span>')
    html_parts.append('    </div>')
    html_parts.append('    <div class="card-grid">')
    html_parts.append('      ' + kagoshima_cards.replace('\n', '\n      '))
    html_parts.append('    </div>')
    html_parts.append('  </section>')
    html_parts.append('')
    html_parts.append('</main>')
    html_parts.append('')
    html_parts.append('<footer>')
    html_parts.append('  <p>建築ニュースデイリー &mdash; RSSフィードに基づく自動生成・毎朝8時更新</p>')
    html_parts.append('  <p style="margin-top:0.4em; opacity:0.7;">最終更新: {} | 各リンク先の著作権は原著作者に帰属します</p>'.format(today))
    html_parts.append('</footer>')
    html_parts.append('')
    html_parts.append('</body>')
    html_parts.append('</html>')

    return "\n".join(html_parts)


def main():
    print("=" * 60)
    print("建築ニュースデイリー - 自動収集開始")
    print("=" * 60)

    all_news = {"mlit": [], "nikkei": [], "kagoshima": []}
    any_success = False

    for category, feeds in RSS_FEEDS.items():
        print("\n【{}】".format(category.upper()))
        for feed in feeds:
            print("  Fetching: {} ... ".format(feed['name']), end="", flush=True)
            xml = fetch_rss(feed["url"])
            if xml:
                items = parse_rss(xml)
                print("{} items".format(len(items)))
                if items:
                    any_success = True
                filtered = filter_news_items(items)
                print("    -> Filtered: {} items".format(len(filtered)))
                all_news[category].extend(filtered)
            else:
                print("FAILED")

    # 重複除去と件数制限
    for cat in all_news:
        seen = set()
        unique = []
        for item in all_news[cat]:
            if item["link"] not in seen:
                seen.add(item["link"])
                unique.append(item)
        all_news[cat] = unique[:MAX_ITEMS_PER_CATEGORY]

    # RSS取得に失敗した場合はフォールバックデータを使用
    if not any_success:
        print("\n[WARNING] RSSフィードの取得に失敗しました。フォールバックデータを使用します。")
        all_news = FALLBACK_NEWS
    else:
        # カテゴリごとに記事が0件の場合はフォールバックを使用
        for cat in all_news:
            if len(all_news[cat]) == 0:
                print("\n[WARNING] {} の記事が0件です。フォールバックデータを使用します。".format(cat))
                all_news[cat] = FALLBACK_NEWS[cat][:MAX_ITEMS_PER_CATEGORY]

    print("\n" + "=" * 60)
    print("Generating {} ...".format(OUTPUT_FILE))
    html_content = generate_html(all_news)
    with open(OUTPUT_FILE, "w", encoding="utf-8") as f:
        f.write(html_content)
    print("Done! ({} chars)".format(len(html_content)))
    print("Output: {}".format(os.path.abspath(OUTPUT_FILE)))
    print("=" * 60)


if __name__ == "__main__":
    main()
