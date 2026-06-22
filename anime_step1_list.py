import asyncio
from playwright.async_api import async_playwright
import pandas as pd
import random

class BiliSpider:
    def __init__(self):
        self.scraped_ids = set()
        self.all_data = []

    async def intercept_anime(self, response):
        """拦截动画 (番剧) 数据包"""
        if "api.bilibili.com/pgc/season/index/result" in response.url and response.status == 200:
            try:
                json_data = await response.json()
                items = json_data.get("data", {}).get("list", [])
                
                for item in items:
                    sid = item.get("season_id")
                    if sid and sid not in self.scraped_ids:
                        self.scraped_ids.add(sid)
                        self.all_data.append({
                            "类型": "动画",
                            "名称": item.get("title", ""),
                            "评分": item.get("score", "暂无"),
                            "播放量": item.get("order", ""),
                            "封面图片": item.get("cover", ""), # ✅ 修复：补充封面图片链接
                            "简述标签": item.get("index_show", ""), # ✅ 补充：列表页能拿到的简短描述
                            "ID": sid
                        })
                print(f"✅ 成功提取新数据，当前总计: {len(self.all_data)} 条")
            except Exception as e:
                pass

    async def run_anime_spider(self, page):
        """动画爬取逻辑：智能点击翻页"""
        print("🎬 正在使用 [翻页模式] 抓取动画数据...")
        page.on("response", self.intercept_anime)
        
        await page.goto("https://www.bilibili.com/anime/index/")
        await page.wait_for_timeout(5000)

        page_num = 1
        while True:
            print(f"正在处理第 {page_num} 页...")
            
            # 随机下滑到底部，确保页面加载完整
            await page.evaluate("window.scrollTo(0, document.body.scrollHeight)")
            await page.wait_for_timeout(random.randint(2000, 3500))

            try:
                # 🛡️ 突破点1：关闭可能的登录弹窗遮挡
                await page.keyboard.press("Escape")
                
                # 尝试用 JS 关掉常见的 B 站登录弹窗
                await page.evaluate("""
                    let closeBtn = document.querySelector('.bili-mini-close-icon');
                    if(closeBtn) closeBtn.click();
                """)
                await page.wait_for_timeout(500)

                # 🛡️ 突破点2：更暴力的下一页定位器
                next_btn = page.locator('text="下一页"').first
                
                if await next_btn.is_visible():
                    # 判断按钮是否被禁用 (到达最后一页)
                    class_attr = await next_btn.get_attribute("class")
                    if class_attr and ("disabled" in class_attr or "off" in class_attr):
                        print("🛑 '下一页'按钮已不可点击，动画抓取结束。")
                        break
                    
                    # force=True 强制点击，无视遮挡物
                    await next_btn.click(force=True)
                    page_num += 1
                    
                    # 每翻 10 页自动保存一次，防止意外崩溃
                    if page_num % 10 == 0:
                        pd.DataFrame(self.all_data).to_csv("bilibili_anime_auto_save.csv", index=False, encoding='utf-8-sig')
                        print("💾 阶段性自动存档完成。")
                        
                else:
                    print("⚠️ 页面上没有找到'下一页'按钮，抓取结束。")
                    break
            except Exception as e:
                print(f"翻页时发生未知错误: {e}")
                break

    async def start(self):
        """启动爬虫"""
        async with async_playwright() as p:
            browser = await p.chromium.launch(headless=False, args=['--disable-blink-features=AutomationControlled'])
            context = await browser.new_context(viewport={'width': 1920, 'height': 1080})
            page = await context.new_page()

            await self.run_anime_spider(page)
            filename = "bilibili_anime_full.csv"

            await browser.close()
            
            if self.all_data:
                df = pd.DataFrame(self.all_data)
                df.to_csv(filename, index=False, encoding='utf-8-sig')
                print(f"\n🎉 抓取任务圆满结束！共获取 {len(df)} 条数据，已保存至 {filename}")
            else:
                print("\n⚠️ 未能获取到数据。")

if __name__ == "__main__":
    spider = BiliSpider()
    asyncio.run(spider.start())