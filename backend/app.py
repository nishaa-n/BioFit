import os, json, secrets, re, sqlite3, time
from pathlib import Path
from functools import wraps
from datetime import timedelta
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError
from flask import Flask, request, jsonify, session, send_from_directory
from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.exceptions import HTTPException
from database import ROOT, get_db, init_db, close_db
from services.food_service import foods, analyze_items, analyze_text, number
from services.search_service import search_foods
from services.external_foods import barcode_product,usda_search,import_product
from services.analytics_service import overview, meal_rows, now, day
from recommendation.engine import EXERCISES, ACTIVITY, recommend, hydration, videos, suggestions
from services.upload_analysis import analyze_upload, status as upload_status, AnalysisUnavailable
from services.catalogue_service import hierarchy
from services.nutrition_service import resolve_food,candidates as nutrition_candidates
DEFAULT_PROFILE={'age':25,'gender':'Prefer not to say','height':170,'weight':70,'activity_level':'Lightly Active','fitness_goal':'General Fitness','intensity':'Moderate','diet':'Vegetarian','allergies':'','restrictions':'','timezone':'Asia/Kolkata','complete':False}
DEFAULT_SETTINGS={'theme':'light','units':'Metric','notifications':True,'video_consent':False,'water_reminders':True}

def create_app(test_config=None):
    app=Flask(__name__,static_folder=None)
    dbpath=os.environ.get('DATABASE_PATH',str(ROOT/'database/fitness.sqlite3'))
    Path(dbpath).parent.mkdir(parents=True,exist_ok=True)
    secret=os.environ.get('SECRET_KEY')
    if not secret:
        keyfile=ROOT/'database/.session-key'
        if not keyfile.exists():
            try:
                with open(keyfile,'x') as f: f.write(secrets.token_hex(32))
                keyfile.chmod(0o600)
            except FileExistsError: pass
        secret=keyfile.read_text().strip()
    app.config.update(SECRET_KEY=secret,DATABASE=dbpath,MAX_CONTENT_LENGTH=8*1024*1024,SESSION_COOKIE_HTTPONLY=True,SESSION_COOKIE_SAMESITE='Lax',SESSION_COOKIE_SECURE=os.environ.get('COOKIE_SECURE')=='1',PERMANENT_SESSION_LIFETIME=timedelta(days=7))
    if test_config: app.config.update(test_config)
    app.teardown_appcontext(close_db)
    with app.app_context(): init_db()
    attempts={}
    def profile():
        row=get_db().execute('SELECT data FROM user_profiles WHERE user_id=?',(session['uid'],)).fetchone()
        return {**DEFAULT_PROFILE,'exercise_preference':'Any','exercise_equipment':'Any','exercise_limitations':'',**json.loads(row['data'])}
    def settings(): return {**DEFAULT_SETTINGS,**json.loads(get_db().execute('SELECT data FROM settings WHERE user_id=?',(session['uid'],)).fetchone()['data'])}
    def body():
        data=request.get_json(silent=True)
        if not isinstance(data,dict): raise ValueError('Send a JSON object.')
        return data
    def protected(fn):
        @wraps(fn)
        def wrapped(*args,**kwargs):
            user=get_db().execute('SELECT session_version FROM users WHERE id=?',(session.get('uid'),)).fetchone()
            if not user or user['session_version']!=session.get('version'): return jsonify(error='Please sign in.'),401
            return fn(*args,**kwargs)
        return wrapped
    @app.before_request
    def csrf_guard():
        if request.path.startswith('/api/') and request.method in ['POST','PUT','DELETE','PATCH']:
            token=session.get('csrf')
            if not token or not secrets.compare_digest(token,request.headers.get('X-CSRF-Token','')): return jsonify(error='Session expired. Refresh the page and try again.'),403
        if request.path in ['/api/login','/api/register'] and request.method=='POST':
            key=request.remote_addr; current=time.monotonic()
            attempts[key]=[t for t in attempts.get(key,[]) if current-t<300]
            if len(attempts[key])>=30: return jsonify(error='Too many attempts. Try again in five minutes.'),429
            attempts[key].append(current)
    @app.after_request
    def headers(response):
        response.headers['X-Content-Type-Options']='nosniff'
        response.headers['Referrer-Policy']='strict-origin-when-cross-origin'
        response.headers['X-Frame-Options']='DENY'
        response.headers['Content-Security-Policy']="default-src 'self'; script-src 'self' https://www.youtube.com https://www.youtube-nocookie.com; style-src 'self' 'unsafe-inline'; img-src 'self' data: blob:; connect-src 'self'; frame-src https://www.youtube-nocookie.com https://www.youtube.com; object-src 'none'; base-uri 'self'; frame-ancestors 'none'"
        if request.path.startswith('/api/'): response.headers['Cache-Control']='no-store'
        return response
    @app.errorhandler(ValueError)
    def bad_input(error): return jsonify(error=str(error)),400
    @app.errorhandler(HTTPException)
    def http_error(error): return jsonify(error='Upload exceeds the 8 MB limit.' if error.code==413 else error.description),error.code
    @app.errorhandler(AnalysisUnavailable)
    def analysis_error(error): return jsonify(error=str(error)),503
    @app.errorhandler(sqlite3.Error)
    def db_error(error):
        get_db().rollback(); app.logger.exception('Database operation failed')
        return jsonify(error='Unable to save data. Please try again.'),500
    @app.get('/api/session')
    def current_session():
        session.setdefault('csrf',secrets.token_hex(24))
        u=get_db().execute('SELECT id,name,email,session_version FROM users WHERE id=?',(session.get('uid'),)).fetchone()
        valid=u and u['session_version']==session.get('version')
        return jsonify(user={k:u[k] for k in ['id','name','email']} if valid else None,csrf=session['csrf'])
    def validate_password(password):
        if not isinstance(password,str) or not 10<=len(password)<=128: raise ValueError('Use a password between 10 and 128 characters.')
    @app.post('/api/register')
    def register():
        d=body(); name=str(d.get('name','')).strip(); email=str(d.get('email','')).strip().lower(); password=d.get('password','')
        if not 1<=len(name)<=100: raise ValueError('Enter your name (up to 100 characters).')
        if len(email)>254 or not re.fullmatch(r'[^\s@]+@[^\s@]+\.[^\s@]+',email): raise ValueError('Enter a valid email.')
        validate_password(password)
        if password!=d.get('confirm_password'): raise ValueError('Passwords do not match.')
        db=get_db()
        try:
            with db:
                uid=db.execute('INSERT INTO users(name,email,password_hash) VALUES (?,?,?)',(name,email,generate_password_hash(password))).lastrowid
                db.execute('INSERT INTO user_profiles VALUES (?,?)',(uid,json.dumps({**DEFAULT_PROFILE,'name':name})))
                db.execute('INSERT INTO settings VALUES (?,?)',(uid,json.dumps(DEFAULT_SETTINGS)))
        except sqlite3.IntegrityError: return jsonify(error='An account already exists for that email.'),409
        session.clear();session.update(uid=uid,version=1,csrf=secrets.token_hex(24));session.permanent=False
        return jsonify(message='Account created.',user={'id':uid,'name':name,'email':email},csrf=session['csrf']),201
    @app.post('/api/login')
    def login():
        d=body(); u=get_db().execute('SELECT * FROM users WHERE email=?',(str(d.get('email','')).strip().lower(),)).fetchone()
        password=d.get('password','')
        if not isinstance(password,str) or len(password)>128 or not u or not check_password_hash(u['password_hash'],password): return jsonify(error='Email or password is incorrect.'),401
        session.clear(); session.update(uid=u['id'],version=u['session_version'],csrf=secrets.token_hex(24)); session.permanent=d.get('remember') in (True,'on')
        return jsonify(user={'id':u['id'],'name':u['name'],'email':u['email']},csrf=session['csrf'])
    @app.post('/api/logout')
    def logout(): session.clear(); session['csrf']=secrets.token_hex(24); return jsonify(message='Signed out.',csrf=session['csrf'])
    @app.get('/api/profile')
    @protected
    def get_profile(): return jsonify(profile())
    @app.put('/api/profile')
    @protected
    def save_profile():
        d=body(); p=profile()
        for k,lo,hi in [('age',18,100),('height',100,230),('weight',30,300)]: p[k]=number(d.get(k,p[k]),k.title(),lo,hi)
        choices={'gender':['Male','Female','Prefer not to say'],'activity_level':list(ACTIVITY),'fitness_goal':['Weight Loss','Weight Maintenance','Muscle Gain','General Fitness'],'intensity':['Low','Moderate','High'],'diet':['Vegetarian','Non-Vegetarian','Vegan','Eggetarian','Other']}
        for key,values in choices.items():
            if d.get(key,p[key]) not in values: raise ValueError(f'Invalid {key}.')
            p[key]=d.get(key,p[key])
        for key in ['name','allergies','restrictions','timezone']:
            p[key]=str(d.get(key,p[key])).strip()
            if len(p[key])>500: raise ValueError(f'{key} is too long.')
        for key,values in [('exercise_preference',['Any','Cardio','Strength','Yoga','Flexibility','Low Impact']),('exercise_equipment',['Any','None'])]:
            value=d.get(key,p[key])
            if value not in values:raise ValueError('Invalid '+key)
            p[key]=value
        p['exercise_limitations']=str(d.get('exercise_limitations',p['exercise_limitations'])).strip()[:500]
        if not p['name']: raise ValueError('Enter your name.')
        try: ZoneInfo(p['timezone'])
        except (ZoneInfoNotFoundError,ValueError): raise ValueError('Choose a valid IANA timezone, such as Asia/Kolkata.')
        p['complete']=True
        with get_db():
            get_db().execute('UPDATE user_profiles SET data=? WHERE user_id=?',(json.dumps(p),session['uid']))
            get_db().execute('UPDATE users SET name=? WHERE id=?',(p['name'],session['uid']))
        return jsonify(p)
    @app.route('/api/settings',methods=['GET','PUT'])
    @protected
    def account_settings():
        s=settings()
        if request.method=='PUT':
            d=body()
            for key,valid in [('theme',['light','dark']),('units',['Metric','Imperial']),('notifications',[True,False]),('video_consent',[True,False]),('water_reminders',[True,False])]:
                if key in d:
                    if key in ['notifications','video_consent','water_reminders'] and not isinstance(d[key],bool): raise ValueError('Invalid boolean setting.')
                    if d[key] not in valid: raise ValueError('Invalid setting.')
                    s[key]=d[key]
                    if key=='water_reminders':
                        with get_db():get_db().execute('DELETE FROM water_reminders WHERE user_id=?',(session['uid'],))
            with get_db(): get_db().execute('UPDATE settings SET data=? WHERE user_id=?',(json.dumps(s),session['uid']))
        return jsonify(s)
    @app.get('/api/foods')
    @protected
    def food_catalog(): return jsonify(search_foods(request.args) if request.args else foods())
    @app.get('/api/foods/barcode/<code>')
    @protected
    def barcode_lookup(code): return jsonify(barcode_product(code))
    @app.post('/api/foods/barcode/<code>')
    @protected
    def barcode_import(code): return jsonify(import_product(code))
    @app.get('/api/foods/external')
    @protected
    def live_usda_search(): return jsonify(usda_search(request.args.get('q','')))
    @app.get('/api/foods/<int:food_id>/nutrition-candidates')
    @protected
    def source_candidates(food_id):
        food=resolve_food(food_id)
        return jsonify(food_id=food_id,local_candidates=nutrition_candidates(food),live_provider_available=bool(os.environ.get('USDA_API_KEY')))
    @app.post('/api/foods/<int:food_id>/nutrition')
    @protected
    def source_link(food_id):
        from services.catalogue_service import enrich as enrich_food
        return jsonify(enrich_food(resolve_food(food_id,body().get('fdc_id'))))
    def enrich(a,p):
        o=overview(session['uid'],p)
        context={**a['nutrition'],'nutrition_coverage':a['nutrition_coverage'],'calories_complete':a['calories_complete']}
        completed=[r['exercise_id'] for r in o['exercise_records'] if r['created_at'][:10]==day(p)]
        a['recommendations']=recommend(p,context,o['today']['minutes'],daily_context=o['today'],completed_ids=completed)[:4]
        a['recommendations_status']='Ready' if a['calories_complete'] else 'General profile-based activities shown while meal nutrition is incomplete.'
        a['hydration']=hydration(p,a['nutrition'],o['today']['minutes'])
        a['intake_context']={'meal_calories':a['nutrition']['calories'],'meal_calories_complete':a['calories_complete'],'logged_daily_calories':o['today']['calories'],'logged_daily_calories_complete':o['today']['calories_complete'],'daily_target':o['calorie_goal'],'recorded_intake_only':True}
        return a
    @app.get('/api/food/hierarchy')
    @app.get('/api/foods/hierarchy')
    @protected
    def food_hierarchy(): return jsonify(hierarchy(foods()))

    @app.post('/api/food/analyze')
    @protected
    def analyze():
        d=body(); return jsonify(enrich(analyze_items(d['items']) if 'items' in d else analyze_text(d.get('text','')),profile()))
    @app.post('/api/food/upload')
    @protected
    def upload(): return jsonify(analyze_upload(request.files.get('image'), foods()))
    @app.get('/api/food/upload-status')
    @protected
    def upload_configuration(): return jsonify(upload_status())
    @app.post('/api/food/analyze-upload')
    @protected
    def model_upload():
        return jsonify(analyze_upload(request.files.get('file'),foods()))

    @app.route('/api/meals',methods=['GET','POST'])
    @protected
    def meals():
        if request.method=='GET':
            rows=meal_rows(session['uid']); query=request.args.get('food','').lower(); date=request.args.get('date','')
            lo=number(request.args.get('min_calories',0),'Minimum calories',0,100000); hi=number(request.args.get('max_calories',100000),'Maximum calories',0,100000)
            return jsonify([r for r in rows if query in r['name'].lower() and (not date or r['created_at'][:10]==date) and ((r['nutrition'].get('calories') is None and not any(k in request.args for k in ('min_calories','max_calories'))) or (r['nutrition'].get('calories') is not None and lo<=r['nutrition']['calories']<=hi))])
        d=body(); a=enrich(analyze_items(d.get('items')),profile()); meal_type=d.get('meal_type','Meal')
        if meal_type not in ['Breakfast','Lunch','Dinner','Snack','Meal']: raise ValueError('Choose a meal type.')
        db=get_db()
        with db:
            mid=db.execute('INSERT INTO meals(user_id,name,created_at,meal_type) VALUES (?,?,?,?)',(session['uid'],a['name'],now(profile()),meal_type)).lastrowid
            for i in a['items']: db.execute('INSERT INTO meal_items(meal_id,food_id,quantity,unit,multiplier) VALUES (?,?,?,?,?)',(mid,i['food_id'],i['quantity'],i['unit'],i['multiplier']))
            db.execute('INSERT INTO nutrition_records VALUES (?,?)',(mid,json.dumps({k:a[k] for k in ('nutrition','items','nutrition_coverage','calories_complete','nutrition_complete','missing_nutrients','co2e','environmental_missing','method')})))
            db.execute('INSERT INTO environmental_records VALUES (?,?)',(mid,a['co2e']))
            db.execute('INSERT INTO recommendations(user_id,meal_id,data) VALUES (?,?,?)',(session['uid'],mid,json.dumps({'recommendations':a['recommendations'],'hydration':a['hydration']})))
        return jsonify(id=mid,message='Meal successfully added to history.'),201
    @app.route('/api/meals/<int:mid>',methods=['GET','DELETE'])
    @protected
    def meal(mid):
        found=next((m for m in meal_rows(session['uid']) if m['id']==mid),None)
        if not found: return jsonify(error='Meal not found.'),404
        if request.method=='DELETE':
            with get_db(): get_db().execute('DELETE FROM meals WHERE id=? AND user_id=?',(mid,session['uid']))
            return jsonify(message='Meal deleted.')
        rec=get_db().execute('SELECT data FROM recommendations WHERE meal_id=? AND user_id=?',(mid,session['uid'])).fetchone()
        if rec: found.update(json.loads(rec['data']))
        return jsonify(found)
    @app.get('/api/nutrition/<int:mid>')
    @protected
    def nutrition(mid):
        row=get_db().execute('SELECT n.data FROM nutrition_records n JOIN meals m ON m.id=n.meal_id WHERE m.id=? AND m.user_id=?',(mid,session['uid'])).fetchone()
        return (jsonify(json.loads(row['data'])) if row else (jsonify(error='Meal not found.'),404))
    @app.get('/api/exercises')
    @protected
    def exercises():
        p=profile(); category=request.args.get('category')
        return jsonify([{**e,'calories_per_minute':round(e['met']*p['weight']/60,2),'weight':p['weight'],'minutes':20,'calories':round(e['met']*p['weight']/3,1),'videos':videos(e)} for e in EXERCISES if not category or e['category']==category])
    @app.get('/api/exercises/recommendations')
    @protected
    def exercise_recommendations():
        p=profile(); o=overview(session['uid'],p)
        records=recommend(p,o['today'],o['today']['minutes'],intake_basis='daily',daily_context=o['today'],completed_ids=[r['exercise_id'] for r in o['exercise_records'] if r['created_at'][:10]==day(p)])[:6]
        for e in records:e['whole_meal_calories']=None;e['intake_basis']='daily recorded intake';e['logged_daily_calories']=o['today']['calories']
        return jsonify(records)
    @app.get('/api/exercises/<int:eid>')
    @app.get('/api/exercises/<int:eid>/videos')
    @protected
    def exercise(eid):
        e=next((e for e in EXERCISES if e['id']==eid),None)
        if not e: return jsonify(error='Exercise not found.'),404
        return jsonify(videos(e) if request.path.endswith('/videos') else {**e,'videos':videos(e)})
    @app.post('/api/exercise-records')
    @protected
    def log_exercise():
        d=body(); e=next((e for e in EXERCISES if e['id']==d.get('exercise_id')),None)
        if not e: raise ValueError('Choose an exercise.')
        minutes=number(d.get('minutes'),'Minutes',1,240); calories=round(e['met']*profile()['weight']*minutes/60,1)
        with get_db(): rid=get_db().execute('INSERT INTO exercise_records(user_id,exercise_id,minutes,calories,created_at) VALUES (?,?,?,?,?)',(session['uid'],e['id'],minutes,calories,now(profile()))).lastrowid
        return jsonify(id=rid,calories=calories),201
    @app.delete('/api/exercise-records/<int:rid>')
    @protected
    def remove_workout(rid):
        with get_db(): row=get_db().execute('DELETE FROM exercise_records WHERE id=? AND user_id=?',(rid,session['uid']))
        return (jsonify(message='Workout deleted.') if row.rowcount else (jsonify(error='Workout not found.'),404))
    @app.route('/api/water/reminder',methods=['GET','POST'])
    @protected
    def water_reminder():
        s=settings();enabled=s['notifications'] and s['water_reminders'];stamp=time.time();db=get_db()
        if not enabled:return jsonify(enabled=False,due=False,reminded=False,interval_minutes=120)
        with db:
            db.execute('INSERT OR IGNORE INTO water_reminders(user_id,next_due) VALUES (?,?)',(session['uid'],stamp+7200))
            reminded=False
            if request.method=='POST':
                reminded=db.execute('UPDATE water_reminders SET next_due=? WHERE user_id=? AND next_due<=?',(stamp+7200,session['uid'],stamp)).rowcount==1
        next_due=db.execute('SELECT next_due FROM water_reminders WHERE user_id=?',(session['uid'],)).fetchone()['next_due']
        return jsonify(enabled=True,due=next_due<=stamp,reminded=reminded,next_due=next_due,interval_minutes=120)

    @app.route('/api/water',methods=['GET','POST'])
    @protected
    def water():
        if request.method=='POST':
            amount=round(number(body().get('amount'),'Water amount',1,3000))
            with get_db():
                get_db().execute('INSERT INTO water_logs(user_id,amount,created_at) VALUES (?,?,?)',(session['uid'],amount,now(profile())))
                get_db().execute('INSERT INTO water_reminders(user_id,next_due) VALUES (?,?) ON CONFLICT(user_id) DO UPDATE SET next_due=excluded.next_due',(session['uid'],time.time()+7200))
        o=overview(session['uid'],profile()); return jsonify(total=o['today']['water'],**o['hydration'],logs=o['water_logs'])
    @app.delete('/api/water/<int:wid>')
    @protected
    def delete_water(wid):
        with get_db(): row=get_db().execute('DELETE FROM water_logs WHERE id=? AND user_id=?',(wid,session['uid']))
        return (jsonify(message='Water entry deleted.') if row.rowcount else (jsonify(error='Water entry not found.'),404))
    @app.get('/api/analytics')
    @protected
    def analytics(): return jsonify(overview(session['uid'],profile()))
    @app.get('/api/suggestions')
    @protected
    def meal_suggestions():
        variation=int(number(request.args.get('variation',0),'Meal variation',0,1000000))
        return jsonify(suggestions(profile(),meal_rows(session['uid']),variation))
    @app.get('/api/environmental-impact')
    @protected
    def environmental():
        o=overview(session['uid'],profile())
        alternatives=[{'meal':m['name'],'co2e':m['co2e'],'suggestion':'Compare a dal, tofu or bean-based meal that fits your dietary preferences and allergies.'} for m in o['meals'] if m.get('co2e') is not None and m['co2e']>.8][:5]
        return jsonify(incomplete=o['today']['environmental_missing'],today=o['today']['co2e'],weekly=o['weekly']['co2e'],monthly=o['monthly']['co2e'],days=o['days'],meals=o['meals'],alternatives=alternatives)
    @app.get('/api/notifications')
    @protected
    def notifications():
        if not settings()['notifications']: return jsonify([])
        p=profile(); o=overview(session['uid'],p); t=o['today']; messages=[]
        if not t['meals']: messages.append(('meal','No meals logged today. Add your first meal to start tracking.'))
        if t['calories_complete'] and t['calories'] is not None and t['calories']>=o['calorie_goal']*.9: messages.append(('calories','You are close to or above your estimated daily calorie target.'))
        if t['water']<o['hydration']['goal']: messages.append(('water',f"You have logged {round(t['water']/o['hydration']['goal']*100)}% of your water goal. Consider a glass of water."))
        if t['meals'] and t['nutrition_coverage']['protein']['complete'] and t['protein'] is not None and o['averages']['protein'] is not None and t['protein']<o['averages']['protein']*.75: messages.append(('protein','Logged protein is below your recent daily average; there is still time to add a protein source.'))
        db=get_db()
        with db:
            for kind,message in messages: db.execute('INSERT INTO notifications(user_id,day,kind,message) VALUES (?,?,?,?) ON CONFLICT(user_id,day,kind) DO UPDATE SET message=excluded.message',(session['uid'],day(p),kind,message))
        active={k for k,m in messages}
        return jsonify([dict(r) for r in db.execute('SELECT * FROM notifications WHERE user_id=? AND day=? AND dismissed=0',(session['uid'],day(p))) if r['kind'] in active])
    @app.delete('/api/notifications/<int:nid>')
    @protected
    def dismiss(nid):
        with get_db(): get_db().execute('UPDATE notifications SET dismissed=1 WHERE id=? AND user_id=?',(nid,session['uid']))
        return jsonify(message='Dismissed.')
    @app.get('/api/export')
    @protected
    def export(): return jsonify(profile=profile(),settings=settings(),data=overview(session['uid'],profile()))
    @app.delete('/api/account')
    @protected
    def delete_account():
        d=body(); u=get_db().execute('SELECT password_hash FROM users WHERE id=?',(session['uid'],)).fetchone()
        if not isinstance(d.get('password'),str) or not check_password_hash(u['password_hash'],d['password']): return jsonify(error='Password is incorrect.'),400
        with get_db(): get_db().execute('DELETE FROM users WHERE id=?',(session['uid'],))
        session.clear(); return jsonify(message='Account and records deleted.')
    @app.get('/')
    @app.get('/<path:path>')
    def frontend(path=''):
        if path.startswith('api/'): return jsonify(error='Endpoint not found.'),404
        dist=ROOT/'frontend/dist'
        public=ROOT/'frontend/public'
        if path and (public/path).is_file():return send_from_directory(public,path,max_age=86400)
        if path and (dist/path).is_file(): return send_from_directory(dist,path,max_age=86400 if path.startswith('food-images/') else None)
        if path.startswith(('assets/','food-images/','exercise-images/')): return jsonify(error='Asset not found.'),404
        if (dist/'index.html').exists(): return send_from_directory(dist,'index.html')
        return 'Build the frontend with npm run build, or start the Vite dev server on port 5173.',200
    return app

if __name__=='__main__':
    create_app().run(host='127.0.0.1',port=int(os.environ.get('PORT',5001)),debug=False)
