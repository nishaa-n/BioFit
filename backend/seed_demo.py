"""Optional, isolated demo account; never inserts records into other users."""
import json, os, secrets
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo
from werkzeug.security import generate_password_hash
from app import create_app, DEFAULT_PROFILE, DEFAULT_SETTINGS
from database import get_db
from services.food_service import analyze_text
from recommendation.engine import recommend, hydration

def seed():
    app=create_app()
    with app.app_context():
        db=get_db(); email='demo@example.test'
        if db.execute('SELECT 1 FROM users WHERE email=?',(email,)).fetchone():
            print('Demo account already exists; no records changed.'); return
        password=os.environ.get('DEMO_PASSWORD','Demo-Fitness-2026')
        p={**DEFAULT_PROFILE,'name':'Demo Explorer','complete':True,'activity_level':'Moderately Active'}
        with db:
            uid=db.execute('INSERT INTO users(name,email,password_hash) VALUES (?,?,?)',(p['name'],email,generate_password_hash(password))).lastrowid
            db.execute('INSERT INTO user_profiles VALUES (?,?)',(uid,json.dumps(p)))
            db.execute('INSERT INTO settings VALUES (?,?)',(uid,json.dumps(DEFAULT_SETTINGS)))
            for ago in range(7):
                date=(datetime.now(ZoneInfo("Asia/Kolkata"))-timedelta(days=ago)).strftime('%Y-%m-%d')
                for text,slot,hour in [('2 idlis with sambar','Breakfast',8),('1 cup rice with dal and vegetable curry','Lunch',13),('1 banana','Snack',16)]:
                    a=analyze_text(text); mid=db.execute('INSERT INTO meals(user_id,name,created_at,meal_type) VALUES (?,?,?,?)',(uid,a['name'],f'{date}T{hour:02}:00:00+05:30',slot)).lastrowid
                    for i in a['items']:db.execute('INSERT INTO meal_items(meal_id,food_id,quantity,unit,multiplier) VALUES (?,?,?,?,?)',(mid,i['food_id'],i['quantity'],i['unit'],i['multiplier']))
                    db.execute('INSERT INTO nutrition_records VALUES (?,?)',(mid,json.dumps({'items':a['items'],'nutrition':a['nutrition']})))
                    db.execute('INSERT INTO environmental_records VALUES (?,?)',(mid,a['co2e']))
                    db.execute('INSERT INTO recommendations(user_id,meal_id,data) VALUES (?,?,?)',(uid,mid,json.dumps({'recommendations':recommend(p,a['nutrition'])[:4],'hydration':hydration(p,a['nutrition'],0)})))
                db.execute('INSERT INTO water_logs(user_id,amount,created_at) VALUES (?,?,?)',(uid,1000+ago*100,f'{date}T12:00:00+05:30'))
                db.execute('INSERT INTO exercise_records(user_id,exercise_id,minutes,calories,created_at) VALUES (?,?,?,?,?)',(uid,1,20+ago,round(3*70*(20+ago)/60,1),f'{date}T07:00:00+05:30'))
        print('Isolated DEMO account created: demo@example.test')
        print('Password comes from DEMO_PASSWORD (default: Demo-Fitness-2026). Use only locally.')
if __name__=='__main__': seed()
