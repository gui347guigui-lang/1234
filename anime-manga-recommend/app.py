import os, json, hashlib, sqlite3, re, random
from urllib.parse import quote
from flask import Flask, request, jsonify, session, render_template, redirect, url_for, Response

from functools import wraps



app = Flask(__name__)

app.secret_key = os.urandom(24).hex()

app.config['SESSION_TYPE'] = 'filesystem'
AI_CONFIG_PATH = os.path.join(os.path.dirname(__file__), 'instance', 'ai_config.json')

def load_ai_config():

    if os.path.exists(AI_CONFIG_PATH):
        try:
            with open(AI_CONFIG_PATH, 'r', encoding='utf-8') as f:
                return json.load(f)
        except:
            pass
    return {}

def save_ai_config(config):
    os.makedirs(os.path.dirname(AI_CONFIG_PATH), exist_ok=True)
    with open(AI_CONFIG_PATH, 'w', encoding='utf-8') as f:
        json.dump(config, f, ensure_ascii=False, indent=2)


def sanitized_ai_config(config):
    safe_config = dict(config)
    api_key = safe_config.pop('api_key', '') or ''
    safe_config['api_key_prefix'] = api_key[:8] + '...' if api_key else ''
    safe_config['has_api_key'] = bool(api_key)
    return safe_config


@app.route('/api/ai/settings', methods=['GET', 'POST'])
def ai_settings():
    if request.method == 'GET':
        return jsonify(sanitized_ai_config(load_ai_config()))

    data = request.get_json(silent=True) or {}
    if not data:
        return jsonify({'error': '参数不能为空'}), 400

    config = load_ai_config()
    if 'api_url' in data:
        api_url = data.get('api_url', '').strip()
        if api_url:
            config['api_url'] = api_url
            os.environ['LLM_API_URL'] = api_url
        else:
            config.pop('api_url', None)
            os.environ.pop('LLM_API_URL', None)
    if data.get('clear_api_key'):
        config.pop('api_key', None)
        os.environ.pop('OPENAI_API_KEY', None)
        os.environ.pop('LLM_API_KEY', None)
    if 'api_key' in data:
        api_key = data.get('api_key', '').strip()
        if api_key:
            config['api_key'] = api_key
            os.environ['OPENAI_API_KEY'] = api_key
            os.environ['LLM_API_KEY'] = api_key
    if 'model' in data:
        model = data.get('model', '').strip()
        if model:
            config['model'] = model
            os.environ['LLM_MODEL'] = model
        else:
            config.pop('model', None)
            os.environ.pop('LLM_MODEL', None)

    save_ai_config(config)
    return jsonify({'success': True, 'message': '设置已保存！', 'config': sanitized_ai_config(config)})





@app.template_filter('urlencode')

def urlencode_filter(s):

    return quote(s or '')



DB_PATH = os.path.join(os.path.dirname(__file__), 'instance', 'bilibili.db')



def get_db(allow_readonly_fallback=True):

    try:
        conn = sqlite3.connect(DB_PATH, timeout=15)
        conn.execute('PRAGMA schema_version').fetchone()
    except sqlite3.OperationalError:
        if not allow_readonly_fallback:
            raise
        try:
            conn.close()
        except:
            pass
        db_uri = 'file:///' + quote(DB_PATH.replace('\\', '/'), safe='/:') + '?immutable=1'
        conn = sqlite3.connect(db_uri, uri=True)
        conn.execute('PRAGMA schema_version').fetchone()

    conn.row_factory = sqlite3.Row

    return conn


def get_write_db():

    return get_db(allow_readonly_fallback=False)


ANIME_PLAY_COUNT_ORDER = """
    CASE
        WHEN plays LIKE '%亿%' THEN CAST(plays AS REAL) * 100000000
        WHEN plays LIKE '%万%' THEN CAST(plays AS REAL) * 10000
        ELSE CAST(plays AS REAL)
    END
"""



def login_required(f):

    @wraps(f)

    def decorated(*args, **kwargs):

        if 'user_id' not in session:

            return jsonify({'error': '请先登录'}), 401

        return f(*args, **kwargs)

    return decorated



def hash_password(pwd):

    return hashlib.sha256(pwd.encode()).hexdigest()



# ─── Auth Routes ──────────────────────────────────────



@app.route('/api/register', methods=['POST'])

def register():

    data = request.get_json()

    username = data.get('username', '').strip()

    password = data.get('password', '')

    if not username or not password:

        return jsonify({'error': '用户名和密码不能为空'}), 400

    conn = get_write_db()

    try:

        conn.execute('INSERT INTO users (username, password) VALUES (?, ?)',

                     (username, hash_password(password)))

        conn.commit()

        user = conn.execute('SELECT id, username FROM users WHERE username=?', (username,)).fetchone()

        session['user_id'] = user['id']

        session['username'] = user['username']

        return jsonify({'success': True, 'user': {'id': user['id'], 'username': user['username']}})

    except sqlite3.IntegrityError:

        return jsonify({'error': '用户名已存在'}), 409

    finally:

        conn.close()



@app.route('/api/login', methods=['POST'])

def login():

    data = request.get_json()

    username = data.get('username', '').strip()

    password = data.get('password', '')

    conn = get_db()

    user = conn.execute('SELECT id, username, password FROM users WHERE username=?',

                        (username,)).fetchone()

    conn.close()

    if user and user['password'] == hash_password(password):

        session['user_id'] = user['id']

        session['username'] = user['username']

        return jsonify({'success': True, 'user': {'id': user['id'], 'username': user['username']}})

    return jsonify({'error': '用户名或密码错误'}), 401



@app.route('/api/logout', methods=['POST'])

def logout():

    session.clear()

    return jsonify({'success': True})



@app.route('/api/me')

def get_me():

    if 'user_id' in session:

        return jsonify({'user': {'id': session['user_id'], 'username': session['username']}})

    return jsonify({'user': None})



# ─── Image Proxy ────────────────────────────────



@app.route('/api/image_proxy')

def image_proxy():
    import ssl, urllib.request
    from urllib.request import Request, urlopen
    url = request.args.get('url', '')
    if not url:
        return '', 400
    try:
        ctx = ssl.create_default_context()
        ctx.check_hostname = False
        ctx.verify_mode = ssl.CERT_NONE
        req = Request(url, headers={'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'})
        resp = urlopen(req, context=ctx, timeout=15)
        data = resp.read()
        ct = resp.headers.get('Content-Type', 'image/jpeg')
        # Cache locally
        import os, hashlib
        cache_dir = os.path.join(os.path.dirname(__file__), 'instance', 'img_cache')
        try:
            os.makedirs(cache_dir, exist_ok=True)
            url_hash = hashlib.md5(url.encode()).hexdigest()
            with open(os.path.join(cache_dir, url_hash), 'wb') as f:
                f.write(data)
        except:
            pass
        resp = Response(data, content_type=ct)
        resp.headers['Cache-Control'] = 'public, max-age=86400'
        return resp
    except Exception as e:
        print(f'Proxy error: {e}')
        return '', 502



# ─── Data API Routes ─────────────────────────────────




@app.route('/api/anime/popular')
def api_anime_popular():
    limit = request.args.get('limit', 8, type=int)
    conn = get_db()
    items = conn.execute(
        "SELECT * FROM anime WHERE CAST(rating AS REAL) >= 1 AND cover_url != '' AND cover_url IS NOT NULL ORDER BY CAST(rating AS REAL) DESC, RANDOM() LIMIT ?",
        (limit,)
    ).fetchall()
    conn.close()
    return jsonify([dict(r) for r in items])


@app.route('/api/manga/featured')
def api_manga_featured():
    limit = request.args.get('limit', 8, type=int)
    conn = get_db()
    per_region = max(1, limit // 3)
    items = []
    for region in ['国漫', '日漫', '韩漫']:
        region_items = conn.execute(
            'SELECT * FROM manga WHERE region=? AND cover_url != "" AND cover_url IS NOT NULL ORDER BY id ASC LIMIT ?',
            (region, per_region)
        ).fetchall()
        items.extend([dict(r) for r in region_items])
    random.shuffle(items)
    conn.close()
    return jsonify(items[:limit])


@app.route('/api/anime/carousel')
def api_anime_carousel():
    limit = request.args.get('limit', 10, type=int)
    conn = get_db()
    items = conn.execute(
        "SELECT id, name, rating, cover_url FROM anime WHERE CAST(rating AS REAL) >= 8.0 AND cover_url != '' AND cover_url IS NOT NULL ORDER BY RANDOM() LIMIT ?",
        (limit,)
    ).fetchall()
    conn.close()
    if not items:
        conn = get_db()
        items = conn.execute(
            "SELECT id, name, rating, cover_url FROM anime WHERE cover_url != '' AND cover_url IS NOT NULL ORDER BY RANDOM() LIMIT ?",
            (limit,)
        ).fetchall()
        conn.close()
    return jsonify([dict(r) for r in items])


@app.route('/api/anime')

def api_anime():

    page = request.args.get('page', 1, type=int)

    per_page = 24

    search = request.args.get('search', '').strip()

    tag = request.args.get('tag', '').strip()

    sort = request.args.get('sort', 'rating').strip()

    conn = get_write_db()

    query = 'SELECT * FROM anime WHERE 1=1'

    params = []

    if search:

        query += ' AND search_text LIKE ?'

        params.append(f'%{search.lower()}%')

    if tag:

        query += ' AND (brief_tags LIKE ? OR description LIKE ?)'

        params.extend([f'%{tag}%', f'%{tag}%'])

    count = conn.execute(query.replace('SELECT *', 'SELECT COUNT(*)'), params).fetchone()[0]

    if sort in ('plays', 'newest'):
        order_by = f' ORDER BY {ANIME_PLAY_COUNT_ORDER} DESC, CAST(rating AS REAL) DESC, id DESC'
    elif sort == 'name':
        order_by = ' ORDER BY name COLLATE NOCASE ASC, id DESC'
    else:
        order_by = ' ORDER BY CAST(rating AS REAL) DESC, id DESC'

    query += order_by + ' LIMIT ? OFFSET ?'

    params.extend([per_page, (page-1)*per_page])

    items = [dict(r) for r in conn.execute(query, params).fetchall()]

    conn.close()

    return jsonify({'items': items, 'total': count, 'page': page, 'per_page': per_page})



@app.route('/api/anime/random')

def api_anime_random():

    limit = request.args.get('limit', 8, type=int)

    conn = get_db()

    items = conn.execute('SELECT * FROM anime WHERE cover_url != "" AND cover_url IS NOT NULL ORDER BY RANDOM() LIMIT ?', (limit,)).fetchall()

    conn.close()

    return jsonify([dict(r) for r in items])



@app.route('/api/anime/<int:aid>')

def api_anime_detail(aid):

    conn = get_db()

    item = conn.execute('SELECT * FROM anime WHERE id=?', (aid,)).fetchone()

    conn.close()

    if not item:

        return jsonify({'error': '未找到'}), 404

    return jsonify(dict(item))



@app.route('/api/manga')

def api_manga():

    page = request.args.get('page', 1, type=int)

    per_page = 24

    search = request.args.get('search', '').strip()

    region = request.args.get('region', '').strip()

    status_filter = request.args.get('status', '').strip()

    conn = get_db()

    query = 'SELECT * FROM manga WHERE 1=1'

    params = []

    if search:

        query += ' AND search_text LIKE ?'

        params.append(f'%{search.lower()}%')

    if region:

        query += ' AND region LIKE ?'

        params.append(f'%{region}%')

    if status_filter:

        query += ' AND status=?'

        params.append(status_filter)

    count = conn.execute(query.replace('SELECT *', 'SELECT COUNT(*)'), params).fetchone()[0]

    query += ' ORDER BY id DESC LIMIT ? OFFSET ?'

    params.extend([per_page, (page-1)*per_page])

    items = [dict(r) for r in conn.execute(query, params).fetchall()]

    conn.close()

    return jsonify({'items': items, 'total': count, 'page': page, 'per_page': per_page})



@app.route('/api/manga/random')

def api_manga_random():

    limit = request.args.get('limit', 8, type=int)

    conn = get_db()

    items = conn.execute('SELECT * FROM manga WHERE cover_url != "" AND cover_url IS NOT NULL ORDER BY RANDOM() LIMIT ?', (limit,)).fetchall()

    conn.close()

    return jsonify([dict(r) for r in items])



@app.route('/api/anime/top_random')

def api_anime_top_random():

    limit = request.args.get('limit', 8, type=int)

    conn = get_db()

    items = conn.execute("SELECT * FROM anime WHERE CAST(rating AS REAL) >= 8.0 AND cover_url != '' ORDER BY RANDOM() LIMIT ?", (limit,)).fetchall()

    conn.close()

    return jsonify([dict(r) for r in items])



@app.route('/api/manga/<int:mid>')

def api_manga_detail(mid):

    conn = get_db()

    item = conn.execute('SELECT * FROM manga WHERE id=?', (mid,)).fetchone()

    conn.close()

    if not item:

        return jsonify({'error': '未找到'}), 404

    return jsonify(dict(item))



@app.route('/api/search')

def api_search():

    q = request.args.get('q', '').strip()

    if not q:

        return jsonify([])

    conn = get_db()

    pattern = f'%{q.lower()}%'

    # Search anime

    anime = conn.execute(

        'SELECT id, name, cover_url, rating, "anime" as item_type, plays as info FROM anime WHERE search_text LIKE ? LIMIT 10',

        (pattern,)).fetchall()

    # Search manga

    manga = conn.execute(

        'SELECT id, name, cover_url, "0" as rating, "manga" as item_type, author as info FROM manga WHERE search_text LIKE ? LIMIT 10',

        (pattern,)).fetchall()

    conn.close()

    results = [dict(r) for r in anime] + [dict(r) for r in manga]

    return jsonify(results)



@app.route('/api/search/advanced')

def api_search_advanced():

    q = request.args.get('q', '').strip()

    page = request.args.get('page', 1, type=int)

    item_type = request.args.get('type', '').strip()

    per_page = 24

    if not q:

        return jsonify({'items': [], 'total': 0})

    

    conn = get_db()

    pattern = f'%{q.lower()}%'

    items = []

    

    if not item_type or item_type == 'anime':

        a_query = 'SELECT id, name, cover_url, rating, "anime" as item_type, plays as info_line FROM anime WHERE search_text LIKE ?'

        a_count = conn.execute(a_query.replace('SELECT id, name, cover_url, rating, "anime" as item_type, plays as info_line', 'SELECT COUNT(*)'), (pattern,)).fetchone()[0]

        a_items = conn.execute(a_query + f' LIMIT ? OFFSET ?', (pattern, per_page, (page-1)*per_page)).fetchall()

        items.extend([dict(r) for r in a_items])

    

    if not item_type or item_type == 'manga':

        m_query = 'SELECT id, name, cover_url, "0" as rating, "manga" as item_type, author as info_line FROM manga WHERE search_text LIKE ?'

        m_count = conn.execute(m_query.replace('SELECT id, name, cover_url, "0" as rating, "manga" as item_type, author as info_line', 'SELECT COUNT(*)'), (pattern,)).fetchone()[0]

        m_items = conn.execute(m_query + f' LIMIT ? OFFSET ?', (pattern, per_page, (page-1)*per_page)).fetchall()

        items.extend([dict(r) for r in m_items])

    

    conn.close()

    total = a_count if item_type == 'anime' else (m_count if item_type == 'manga' else a_count + m_count)

    return jsonify({'items': items, 'total': total, 'page': page})



# ─── Rating Routes ────────────────────────────────────



@app.route('/api/rate', methods=['POST'])

@login_required

def rate():

    data = request.get_json(silent=True) or {}

    item_id = data.get('item_id') or data.get('itemId')

    item_type = data.get('item_type') or data.get('itemType')

    rating = data.get('rating')

    if item_id is None or not item_type or rating is None:

        return jsonify({'error': '参数不完整'}), 400

    if item_type not in ('anime', 'manga'):

        return jsonify({'error': '类型错误'}), 400

    try:
        item_id = int(item_id)
        rating = int(rating)
    except (TypeError, ValueError):
        return jsonify({'error': '参数格式错误'}), 400

    if rating < 1 or rating > 10:

        return jsonify({'error': '评分范围1-10'}), 400

    

    conn = get_write_db()

    conn.execute('''INSERT OR REPLACE INTO ratings (user_id, item_id, item_type, rating)

                    VALUES (?, ?, ?, ?)''',

                 (session['user_id'], item_id, item_type, rating))

    conn.commit()

    conn.close()

    return jsonify({'success': True})



@app.route('/api/ratings')

@login_required

def get_ratings():

    conn = get_db()

    ratings = conn.execute(

        'SELECT item_id, item_type, rating FROM ratings WHERE user_id=?',

        (session['user_id'],)).fetchall()

    conn.close()

    return jsonify({f"{r['item_type']}_{r['item_id']}": r['rating'] for r in ratings})



@app.route('/api/ratings/stats')

def get_ratings_stats():

    conn = get_db()

    stats = conn.execute('''

        SELECT item_id, item_type, AVG(rating) as avg_rating, COUNT(*) as count

        FROM ratings GROUP BY item_id, item_type

    ''').fetchall()

    conn.close()

    return jsonify([dict(s) for s in stats])



# ─── AI Agent Routes ──────────────────────────────────



@app.route('/api/ai/ask', methods=['POST'])

def ai_ask():
    data = request.get_json(silent=True) or {}
    question = data.get('question', '').strip()
    user_id = session.get('user_id')

    if not question:
        return jsonify({'answer': '请告诉我你想了解什么动画或漫画的信息吧！'})

    conn = get_write_db()
    q = question.lower()
    ai_cfg = load_ai_config()
    api_key = ai_cfg.get("api_key") or os.environ.get("OPENAI_API_KEY") or os.environ.get("LLM_API_KEY") or ""
    llm_notice = "提醒：当前未配置大模型 API，以上内容来自本地数据库。"

    item = find_item(conn, q)
    if item:
        answer = format_item_info(item)
        if 'voice_cast' in item:
            r = item.get('rating', '')
            if r and r != '暂无评分':
                try:
                    r_val = float(r)
                    if r_val >= 9.0:
                        answer += '\n\n⭐ 评分非常优秀！强烈推荐！'
                except:
                    pass
    else:
        answer = None

    if api_key:
        llm_result = ask_llm(question, conn)
        llm_answer = llm_result.get("answer")
        if llm_answer:
            conn.close()
            return jsonify({"answer": llm_answer})
        llm_notice = llm_result.get("notice") or "提醒：大模型暂时不可用，以上内容来自本地数据库。"

    if answer:
        conn.close()
        return jsonify({"answer": append_ai_notice(answer, llm_notice)})

    # Recommendations
    if any(kw in q for kw in ["推荐", "推荐一些", "推荐什么", "推荐几部", "有什么推荐"]):
        answer = get_recommendations(conn, user_id, q)
        conn.close()
        return jsonify({"answer": append_ai_notice(answer, llm_notice)})

    # Search
    results = search_items(conn, q, limit=5)
    if results:
        answer = format_search_results(results, q)
        conn.close()
        return jsonify({"answer": append_ai_notice(answer, llm_notice)})

    conn.close()
    msg = "关于\u201c" + question + "\u201d\uff0c\u6211\u6ca1\u6709\u5728\u6570\u636e\u5e93\u4e2d\u627e\u5230\u76f8\u5173\u4fe1\u606f\u3002\u4f60\u53ef\u4ee5\u8bd5\u8bd5\u641c\u7d22\u5177\u4f53\u7684\u52a8\u753b\u6216\u6f2b\u753b\u540d\u79f0\uff0c\u6216\u8005\u95ee\u6211\u201c\u63a8\u8350\u4e00\u4e9b\u597d\u770b\u7684\u52a8\u753b\u201d\uff01"
    return jsonify({"answer": append_ai_notice(msg, llm_notice)})


def append_ai_notice(answer, notice):
    if not notice:
        return answer
    return answer + "\n\n" + notice


def ask_llm(question, conn):
    import urllib.request
    import urllib.error
    import json as json_module
    ai_cfg = load_ai_config()
    api_key = ai_cfg.get("api_key") or os.environ.get("OPENAI_API_KEY") or os.environ.get("LLM_API_KEY") or ""
    api_url = ai_cfg.get("api_url") or os.environ.get("LLM_API_URL") or "https://api.openai.com/v1/chat/completions"
    model = ai_cfg.get("model") or os.environ.get("LLM_MODEL") or "gpt-3.5-turbo"
    if not api_key:
        return {"answer": None, "notice": "提醒：当前未配置大模型 API，以上内容来自本地数据库。"}
    top_anime = conn.execute(
        "SELECT name, rating FROM anime WHERE CAST(rating AS REAL) >= 1 ORDER BY CAST(rating AS REAL) DESC LIMIT 10"
    ).fetchall()
    top_list = ", ".join([f"{r['name']}(评分{r['rating']})" for r in top_anime])
    sp = "你是一个动漫推荐助手，帮助用户了解动画和漫画信息。"
    sp += "当前数据库中有一些动漫数据，以下是评分最高的10部动画：" + top_list
    sp += "请用中文回答用户的问题，语气亲切友好。如果用户问某部动画怎么样，请基于评分客观评价。回答要简洁但内容丰富。"
    try:
        req_body = json_module.dumps({
            "model": model,
            "messages": [
                {"role": "system", "content": sp},
                {"role": "user", "content": question}
            ],
            "temperature": 0.7,
            "max_tokens": 500
        }).encode("utf-8")
        req = urllib.request.Request(
            api_url, data=req_body,
            headers={"Content-Type": "application/json", "Authorization": "Bearer " + api_key},
            method="POST"
        )
        resp = urllib.request.urlopen(req, timeout=15)
        result = json_module.loads(resp.read().decode("utf-8"))
        if "choices" in result and len(result["choices"]) > 0:
            return {"answer": result["choices"][0]["message"]["content"].strip(), "notice": ""}
        return {"answer": None, "notice": "提醒：大模型返回内容为空，以上内容来自本地数据库。"}
    except urllib.error.HTTPError as e:
        print(f"LLM API error: HTTP {e.code}")
        if e.code in (401, 403):
            notice = "提醒：大模型 API Key 可能已过期或无权限，以上内容来自本地数据库。"
        elif e.code == 404:
            notice = "提醒：大模型 API 地址或模型名称可能不正确，以上内容来自本地数据库。"
        else:
            notice = f"提醒：大模型接口暂时不可用（HTTP {e.code}），以上内容来自本地数据库。"
        return {"answer": None, "notice": notice}
    except Exception as e:
        print(f"LLM API error: {e}")
        return {"answer": None, "notice": "提醒：大模型连接失败，以上内容来自本地数据库。"}


def find_item(conn, question):
    common_names = ["鬼灭之刃", "海賊王", "火影忍者", "名侦探柯南", "进击的巨人",
                    "咒术回战", "龙珠", "哆啦A梦", "新世纪福音战士", "高达",
                    "千与千尋", "你的名字", "天气之子", "铃牙之旅", "排球少年",
                    "灌篮高手", "梅录音",
                    "天官赐福", "步天歌", "人鱼沉浮"]

    for name in common_names:
        if name in question:
            item = conn.execute(
                "SELECT * FROM anime WHERE name LIKE ? LIMIT 1", (f"%{name}%",)).fetchone()
            if item:
                return dict(item)
            item = conn.execute(
                "SELECT * FROM manga WHERE name LIKE ? LIMIT 1", (f"%{name}%",)).fetchone()
            if item:
                return dict(item)

    clean_q = re.sub(r"[?？]", "", question)
    words = [w for w in clean_q.split() if len(w) >= 2]

    for word in words[:3]:
        anime = conn.execute(
            "SELECT * FROM anime WHERE name LIKE ? LIMIT 1", (f"%{word}%",)).fetchone()
        if anime:
            return dict(anime)
        manga = conn.execute(
            "SELECT * FROM manga WHERE name LIKE ? LIMIT 1", (f"%{word}%",)).fetchone()
        if manga:
            return dict(manga)

    return None


def search_items(conn, question, limit=5):
    words = [w for w in re.sub(r"[?？，。！、\s]", " ", question).split() if len(w) >= 2]
    if not words:
        return []

    results = []
    for word in words[:3]:
        anime = conn.execute(
            'SELECT id, name, cover_url, rating, "anime" as item_type FROM anime WHERE search_text LIKE ? LIMIT ?',
            (f"%{word}%", limit)).fetchall()
        manga = conn.execute(
            'SELECT id, name, cover_url, "暂无" as rating, "manga" as item_type FROM manga WHERE search_text LIKE ? LIMIT ?',
            (f"%{word}%", limit)).fetchall()
        for r in anime:
            info = {"name": r["name"], "type": "动画", "rating": r["rating"]}
            if info not in results:
                results.append(info)
        for r in manga:
            info = {"name": r["name"], "type": "漫画", "rating": r["rating"]}
            if info not in results:
                results.append(info)

    return results[:limit]


def get_recommendations(conn, user_id, question):
    anime_type = None
    if "动画" in question:
        anime_type = "anime"
    elif "漫画" in question:
        anime_type = "manga"

    if user_id:
        ratings = conn.execute(
            "SELECT r.item_id, r.item_type, r.rating, a.name as a_name, m.name as m_name FROM ratings r "
            'LEFT JOIN anime a ON r.item_id = a.id AND r.item_type = "anime" '
            'LEFT JOIN manga m ON r.item_id = m.id AND r.item_type = "manga" '
            "WHERE r.user_id=? AND r.rating >= 7 ORDER BY r.rating DESC LIMIT 3",
            (user_id,)).fetchall()
        if ratings:
            liked = []
            for r in ratings:
                name = r["a_name"] or r["m_name"]
                if name:
                    liked.append(name)
            liked_str = "、".join(liked)

            if anime_type != "manga":
                top = conn.execute(
                    "SELECT name, rating FROM anime WHERE CAST(rating AS REAL) >= 9.0 ORDER BY RANDOM() LIMIT 6"
                ).fetchall()
                if top:
                    names = [f"{r['name']}(评分：{r['rating']})" for r in top]
                    return f"根据你给《{liked_str}》的高分评价，这些高评分动画也值得一看：\n" + "\n".join(f"⭐ {n}" for n in names)

            if anime_type != "anime":
                top = conn.execute(
                    "SELECT name FROM manga ORDER BY id DESC LIMIT 6"
                ).fetchall()
                if top:
                    names = [f"{r['name']}" for r in top]
                    return f"你喜欢的《{liked_str}》真不错！这些漫画也很受欢迎：\n" + "\n".join(f"📚 {n}" for n in names)

    if anime_type == "manga":
        items = conn.execute(
            "SELECT name, author FROM manga ORDER BY id DESC LIMIT 6").fetchall()
        name = "漫画"
        lines = [f"📚 {r['name']} - {r['author']}" for r in items]
    else:
        items = conn.execute(
            "SELECT name, rating FROM anime WHERE CAST(rating AS REAL) >= 9.0 ORDER BY RANDOM() LIMIT 6").fetchall()
        name = "动画"
        lines = [f"⭐ {r['name']}(评分：{r['rating']})" for r in items]

    return f"这里给你推荐几部好看的{name}：\n" + "\n".join(lines)


def format_item_info(item):
    if "voice_cast" in item:
        lines = [f"🎬 《{item['name']}》", f"⭐ 评分：{item['rating']}"]
        if item["plays"]:
            lines.append(f"📺 播放量：{item['plays']}")
        if item["brief_tags"]:
            lines.append(f"🏷️ 标签：{item['brief_tags']}")
        if item["description"]:
            desc = item["description"][:300]
            lines.append(f"📝 简介：{desc}{"..." if len(item['description'])>300 else ""}")
        if item["voice_cast"]:
            lines.append(f"🎙️ 声优：{item['voice_cast'][:200]}")
    else:
        lines = [f"📚 《{item['name']}》"]
        if item.get("region"):
            lines.append(f"🌏 地区：{item['region']}")
        if item.get("status"):
            lines.append(f"📌 状态：{item['status']}")
        if item.get("chapters"):
            lines.append(f"📖 共{item['chapters']}话")
        if item.get("author"):
            lines.append(f"✍️ 作者：{item['author']}")
        if item.get("publisher"):
            lines.append(f"🏢 出版社：{item['publisher']}")
        if item.get("description"):
            desc = item["description"][:300]
            lines.append(f"📝 简介：{desc}{"..." if len(item['description'])>300 else ""}")

    return "\n".join(lines)


def format_search_results(results, question):
    lines = [f"关于“{question}”找到以下内容："]
    for r in results:
        if r['type'] == '漫画':
            lines.append(f"• {r['type']}《{r['name']}》")
        else:
            lines.append(f"• {r['type']}《{r['name']}》 - 评分：{r.get('rating', '暂无')}")
    lines.append("💡 点击详情可以查看更多信息！")
    return "\n".join(lines)


@app.route("/api/visualization/stats")
def api_visualization_stats():
    conn = get_db()

    anime_total = conn.execute("SELECT COUNT(*) FROM anime").fetchone()[0]
    manga_total = conn.execute("SELECT COUNT(*) FROM manga").fetchone()[0]
    anime_with_cover = conn.execute("SELECT COUNT(*) FROM anime WHERE cover_url != '' AND cover_url IS NOT NULL").fetchone()[0]
    manga_with_cover = conn.execute("SELECT COUNT(*) FROM manga WHERE cover_url != '' AND cover_url IS NOT NULL").fetchone()[0]

    rating_rows = conn.execute("""
        SELECT rating FROM anime
        WHERE rating IS NOT NULL AND rating != '' AND CAST(rating AS REAL) > 0
    """).fetchall()
    rating_bins = [
        {"label": "9.5+", "count": 0},
        {"label": "9.0-9.4", "count": 0},
        {"label": "8.0-8.9", "count": 0},
        {"label": "7.0-7.9", "count": 0},
        {"label": "7.0以下", "count": 0},
    ]
    for row in rating_rows:
        try:
            rating = float(row["rating"])
        except (TypeError, ValueError):
            continue
        if rating >= 9.5:
            rating_bins[0]["count"] += 1
        elif rating >= 9.0:
            rating_bins[1]["count"] += 1
        elif rating >= 8.0:
            rating_bins[2]["count"] += 1
        elif rating >= 7.0:
            rating_bins[3]["count"] += 1
        else:
            rating_bins[4]["count"] += 1

    manga_regions = [
        dict(row) for row in conn.execute("""
            SELECT COALESCE(NULLIF(region, ''), '其他') AS label, COUNT(*) AS count
            FROM manga
            GROUP BY COALESCE(NULLIF(region, ''), '其他')
            ORDER BY count DESC
            LIMIT 8
        """).fetchall()
    ]

    top_anime = [
        dict(row) for row in conn.execute(f"""
            SELECT name, rating, plays, {ANIME_PLAY_COUNT_ORDER} AS play_count
            FROM anime
            WHERE plays IS NOT NULL AND plays != ''
            ORDER BY play_count DESC
            LIMIT 10
        """).fetchall()
    ]

    top_manga_authors = [
        dict(row) for row in conn.execute("""
            SELECT COALESCE(NULLIF(author, ''), '未知作者') AS label, COUNT(*) AS count
            FROM manga
            GROUP BY COALESCE(NULLIF(author, ''), '未知作者')
            ORDER BY count DESC
            LIMIT 8
        """).fetchall()
    ]

    conn.close()
    return jsonify({
        "summary": {
            "anime_total": anime_total,
            "manga_total": manga_total,
            "anime_with_cover": anime_with_cover,
            "manga_with_cover": manga_with_cover,
        },
        "anime_rating_bins": rating_bins,
        "manga_regions": manga_regions,
        "top_anime": top_anime,
        "top_manga_authors": top_manga_authors,
    })


# ─── Page Routes ───

@app.route("/")
def index():
    return render_template("index.html")


@app.route("/anime")
def anime_page():
    return render_template("anime.html")


@app.route("/anime/<int:aid>")
def anime_detail_page(aid):
    conn = get_db()
    item = conn.execute("SELECT * FROM anime WHERE id=?", (aid,)).fetchone()
    conn.close()
    if not item:
        return render_template("index.html")
    return render_template("detail.html", item=dict(item), item_type="anime")


@app.route("/manga")
def manga_page():
    return render_template("manga.html")


@app.route("/visualization")
def visualization_page():
    return render_template("visualization.html")


@app.route("/manga/<int:mid>")
def manga_detail_page(mid):
    conn = get_db()
    item = conn.execute("SELECT * FROM manga WHERE id=?", (mid,)).fetchone()
    conn.close()
    if not item:
        return render_template("index.html")
    return render_template("detail.html", item=dict(item), item_type="manga")


@app.route("/search")
def search_page():
    return render_template("search.html")


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=True)
