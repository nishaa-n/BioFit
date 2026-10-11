from test_app import app,client,mutate,register
from database import get_db,init_db

def test_registration_authenticates_and_rotates_csrf(client):
 old=client.get('/api/session').json['csrf']
 r=mutate(client,'/api/register',{'name':'New User','email':'new@example.test','password':'secure-password123','confirm_password':'secure-password123'})
 assert r.status_code==201 and 'recovery_code' not in r.json
 assert r.json['csrf']!=old
 assert client.get('/api/session').json['user']['id']==r.json['user']['id']
 assert client.get('/api/analytics').status_code==200
 assert client.get('/api/session').json['user']['email']=='new@example.test'
 assert 'Expires=' not in r.headers['Set-Cookie']

def test_failed_and_duplicate_registration_do_not_authenticate(app,client):
 bad=mutate(client,'/api/register',{'name':'New User','email':'new@example.test','password':'secure-password123','confirm_password':'different123'})
 assert bad.status_code==400 and client.get('/api/session').json['user'] is None
 register(client)
 mutate(client,'/api/logout')
 duplicate=mutate(client,'/api/register',{'name':'Other','email':'a@example.com','password':'secure-password123','confirm_password':'secure-password123'})
 assert duplicate.status_code==409 and client.get('/api/session').json['user'] is None
 with app.app_context():assert get_db().execute('SELECT COUNT(*) FROM users').fetchone()[0]==1

def test_remember_session_and_recovery_column_migration(app,client):
 register(client)
 with app.app_context():
  db=get_db();before=dict(db.execute('SELECT * FROM users').fetchone())
  db.execute("ALTER TABLE users ADD COLUMN recovery_hash TEXT NOT NULL DEFAULT 'obsolete'");db.commit()
  init_db()
  assert dict(db.execute('SELECT * FROM users').fetchone())==before
  assert not db.execute('PRAGMA foreign_key_check').fetchall()
 mutate(client,'/api/logout')
 response=mutate(client,'/api/login',{'email':'a@example.com','password':'good-password-123','remember':True})
 assert response.status_code==200 and 'Expires=' in response.headers['Set-Cookie']
 assert client.get('/api/analytics').status_code==200
