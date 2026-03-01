#!/usr/bin/env python3
"""
@input:    微信公众号文章 URL (mp.weixin.qq.com)
@output:   Markdown 格式的文章内容 (stdout)，错误信息 (stderr)
@rule:     如本文件 @input 或 @output 发生变化，必须更新本注释并检查 _INDEX.md

从微信公众号文章 URL 提取正文，输出干净的 Markdown。
使用 curl 抓取 HTML（绕过微信 JS 检测），BS4 解析 DOM，html2text 转 Markdown。
"""

import subprocess
import re
import sys
import datetime


def fetch_html(url):
    """用 curl 抓取微信文章 HTML（不执行 JS，绕过反爬检测）

    单次请求同时获取 HTML 和最终 URL，检测 CAPTCHA 重定向。
    """
    result = subprocess.run(
        [
            "curl", "-s", "-L",
            "--max-time", "30",
            "-w", "\n__CURL_EFFECTIVE_URL__=%{url_effective}",
            "-H", "User-Agent: Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
                  "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
            "-H", "Accept: text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
            "-H", "Accept-Language: zh-CN,zh;q=0.9,en;q=0.8",
            "-H", "Accept-Encoding: identity",
            url,
        ],
        capture_output=True,
        text=True,
        timeout=45,
    )
    if result.returncode != 0:
        raise RuntimeError(f"curl 请求失败 (exit {result.returncode}): {result.stderr.strip()}")

    output = result.stdout
    if not output.strip():
        raise RuntimeError("curl 返回空内容，可能是网络问题或 URL 无效")

    # 从输出末尾提取最终 URL，检测 CAPTCHA 重定向
    effective_url = ""
    marker = "\n__CURL_EFFECTIVE_URL__="
    if marker in output:
        parts = output.rsplit(marker, 1)
        output = parts[0]
        effective_url = parts[1].strip()

    if "wappoc_appmsgcaptcha" in effective_url:
        raise RuntimeError(
            "微信要求验证码验证，无法自动抓取。\n"
            "建议：在浏览器中打开链接后复制文章内容，或稍后重试"
        )

    return output


def extract_metadata(html):
    """从微信页面 JS 变量中提取元数据（比 HTML 选择器更稳定）"""
    title_m = re.search(r"var msg_title = '([^']*)'", html)
    # 兼容多种 nickname 写法
    author_m = (
        re.search(r'var nickname = htmlDecode\("([^"]*)"\)', html)
        or re.search(r'var nickname = "([^"]*)"', html)
    )
    ts_m = re.search(r'var create_time = "(\d+)"', html)

    title = title_m.group(1) if title_m else None
    author = author_m.group(1) if author_m else None
    pub_date = None
    if ts_m:
        try:
            pub_date = datetime.datetime.fromtimestamp(int(ts_m.group(1))).strftime("%Y-%m-%d")
        except (ValueError, OSError):
            pass

    return title, author, pub_date


def extract_content_markdown(html):
    """用 BeautifulSoup 提取正文 DOM，html2text 转 Markdown"""
    from bs4 import BeautifulSoup
    import html2text

    soup = BeautifulSoup(html, "html.parser")

    # 检测微信「需要在微信中打开」的拦截页
    if soup.find("title") and "验证" in (soup.find("title").get_text() or ""):
        raise RuntimeError("此文章需要在微信客户端中打开，无法通过外部抓取")

    content_div = soup.find("div", id="js_content")
    if not content_div:
        # 备用：尝试 rich_media_content
        content_div = soup.find("div", class_="rich_media_content")
    if not content_div:
        # 区分「CSR 空壳页面（过期/无效 URL）」和「真正的结构变化」
        has_article_shell = soup.find("body", id="activity-detail") is not None
        if has_article_shell:
            raise RuntimeError(
                "页面已加载但未包含文章内容。可能原因：\n"
                "  1. 文章链接已过期或被删除\n"
                "  2. 文章需要在微信客户端中打开\n"
                "请确认链接是否有效，或尝试在浏览器中打开查看"
            )
        raise RuntimeError("未找到文章正文区域，页面结构无法识别")

    # 清理不需要的元素
    for tag in content_div.find_all(["script", "style", "noscript"]):
        tag.decompose()
    # 移除隐藏元素
    for tag in content_div.find_all(style=re.compile(r"display\s*:\s*none")):
        tag.decompose()

    # 配置 html2text
    converter = html2text.HTML2Text()
    converter.body_width = 0  # 不自动换行
    converter.ignore_images = False  # 保留图片链接
    converter.ignore_links = False
    converter.protect_links = True
    converter.unicode_snob = True  # 用 Unicode 字符而非 ASCII 替代
    converter.skip_internal_links = True

    markdown = converter.handle(str(content_div))

    # 清理多余空行
    markdown = re.sub(r"\n{3,}", "\n\n", markdown).strip()

    return markdown


def main():
    if len(sys.argv) < 2:
        print("用法: fetch_wechat.py <微信文章URL>", file=sys.stderr)
        sys.exit(1)

    url = sys.argv[1].strip()

    # 基本 URL 校验
    if "mp.weixin.qq.com" not in url and "weixin.qq.com" not in url:
        print(f"警告: URL 不像是微信公众号文章链接: {url}", file=sys.stderr)

    try:
        html = fetch_html(url)
        title, author, pub_date = extract_metadata(html)
        content = extract_content_markdown(html)
    except RuntimeError as e:
        print(f"错误: {e}", file=sys.stderr)
        sys.exit(1)
    except subprocess.TimeoutExpired:
        print("错误: 请求超时（45秒）", file=sys.stderr)
        sys.exit(1)

    # 输出 Markdown
    if title:
        print(f"# {title}\n")
    meta_parts = []
    if author:
        meta_parts.append(f"**作者**: {author}")
    if pub_date:
        meta_parts.append(f"**日期**: {pub_date}")
    if meta_parts:
        print(" | ".join(meta_parts))
        print()
    print("---\n")
    print(content)


if __name__ == "__main__":
    main()
