"""
百度图片爬虫 — 爬取宠物图片
使用 requests 库 + Session 保持 Cookie，下载约20张宠物图片到桌面"临时文件"文件夹

关键技巧：
1. 先用 Session 访问 image.baidu.com 获取 Cookie
2. 再请求 acjson 接口（必须带 Referer）
3. 从 JSON 中提取 thumbURL 并逐个下载
"""
import requests
import os
import time
import json
from urllib.parse import quote

# ============ 配置 ============
KEYWORD = "宠物"               # 搜索关键词
NUM_IMAGES = 20                # 目标下载张数
SAVE_DIR = r"C:\Users\24168\Desktop\临时文件"

# 基础请求头
BASE_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/124.0.0.0 Safari/537.36"
    ),
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8",
    "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
}


def init_session() -> requests.Session:
    """创建 Session 并获取百度首页 Cookie（反爬关键）"""
    session = requests.Session()
    session.headers.update(BASE_HEADERS)
    # 先访问百度图片首页，获取必要的 Cookie
    session.get("https://image.baidu.com/", timeout=15)
    return session


def extract_img_urls(data: list) -> list:
    """从 JSON data 列表中提取图片 URL"""
    img_urls = []
    for item in data:
        if not isinstance(item, dict):
            continue
        # thumbURL 是缩略图，但有些可以直接访问；middleURL 是中等尺寸
        url = (
            item.get("thumbURL")
            or item.get("middleURL")
            or item.get("hoverURL")
            or item.get("objURL", "")
        )
        if url and url.startswith("http"):
            img_urls.append(url)
    return img_urls


def download_image(session: requests.Session, url: str, save_path: str) -> bool:
    """下载单张图片，返回是否成功"""
    try:
        resp = session.get(url, timeout=12)
        if resp.status_code == 200 and len(resp.content) > 1500:
            with open(save_path, "wb") as f:
                f.write(resp.content)
            return True
    except Exception:
        pass
    return False


def main():
    os.makedirs(SAVE_DIR, exist_ok=True)
    session = init_session()

    print(f"开始爬取关键词「{KEYWORD}」的图片，目标数量: {NUM_IMAGES}\n")

    downloaded = 0
    page = 0  # 当前页码（从0开始，每页30条）

    encoded_keyword = quote(KEYWORD, encoding="gbk")  # 百度使用 GBK 编码中文关键词

    while downloaded < NUM_IMAGES and page < 6:
        pn = page * 30
        ajax_url = (
            f"https://image.baidu.com/search/acjson?"
            f"tn=resultjson_com&logid=1145141919810&ipn=rj"
            f"&ct=201326592&is=&fp=result&cl=2&lm=-1&ie=utf-8&oe=utf-8"
            f"&word={encoded_keyword}&pn={pn}&rn=30"
        )

        print(f"--- 正在请求第 {page + 1} 页 (pn={pn}) ---")
        try:
            resp = session.get(
                ajax_url,
                headers={
                    "Referer": f"https://image.baidu.com/search/index?tn=baiduimage&word={encoded_keyword}"
                },
                timeout=15,
            )
            resp.encoding = "utf-8"
        except Exception as e:
            print(f"请求页面失败: {e}")
            break

        try:
            result = json.loads(resp.text)
        except json.JSONDecodeError:
            print("JSON 解析失败，跳过本页")
            page += 1
            continue

        data_list = result.get("data", [])
        # 最后一项通常是统计信息，去掉
        img_urls = extract_img_urls(data_list)
        print(f"本页提取到 {len(img_urls)} 个图片链接")

        for i, img_url in enumerate(img_urls):
            if downloaded >= NUM_IMAGES:
                break

            # 根据 URL 后缀确定扩展名
            ext = "jpg"
            lower_url = img_url.lower()
            if ".png" in lower_url:
                ext = "png"
            elif ".gif" in lower_url:
                ext = "gif"
            elif ".webp" in lower_url:
                ext = "webp"

            filename = f"pet_{downloaded + 1:03d}.{ext}"
            filepath = os.path.join(SAVE_DIR, filename)

            print(f"  [{downloaded + 1:2d}/{NUM_IMAGES}] {img_url[:70]}...", end=" ")
            if download_image(session, img_url, filepath):
                print("✔")
                downloaded += 1
            else:
                print("✘ 跳过")

            time.sleep(0.5)  # 礼貌性延迟，避免请求过快

        page += 1
        time.sleep(1.0)  # 翻页间隔

    print(f"\n✅ 完成！共成功下载 {downloaded} 张图片，保存在: {SAVE_DIR}")


if __name__ == "__main__":
    main()
