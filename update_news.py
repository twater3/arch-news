#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
建築ニュース自動収集・HTML生成スクリプト
Architecture News Auto-Updater

毎日実行すると、RSSフィードから最新の建築・住宅・公共建築ニュースを収集し、
雑誌風HTMLファイルを生成します。

Usage:
    python update_news.py

GitHub Actions:
    .github/workflows/update-news.yml
"""

import urllib.request
import urllib.error
import xml.etree.ElementTree as ET
import datetime
import re
import html
import os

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

# ============================================================
# RSS FETCH & PARSE
# ============================================================

def fetch_rss(url, timeout=30):
    try:
        req = urllib.request.Request(
            url,
            headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"}
        )
        with urllib.request.urlopen(req, timeout=timeout) as response:
            content_type = response.headers.get("Content-Type", "")
            enc = "utf-8"
            if "charset=" in content_type:
                enc = content_type.split("charset=")[1].split(";")[0].strip()
            try:
                return response.read().decode(enc, errors="replace")
            except:
                return response.read().decode("utf-8", errors="replace")
    except Exception as e:
        print("[ERROR] Failed to fetch {}: {}".format(url, e))
        return None


def parse_rss(xml_text):
    if not xml_text:
        return []
    items = []
    try:
        root = ET.fromstring(xml_text.encode("utf-8"))
        for item_elem in root.iter("item"):
            title = ""
            link = ""
            desc = ""
            date_str = ""
            for child in item_elem:
                tag = child.tag.split("}")[-1] if "}" in child.tag else child.tag
                if tag == "title":
                    title = child.text or ""
                elif tag == "link":
                    link = child.text or ""
                elif tag in ("description", "summary"):
                    desc = child.text or ""
                elif tag in ("date", "pubDate", "published"):
                    date_str = child.text or ""
            if title and link:
                items.append({
                    "title": title.strip(),
                    "link": link.strip(),
                    "description": desc.strip(),
                    "date": date_str.strip(),
                })
    except Exception as e:
        print("[ERROR] XML parse error: {}".format(e))
        items = fallback_parse(xml_text)
    return items


def fallback_parse(xml_text):
    items = []
    item_pattern = re.compile(r"<item[^>]*>(.*?)</item>", re.DOTALL)
    for match in item_pattern.finditer(xml_text):
        block = match.group(1)
        title = re.search(r"<title[^>]*>(.*?)</title>", block, re.DOTALL)
        link = re.search(r"<link[^>]*>(.*?)</link>", block, re.DOTALL)
        desc = re.search(r"<description[^>]*>(.*?)</description>", block, re.DOTALL)
        date = re.search(r"<(?:pubDate|date)[^>]*>(.*?)</(?:pubDate|date)>", block, re.DOTALL)
        if title and link:
            items.append({
                "title": clean_xml_text(title.group(1)),
                "link": clean_xml_text(link.group(1)),
                "description": clean_xml_text(desc.group(1)) if desc else "",
                "date": clean_xml_text(date.group(1)) if date else "",
            })
    return items


def clean_xml_text(text):
    if not text:
        return ""
    text = text.strip()
    if text.startswith("<![CDATA[") and text.endswith("]]>"):
        text = text[9:-3]
    text = html.unescape(text)
    text = re.sub(r"<[^>]+>", " ", text)
    return text.strip()


def filter_news_items(items):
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
    if not date_str:
        return ""
    m = re.search(r"(\d{4})-(\d{2})-(\d{2})", date_str)
    if m:
        return "{}.{}.{}".format(m.group(1), m.group(2), m.group(3))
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

    for category, feeds in RSS_FEEDS.items():
        print("\n【{}】".format(category.upper()))
        for feed in feeds:
            print("  Fetching: {} ... ".format(feed['name']), end="", flush=True)
            xml = fetch_rss(feed["url"])
            if xml:
                items = parse_rss(xml)
                print("{} items".format(len(items)))
                filtered = filter_news_items(items)
                print("    -> Filtered: {} items".format(len(filtered)))
                all_news[category].extend(filtered)
            else:
                print("FAILED")

    for cat in all_news:
        seen = set()
        unique = []
        for item in all_news[cat]:
            if item["link"] not in seen:
                seen.add(item["link"])
                unique.append(item)
        all_news[cat] = unique[:MAX_ITEMS_PER_CATEGORY]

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
