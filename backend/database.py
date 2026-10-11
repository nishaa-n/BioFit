"""SQLite persistence: foreign keys, transactions and user ownership at every query."""
import json, sqlite3
from pathlib import Path
from flask import current_app, g
ROOT = Path(__file__).resolve().parents[1]
from services.catalogue_service import seed_foods

def get_db():
    if 'db' not in g:
        g.db = sqlite3.connect(current_app.config['DATABASE'], timeout=15)
        g.db.row_factory = sqlite3.Row
        g.db.execute('PRAGMA foreign_keys=ON')
    return g.db

def close_db(error=None):
    db = g.pop('db', None)
    if db is not None: db.close()

def init_db():
    db = get_db()
    db.executescript('''
    PRAGMA journal_mode=WAL;
    CREATE TABLE IF NOT EXISTS users(id INTEGER PRIMARY KEY, name TEXT NOT NULL, email TEXT NOT NULL UNIQUE, password_hash TEXT NOT NULL, session_version INTEGER NOT NULL DEFAULT 1);
    CREATE TABLE IF NOT EXISTS user_profiles(user_id INTEGER PRIMARY KEY REFERENCES users(id) ON DELETE CASCADE, data TEXT NOT NULL);
    CREATE TABLE IF NOT EXISTS settings(user_id INTEGER PRIMARY KEY REFERENCES users(id) ON DELETE CASCADE, data TEXT NOT NULL);
    CREATE TABLE IF NOT EXISTS foods(id INTEGER PRIMARY KEY, data TEXT NOT NULL);
    CREATE TABLE IF NOT EXISTS meals(id INTEGER PRIMARY KEY, user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE, name TEXT NOT NULL, created_at TEXT NOT NULL, meal_type TEXT NOT NULL);
    CREATE TABLE IF NOT EXISTS meal_items(id INTEGER PRIMARY KEY, meal_id INTEGER NOT NULL REFERENCES meals(id) ON DELETE CASCADE, food_id INTEGER NOT NULL REFERENCES foods(id), quantity REAL NOT NULL, unit TEXT NOT NULL, multiplier REAL NOT NULL);
    CREATE TABLE IF NOT EXISTS nutrition_records(meal_id INTEGER PRIMARY KEY REFERENCES meals(id) ON DELETE CASCADE, data TEXT NOT NULL);
    CREATE TABLE IF NOT EXISTS water_reminders(user_id INTEGER PRIMARY KEY REFERENCES users(id) ON DELETE CASCADE, next_due REAL NOT NULL);
    CREATE TABLE IF NOT EXISTS water_logs(id INTEGER PRIMARY KEY, user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE, amount INTEGER NOT NULL CHECK(amount>0), created_at TEXT NOT NULL);
    CREATE TABLE IF NOT EXISTS exercise_records(id INTEGER PRIMARY KEY, user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE, exercise_id INTEGER NOT NULL, minutes REAL NOT NULL, calories REAL NOT NULL, created_at TEXT NOT NULL);
    CREATE TABLE IF NOT EXISTS exercise_videos(id INTEGER PRIMARY KEY, exercise_key TEXT NOT NULL, data TEXT NOT NULL);
    CREATE TABLE IF NOT EXISTS recommendations(id INTEGER PRIMARY KEY, user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE, meal_id INTEGER REFERENCES meals(id) ON DELETE CASCADE, data TEXT NOT NULL);
    CREATE TABLE IF NOT EXISTS notifications(id INTEGER PRIMARY KEY, user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE, day TEXT NOT NULL, kind TEXT NOT NULL, message TEXT NOT NULL, dismissed INTEGER NOT NULL DEFAULT 0, UNIQUE(user_id,day,kind));
    CREATE TABLE IF NOT EXISTS environmental_records(meal_id INTEGER PRIMARY KEY REFERENCES meals(id) ON DELETE CASCADE, co2e REAL NOT NULL);
    CREATE INDEX IF NOT EXISTS meals_user_date ON meals(user_id,created_at);
    CREATE INDEX IF NOT EXISTS water_user_date ON water_logs(user_id,created_at);
    CREATE INDEX IF NOT EXISTS exercise_user_date ON exercise_records(user_id,created_at);
    CREATE TABLE IF NOT EXISTS canonical_foods(id INTEGER PRIMARY KEY REFERENCES foods(id), identity_key TEXT NOT NULL UNIQUE);
    CREATE TABLE IF NOT EXISTS food_nutrition_links(food_id INTEGER PRIMARY KEY REFERENCES foods(id), source_food_id INTEGER REFERENCES foods(id), fdc_id INTEGER, method TEXT NOT NULL, linked_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP);
    CREATE TABLE IF NOT EXISTS catalogue_migrations(version INTEGER PRIMARY KEY, applied_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP);
    CREATE TABLE IF NOT EXISTS food_category_links(food_id INTEGER NOT NULL REFERENCES foods(id), category_id TEXT NOT NULL, category_name TEXT NOT NULL, main_food_id TEXT NOT NULL, PRIMARY KEY(food_id,category_id));
    CREATE INDEX IF NOT EXISTS food_category_lookup ON food_category_links(category_id,main_food_id);
    CREATE VIRTUAL TABLE IF NOT EXISTS food_search USING fts5(name, terms, category_id UNINDEXED, main_food_id UNINDEXED);
    CREATE TABLE IF NOT EXISTS external_food_cache(provider TEXT NOT NULL,cache_key TEXT NOT NULL,data TEXT NOT NULL,expires_at REAL NOT NULL,PRIMARY KEY(provider,cache_key));
    ''')
    # Recovery codes were exclusive to the removed reset flow; other user fields stay intact.
    if any(row['name']=='recovery_hash' for row in db.execute('PRAGMA table_info(users)')):
        db.execute('ALTER TABLE users DROP COLUMN recovery_hash')
    # Safe one-time relaxation: unavailable environmental estimates remain NULL.
    if any(row['name']=='co2e' and row['notnull'] for row in db.execute('PRAGMA table_info(environmental_records)')):
        db.executescript('''CREATE TABLE environmental_records_nullable(meal_id INTEGER PRIMARY KEY REFERENCES meals(id) ON DELETE CASCADE,co2e REAL);
        INSERT INTO environmental_records_nullable SELECT meal_id,co2e FROM environmental_records;
        DROP TABLE environmental_records;
        ALTER TABLE environmental_records_nullable RENAME TO environmental_records;''')
    for food in seed_foods():
        db.execute('INSERT INTO foods VALUES (?,?) ON CONFLICT(id) DO UPDATE SET data=excluded.data',(food['id'],json.dumps(food)))
    # Reapply explicit persisted source choices after idempotent managed seeding.
    from services.nutrition_service import resolve_food
    for link in db.execute('SELECT food_id,fdc_id FROM food_nutrition_links').fetchall():
        resolve_food(link['food_id'],link['fdc_id'])
    db.execute('DELETE FROM canonical_foods')
    for row in db.execute('SELECT id,data FROM foods').fetchall():
        record=json.loads(row['data'])
        if record['id']==record.get('canonical_id',record['id']):
            db.execute('INSERT INTO canonical_foods VALUES (?,?)',(record['id'],record.get('canonical_key','retained_'+str(record['id']))))
    db.execute('INSERT OR IGNORE INTO catalogue_migrations(version) VALUES (3)')
    db.execute('DELETE FROM food_search')
    db.execute('DELETE FROM food_category_links')
    for row in db.execute('SELECT id,data FROM foods').fetchall():
        food=json.loads(row['data'])
        from services.catalogue_service import associations
        for category_id,category_name in associations(food):
            db.execute('INSERT OR REPLACE INTO food_category_links VALUES (?,?,?,?)',(row['id'],category_id,category_name,food.get('main_food_id','')))
        terms=' '.join(str(food.get(k,'')) for k in ('category','family','region','country','cuisine','preparation_state','ingredients','category_associations','dietary_classification','diet'))+' '+' '.join(food.get('aliases',[]))
        db.execute('INSERT INTO food_search(rowid,name,terms,category_id,main_food_id) VALUES (?,?,?,?,?)',(row['id'],food['name'],terms,food.get('category_id',''),food.get('main_food_id','')))
    db.execute('DELETE FROM exercise_videos')
    for key, videos in json.loads((ROOT/'data/exercise_videos.json').read_text()).items():
        for video in videos: db.execute('INSERT INTO exercise_videos(exercise_key,data) VALUES (?,?)',(key,json.dumps(video)))
    db.commit()
