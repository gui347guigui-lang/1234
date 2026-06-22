import asyncio
from playwright.async_api import async_playwright
import pandas as pd
import random
import os

input_file = "bilibili_manga_full.csv"
output_file = "bilibili_manga_full_detail.csv"

if not os.path.exists(input_file):
    print(f"❌ 错误：找不到基础数据文件 {input_file}，请先运行第一步脚本！")
    exit()

# 1. 读取数据
if os.path.exists(output_file):
    print("🔄 检测到历史存盘文件，准备加载并进行智能修复...")
    df = pd.read_csv(output_file)
else:
    df = pd.read_csv(input_file)

# 2. 强制规范所有文本列的数据类型，消除 Pandas 的 dtype 警告
for col in ['简介', '出版社', '作者', '名称', '是否完结', '地区']:
    if col not in df.columns:
        df[col] = ""
    df[col] = df[col].astype(str)

async def main():
    print("🚀 启动浏览器，开始进行漫画详情深度扩充与修复...")
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=False, args=['--disable-blink-features=AutomationControlled'])
        context = await browser.new_context(viewport={'width': 1920, 'height': 1080})
        page = await context.new_page()

        await page.goto("https://manga.bilibili.com/")
        await page.wait_for_timeout(3000)

        for index, row in df.iterrows():
            current_publisher = str(row.get('出版社')).strip()
            current_intro = str(row.get('简介')).strip()
            
            # 断点续传逻辑：跳过已经有简介，且出版社不是错误默认值的数据
            if pd.notna(current_intro) and current_intro != "" and current_intro != "nan" and \
               current_publisher not in ["网络/独立作者", "未知", "nan", ""]:
                continue

            comic_id = int(row['ID'])
            detail_url = f"https://manga.bilibili.com/detail/mc{comic_id}"
            future_response = asyncio.get_running_loop().create_future()

            async def handle_response(response):
                if "twirp/comic.v1.Comic/ComicDetail" in response.url and response.status == 200:
                    try:
                        json_data = await response.json()
                        if not future_response.done():
                            future_response.set_result(json_data)
                    except Exception:
                        pass

            page.on("response", handle_response)

            try:
                await page.goto(detail_url)
                json_data = await asyncio.wait_for(future_response, timeout=8.0)
                
                if json_data.get('code') == 0:
                    data = json_data.get('data', {})
                    
                    # 提取简介
                    introduction = data.get('evaluate', '') or data.get('introduction', '')
                    if not introduction:
                        introduction = data.get('classic_lines', '')
                    introduction = introduction.replace('\n', '  ').strip()
                    
                    # 提取作者/出品方 (B站混合在一起)
                    author_list = []
                    authors_data = data.get('author_name', [])
                    if not authors_data:
                         authors_data = data.get('author', [])
                    
                    if isinstance(authors_data, list):
                        if len(authors_data) > 0 and isinstance(authors_data[0], str):
                            author_list = authors_data
                        elif len(authors_data) > 0 and isinstance(authors_data[0], dict):
                            author_list = [a.get('name', '') for a in authors_data if a.get('name')]
                    
                    final_author = ", ".join(author_list) if author_list else str(row.get('作者'))

                    # B站没有独立出版社，统一规范化填入
                    publisher = "见作者列/Bilibili"
                    
                    # 安全地写入数据框 (使用 .loc 防止类型报错)
                    df.loc[index, '简介'] = introduction
                    if final_author and final_author != "nan": 
                        df.loc[index, '作者'] = final_author
                    df.loc[index, '出版社'] = publisher
                    
                    print(f"✅ 更新成功 -> 漫画: 《{row['名称']}》 | 作者/版权方: {final_author}")
                else:
                    print(f"❌ 接口返回错误 -> 《{row['名称']}》")

            except asyncio.TimeoutError:
                print(f"⚠️ 页面加载超时，跳过 -> 《{row['名称']}》")
            except Exception as e:
                print(f"🚫 访问异常 -> 《{row['名称']}》")
            finally:
                page.remove_listener("response", handle_response)

            await page.wait_for_timeout(random.randint(500, 1500))

            # 每 15 条存盘
            if (index + 1) % 15 == 0:
                df.to_csv(output_file, index=False, encoding='utf-8-sig')
                print(f"💾 阶段存档：已处理 {index + 1} 条。")

        # 最终保存
        df.to_csv(output_file, index=False, encoding='utf-8-sig')
        print(f"\n🎉 详情补全与修复任务圆满结束！最终文件已保存至: {output_file}")

if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("\n🛑 用户手动强制停止，当前进度已安全保存在 CSV 中！")