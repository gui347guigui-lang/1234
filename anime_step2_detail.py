import pandas as pd
import requests
import time
import random
import os

# 1. 读取之前爬取的基础数据
input_file = "bilibili_anime_full.csv"
output_file = "bilibili_anime_full_detail.csv"

if not os.path.exists(input_file):
    print(f"❌ 找不到文件 {input_file}，请确保它和脚本在同一个文件夹下。")
    exit()

df = pd.read_csv(input_file)

# 2. 为数据框新增两列（如果不存在的话）
if '简介' not in df.columns:
    df['简介'] = ""
if '声优阵容' not in df.columns:
    df['声优阵容'] = ""

# 设置请求头，伪装成浏览器
headers = {
    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
    'Referer': 'https://www.bilibili.com/'
}

print("🚀 开始进行详情数据补充 (简介 & 声优)...")

# 3. 遍历 CSV 中的每一行
for index, row in df.iterrows():
    # 断点续传逻辑：如果这一行已经有简介数据了，就跳过，防止重复请求
    if pd.notna(row.get('简介')) and str(row.get('简介')).strip() != "":
        continue

    sid = row['ID']
    # 这是你在截图中找到的详情页接口
    url = f"https://api.bilibili.com/pgc/view/web/season?season_id={sid}"

    try:
        response = requests.get(url, headers=headers, timeout=10)
        
        if response.status_code == 200:
            data = response.json()
            if data.get('code') == 0:  # code 为 0 表示请求成功
                result = data.get('result', {})
                
                # 提取数据，处理换行符以确保 CSV 格式整洁
                evaluate = result.get('evaluate', '').replace('\n', '  ')
                actors = result.get('actors', '').replace('\n', ' / ')
                
                # 将数据写入对应的行
                df.at[index, '简介'] = evaluate
                df.at[index, '声优阵容'] = actors
                
                print(f"✅ 成功获取 [{row['名称']}] 的详情数据")
            else:
                print(f"❌ 获取 [{row['名称']}] 失败，API 提示: {data.get('message')}")
        else:
            print(f"⚠️ 请求失败，状态码: {response.status_code}")

        # 🛡️ 极其重要的防风控机制：随机延时
        # 不要为了求快把时间改短，否则 IP 会被封禁 (返回 412 错误)
        time.sleep(random.uniform(2.5, 4.5))

        # 每处理 20 条数据，自动保存一次 CSV (防止电脑死机或网络中断导致白干)
        if (index + 1) % 20 == 0:
            df.to_csv(output_file, index=False, encoding='utf-8-sig')
            print(f"💾 阶段存档：已处理 {index + 1} 条，数据已保存。")

    except Exception as e:
        print(f"🚫 请求 [{row['名称']}] 时发生网络错误: {e}")
        time.sleep(5)  # 发生错误时，多等一会儿再继续

# 4. 循环结束后，执行最终保存
df.to_csv(output_file, index=False, encoding='utf-8-sig')
print(f"\n🎉 所有详情数据爬取完成！完整数据已保存至 {output_file}")