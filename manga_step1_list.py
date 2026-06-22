import asyncio
from playwright.async_api import async_playwright
import pandas as pd
import random

class BiliMangaListSpider:
    def __init__(self):
        self.scraped_ids = set()
        self.all_data = []
        self.current_region = "未知"

        self.targets = [
            {"region": "国漫", "url": "https://manga.bilibili.com/classify?from=manga_homepage&styles=-1&areas=1&status=-1&prices=-1&orders=0&special=0"},
            {"region": "日漫", "url": "https://manga.bilibili.com/classify?from=manga_homepage&styles=-1&areas=2&status=-1&prices=-1&orders=0&special=0"},
            {"region": "韩漫", "url": "https://manga.bilibili.com/classify?from=manga_homepage&styles=-1&areas=6&status=-1&prices=-1&orders=0&special=0"},
            {"region": "其他", "url": "https://manga.bilibili.com/classify?from=manga_homepage&styles=-1&areas=5&status=-1&prices=-1&orders=0&special=0"}
        ]

    async def intercept_manga_list(self, response):
        """核心拦截器：增加多重字段兼容，防止漏掉数据"""
        # B漫的分类接口，有时包含 ClassPage 或类似关键字
        if "twirp/comic.v1.Comic/ClassPage" in response.url and response.status == 200:
            try:
                json_data = await response.json()
                
                # 有些接口是 data: []，有些是 data: { list: [] }，这里做兼容处理
                items = json_data.get("data", [])
                if isinstance(items, dict):
                    items = items.get("list", [])
                
                new_count = 0
                for item in items:
                    # 💥 关键修复：多重捕获 ID 字段
                    cid = item.get("comic_id") or item.get("id") or item.get("season_id")
                    
                    if cid and cid not in self.scraped_ids:
                        self.scraped_ids.add(cid)
                        
                        status_str = "已完结" if item.get("is_finish") == 1 else "连载中"
                        
                        # 兼容作者字段的各种写法
                        authors = item.get("authors") or item.get("author_name") or []
                        author_str = ", ".join(authors) if isinstance(authors, list) else str(authors)

                        self.all_data.append({
                            "类型": "漫画",
                            "名称": item.get("title", ""),
                            "地区": self.current_region,
                            "是否完结": status_str,
                            "当前共有多少话": item.get("total", 0),
                            "封面图片": item.get("vertical_cover") or item.get("cover", ""),
                            "作者": author_str,
                            "ID": cid
                        })
                        new_count += 1
                if new_count > 0:
                    print(f"✅ 成功拦截 [{self.current_region}] 新漫画 {new_count} 条，当前全站总计: {len(self.all_data)} 条")
            except Exception as e:
                pass

    async def scrape_category(self, page, target):
        self.current_region = target["region"]
        print(f"\n🚀 开始抓取分类：【{self.current_region}】...")
        
        await page.goto(target["url"])
        
        # 关掉可能遮挡鼠标的登录弹窗
        await page.wait_for_timeout(3000)
        await page.keyboard.press("Escape") 

        consecutive_no_new_data = 0
        current_region_scraped_before = len(self.all_data)

        # 暴力下滑逻辑
        max_scrolls = 200 # 为每个分类设置一个最大下拉次数，防止死循环
        for _ in range(max_scrolls):
            previous_count = len(self.all_data)
            
            # 💥 关键修复：使用物理级的鼠标滚轮和键盘下压，无视页面结构限制
            await page.mouse.wheel(0, random.randint(1200, 2000))
            await page.wait_for_timeout(300)
            await page.keyboard.press("PageDown")
            
            # 等待数据包返回
            await page.wait_for_timeout(random.randint(1500, 2500))
            
            # 检查是否有新数据进来
            if len(self.all_data) == previous_count:
                consecutive_no_new_data += 1
                if consecutive_no_new_data >= 6: 
                    print(f"🛑 【{self.current_region}】连续多次滑到底部无新数据，视作该地区抓取完毕。")
                    break
            else:
                consecutive_no_new_data = 0 
                
        print(f"✨ 【{self.current_region}】抓取结束，共收集该地区漫画 {len(self.all_data) - current_region_scraped_before} 部。")

    async def start(self):
        async with async_playwright() as p:
            browser = await p.chromium.launch(headless=False, args=['--disable-blink-features=AutomationControlled'])
            context = await browser.new_context(viewport={'width': 1920, 'height': 1080})
            page = await context.new_page()
            
            page.on("response", self.intercept_manga_list)
            
            for target in self.targets:
                await self.scrape_category(page, target)
                await page.wait_for_timeout(random.randint(3000, 5000))
                
            await browser.close()
            
            if self.all_data:
                df = pd.DataFrame(self.all_data)
                df.to_csv("bilibili_manga_full.csv", index=False, encoding='utf-8-sig')
                print(f"\n🎉 第一阶段完成！共获取全站漫画基础数据 {len(df)} 条，已保存至 bilibili_manga_full.csv")
            else:
                print("\n⚠️ 依旧未获取到数据。请检查浏览器弹出的界面是否正常显示了漫画列表。")

if __name__ == "__main__":
    spider = BiliMangaListSpider()
    asyncio.run(spider.start())