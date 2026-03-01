---
name: wechat-article-fetcher
description: Fetch WeChat Official Account articles and convert to Markdown for analysis. Use when asked to read, summarize, analyze, or translate WeChat articles (mp.weixin.qq.com URLs).
---

# WeChat Article Fetcher

Use this skill to fetch and read WeChat Official Account (微信公众号) articles.

## Usage

Fetch a WeChat article and output as Markdown:

```bash
uv run --with beautifulsoup4 --with html2text -- python3 ~/.agents/skills/wechat-article-fetcher/scripts/fetch_wechat.py "<URL>"
```

## How It Works

- Uses `curl` to fetch HTML (bypasses WeChat's JS-based bot detection)
- Extracts metadata (title, author, date) from embedded JS variables
- Parses article body with BeautifulSoup, converts to Markdown via html2text
- Preserves formatting: bold, links, lists, headings, blockquotes

## Runtime Requirements

- `curl` (pre-installed on macOS/Linux)
- `uv` (manages Python dependencies automatically, no permanent install needed)

## Known Limitations

- Some articles may require opening within the WeChat app (script will report a clear error)
- Images are preserved as Markdown links; Claude cannot view the actual images
- WeChat may strengthen anti-scraping measures in the future
