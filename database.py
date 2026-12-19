import aiosqlite
from config import DB_PATH
from pathlib import Path

async def init_db():
    Path(DB_PATH).parent.mkdir(parents=True, exist_ok=True)
    async with aiosqlite.connect(DB_PATH) as db:
        await db.executescript("""
        CREATE TABLE IF NOT EXISTS users(
          user_id INTEGER PRIMARY KEY, username TEXT, credits INTEGER NOT NULL DEFAULT 2,
          referred_by INTEGER, joined_at TEXT DEFAULT CURRENT_TIMESTAMP
        );
        CREATE TABLE IF NOT EXISTS searches(
          id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER, query TEXT,
          result_count INTEGER DEFAULT 0, created_at TEXT DEFAULT CURRENT_TIMESTAMP
        );
        CREATE TABLE IF NOT EXISTS promos(
          code TEXT PRIMARY KEY, credits INTEGER NOT NULL, max_uses INTEGER NOT NULL,
          uses INTEGER NOT NULL DEFAULT 0, active INTEGER NOT NULL DEFAULT 1
        );
        CREATE TABLE IF NOT EXISTS promo_uses(
          user_id INTEGER, code TEXT, PRIMARY KEY(user_id, code)
        );
        CREATE TABLE IF NOT EXISTS referrals(
          referrer_id INTEGER, referred_id INTEGER UNIQUE,
          created_at TEXT DEFAULT CURRENT_TIMESTAMP
        );
        """)
        await db.commit()

async def get_user(user_id):
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        cur = await db.execute("SELECT * FROM users WHERE user_id=?", (user_id,))
        return await cur.fetchone()

async def add_user(user_id, username, referrer=None):
    async with aiosqlite.connect(DB_PATH) as db:
        cur = await db.execute("SELECT user_id FROM users WHERE user_id=?", (user_id,))
        if await cur.fetchone():
            await db.execute("UPDATE users SET username=? WHERE user_id=?", (username, user_id))
            await db.commit()
            return False
        valid_ref = None
        if referrer and referrer != user_id:
            cur = await db.execute("SELECT user_id FROM users WHERE user_id=?", (referrer,))
            if await cur.fetchone():
                valid_ref = referrer
        await db.execute(
            "INSERT INTO users(user_id, username, referred_by) VALUES(?,?,?)",
            (user_id, username, valid_ref)
        )
        if valid_ref:
            await db.execute("INSERT OR IGNORE INTO referrals(referrer_id,referred_id) VALUES(?,?)",
                             (valid_ref, user_id))
            await db.execute("UPDATE users SET credits=credits+1 WHERE user_id=?", (valid_ref,))
        await db.commit()
        return True

async def consume_credit(user_id):
    async with aiosqlite.connect(DB_PATH) as db:
        cur = await db.execute("UPDATE users SET credits=credits-1 WHERE user_id=? AND credits>0", (user_id,))
        await db.commit()
        return cur.rowcount == 1

async def add_credits(user_id, amount):
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("UPDATE users SET credits=credits+? WHERE user_id=?", (amount, user_id))
        await db.commit()

async def create_promo(code, credits, max_uses):
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("INSERT OR REPLACE INTO promos(code,credits,max_uses,uses,active) VALUES(?,?,?,0,1)",
                         (code.upper(), credits, max_uses))
        await db.commit()

async def redeem_promo(user_id, code):
    code = code.upper()
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        cur = await db.execute("SELECT * FROM promos WHERE code=? AND active=1", (code,))
        promo = await cur.fetchone()
        if not promo or promo["uses"] >= promo["max_uses"]:
            return "invalid"
        try:
            await db.execute("INSERT INTO promo_uses(user_id,code) VALUES(?,?)", (user_id, code))
        except aiosqlite.IntegrityError:
            return "used"
        await db.execute("UPDATE promos SET uses=uses+1 WHERE code=?", (code,))
        await db.execute("UPDATE users SET credits=credits+? WHERE user_id=?", (promo["credits"], user_id))
        await db.commit()
        return promo["credits"]

async def log_search(user_id, query, count):
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("INSERT INTO searches(user_id,query,result_count) VALUES(?,?,?)",
                         (user_id, query, count))
        await db.commit()

async def stats():
    async with aiosqlite.connect(DB_PATH) as db:
        u = (await (await db.execute("SELECT COUNT(*) FROM users")).fetchone())[0]
        s = (await (await db.execute("SELECT COUNT(*) FROM searches")).fetchone())[0]
        r = (await (await db.execute("SELECT COUNT(*) FROM referrals")).fetchone())[0]
        return u, s, r
