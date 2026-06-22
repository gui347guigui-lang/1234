import csv, sqlite3, os, sys, re

DB_PATH = os.path.join(os.path.dirname(__file__), 'instance', 'bilibili.db')
ANIME_CSV = r'E:\新建文件夹\bilibili_anime_full_detail.csv'
MANGA_CSV = r'E:\新建文件夹\bilibili_manga_full_detail.csv'

def import_data():
    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    
    cur.executescript('''
        PRAGMA journal_mode=WAL;
        
        CREATE TABLE IF NOT EXISTS anime (
            id INTEGER PRIMARY KEY,
            name TEXT NOT NULL,
            rating TEXT,
            plays TEXT,
            cover_url TEXT,
            brief_tags TEXT,
            description TEXT,
            voice_cast TEXT,
            search_text TEXT
        );
        
        CREATE TABLE IF NOT EXISTS manga (
            id INTEGER PRIMARY KEY,
            name TEXT NOT NULL,
            region TEXT,
            status TEXT,
            chapters TEXT,
            cover_url TEXT,
            author TEXT,
            description TEXT,
            publisher TEXT,
            search_text TEXT
        );
        
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            password TEXT NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );
        
        CREATE TABLE IF NOT EXISTS ratings (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            item_id INTEGER NOT NULL,
            item_type TEXT NOT NULL CHECK(item_type IN ('anime', 'manga')),
            rating INTEGER NOT NULL CHECK(rating >= 1 AND rating <= 10),
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            UNIQUE(user_id, item_id, item_type)
        );
        
        CREATE INDEX IF NOT EXISTS idx_anime_name ON anime(name);
        CREATE INDEX IF NOT EXISTS idx_manga_name ON manga(name);
        CREATE INDEX IF NOT EXISTS idx_ratings_user ON ratings(user_id);
    ''')
    
    # Import anime
    print('Importing anime data...')
    cur.execute('DELETE FROM anime')
    count = 0
    with open(ANIME_CSV, 'r', encoding='utf-8-sig') as f:
        reader = csv.reader(f)
        headers = next(reader)
        for row in reader:
            if len(row) < 9:
                continue
            name = row[1].strip()
            rating = row[2].strip()
            plays = row[3].strip()
            cover = row[4].strip()
            tags = row[5].strip()
            aid = row[6].strip()
            desc = row[7].strip() if len(row) > 7 else ''
            cast = row[8].strip() if len(row) > 8 else ''
            search_text = f"{name} {tags} {desc}".lower()
            try:
                cur.execute('''INSERT OR REPLACE INTO anime 
                    (id, name, rating, plays, cover_url, brief_tags, description, voice_cast, search_text)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)''',
                    (aid, name, rating, plays, cover, tags, desc, cast, search_text))
                count += 1
            except:
                pass
    
    conn.commit()
    print(f'Imported {count} anime records')
    
    # Import manga
    print('Importing manga data...')
    cur.execute('DELETE FROM manga')
    count = 0
    with open(MANGA_CSV, 'r', encoding='utf-8-sig') as f:
        reader = csv.reader(f)
        headers = next(reader)
        for row in reader:
            if len(row) < 10:
                continue
            name = row[1].strip()
            region = row[2].strip()
            status = row[3].strip()
            chapters = row[4].strip()
            cover = row[5].strip()
            author = row[6].strip()
            mid = row[7].strip()
            desc = row[8].strip()
            publisher = row[9].strip()
            search_text = f"{name} {author} {region} {publisher} {desc}".lower()
            try:
                cur.execute('''INSERT OR REPLACE INTO manga
                    (id, name, region, status, chapters, cover_url, author, description, publisher, search_text)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)''',
                    (mid, name, region, status, chapters, cover, author, desc, publisher, search_text))
                count += 1
            except:
                pass
    
    conn.commit()
    print(f'Imported {count} manga records')
    conn.close()
    print('Database import complete!')

if __name__ == '__main__':
    import_data()
