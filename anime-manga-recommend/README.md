# AniManga 动漫推荐系统

基于 Bilibili 海量数据的动漫/漫画智能推荐系统，支持浏览、搜索、评分、AI 智能问答等功能。

## 所需库
- Flask >=3.0.0 — Web框架
- Jinja2 >=3.1.3 — 模板引擎
- python-docx — 文档生成

## 项目结构
```
anime-manga-recommend/
  app.py          主应用
  import_data.py  数据导入
  static/js/      前端JS
  static/css/     样式文件
  templates/      HTML模板
  instance/       运行数据
```

## 运行
```bash
pip install -r requirements.txt
python import_data.py
python app.py
# http://localhost:5000
```

## AI 配置
设置环境变量: OPENAI_API_KEY, LLM_API_URL, LLM_MODEL
或在页面右下角 AI 设置中配置。
