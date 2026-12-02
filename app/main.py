import base64, json, os, secrets, sqlite3, subprocess, time
from datetime import datetime, timezone
from pathlib import Path
import jwt, qrcode
from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.responses import FileResponse, PlainTextResponse
from pydantic import BaseModel

APP=os.getenv('APP_NAME','NeroPanel V2Ray'); DB=os.getenv('DB_PATH','/app/data/neropanel.db'); CFG=os.getenv('XRAY_CONFIG','/app/xray/config.json'); BIN=os.getenv('XRAY_BINARY','/usr/local/bin/xray'); JWT=os.getenv('JWT_SECRET','change-me'); ADMIN=os.getenv('ADMIN_USERNAME','admin'); PASS=os.getenv('ADMIN_PASSWORD','change-this-password')
app=FastAPI(title=APP,version='1.0.0')
class Login(BaseModel): username:str; password:str
class UserIn(BaseModel): name:str; email:str|None=None; limit_gb:float|None=None; expires_at:str|None=None
class UserPatch(BaseModel): name:str|None=None; email:str|None=None; enabled:bool|None=None; limit_gb:float|None=None; expires_at:str|None=None

def conn():
 c=sqlite3.connect(DB); c.row_factory=sqlite3.Row; return c

def init():
 Path(DB).parent.mkdir(parents=True,exist_ok=True); Path(CFG).parent.mkdir(parents=True,exist_ok=True)
 c=conn(); c.executescript('''CREATE TABLE IF NOT EXISTS users(id INTEGER PRIMARY KEY AUTOINCREMENT,name TEXT NOT NULL,email TEXT,uuid TEXT UNIQUE NOT NULL,sub_token TEXT UNIQUE NOT NULL,enabled INTEGER NOT NULL DEFAULT 1,limit_gb REAL,expires_at TEXT,created_at TEXT NOT NULL); CREATE TABLE IF NOT EXISTS settings(key TEXT PRIMARY KEY,value TEXT NOT NULL);''')
 d={'listen_port':'443','server_address':'example.com','server_name':'www.microsoft.com','public_key':'','short_id':'','private_key':''}
 for k,v in d.items(): c.execute('INSERT OR IGNORE INTO settings VALUES(?,?)',(k,v))
 c.commit(); c.close()

def settings():
 c=conn(); x={r['key']:r['value'] for r in c.execute('SELECT key,value FROM settings')}; c.close(); return x

def auth(r):
 t=r.cookies.get('np_token')
 if not t: raise HTTPException(401,'Authentication required')
 try: jwt.decode(t,JWT,algorithms=['HS256'])
 except: raise HTTPException(401,'Invalid session')

def cfg():
 s=settings(); c=conn(); us=c.execute('SELECT * FROM users WHERE enabled=1').fetchall(); c.close()
 return {'log':{'loglevel':'warning'},'inbounds':[{'listen':'0.0.0.0','port':int(s['listen_port']),'protocol':'vless','settings':{'clients':[{'id':u['uuid'],'email':u['email'] or u['name'],'flow':'xtls-rprx-vision'} for u in us],'decryption':'none'},'streamSettings':{'network':'tcp','security':'reality','realitySettings':{'show':False,'dest':s['server_name']+':443','xver':0,'serverNames':[s['server_name']],'privateKey':s['private_key'],'shortIds':[s['short_id']] if s['short_id'] else []}}}], 'outbounds':[{'protocol':'freedom','tag':'direct'},{'protocol':'blackhole','tag':'blocked'}]}

def write_cfg():
 Path(CFG).write_text(json.dumps(cfg(),indent=2),encoding='utf8')

def check():
 try:
  p=subprocess.run([BIN,'run','-test','-config',CFG],capture_output=True,text=True,timeout=10); return p.returncode==0,(p.stderr or p.stdout)[-1000:]
 except Exception as e:return False,str(e)

@app.on_event('startup')
def startup(): init(); write_cfg()
@app.get('/health')
def health(): return {'ok':True,'service':APP,'time':datetime.now(timezone.utc).isoformat()}
@app.get('/')
def index(): return FileResponse('app/templates/index.html')
@app.get('/static/{path:path}')
def static(path): return FileResponse('app/static/'+path)
@app.post('/api/login')
def login(x:Login,res:Response):
 if not (secrets.compare_digest(x.username,ADMIN) and secrets.compare_digest(x.password,PASS)): raise HTTPException(401,'Wrong username or password')
 res.set_cookie('np_token',jwt.encode({'sub':ADMIN,'iat':int(time.time())},JWT,algorithm='HS256'),httponly=True,samesite='lax',max_age=86400); return {'ok':True}
@app.post('/api/logout')
def logout(res:Response): res.delete_cookie('np_token'); return {'ok':True}
@app.get('/api/status')
def status(r:Request):
 auth(r); c=conn(); total=c.execute('SELECT COUNT(*) n FROM users').fetchone()['n']; active=c.execute('SELECT COUNT(*) n FROM users WHERE enabled=1').fetchone()['n']; c.close(); ok,msg=check(); return {'users':total,'active':active,'xray_valid':ok,'message':msg}
@app.get('/api/users')
def users(r:Request): auth(r); c=conn(); a=[dict(x) for x in c.execute('SELECT * FROM users ORDER BY id DESC')]; c.close(); return a
@app.post('/api/users')
def add(x:UserIn,r:Request):
 auth(r); uid=secrets.token_hex(16); token=secrets.token_urlsafe(24); now=datetime.now(timezone.utc).isoformat(); c=conn(); c.execute('INSERT INTO users(name,email,uuid,sub_token,limit_gb,expires_at,created_at) VALUES(?,?,?,?,?,?,?)',(x.name,x.email,uid,token,x.limit_gb,x.expires_at,now)); c.commit(); row=c.execute('SELECT * FROM users WHERE uuid=?',(uid,)).fetchone(); c.close(); write_cfg(); return dict(row)
@app.patch('/api/users/{id}')
def patch(id:int,x:UserPatch,r:Request):
 auth(r); d={k:v for k,v in x.model_dump().items() if v is not None};
 if not d: raise HTTPException(400,'No changes')
 c=conn();
 for k,v in d.items(): c.execute(f'UPDATE users SET {k}=? WHERE id=?',(int(v) if isinstance(v,bool) else v,id))
 c.commit(); row=c.execute('SELECT * FROM users WHERE id=?',(id,)).fetchone(); c.close(); write_cfg(); return dict(row) if row else (_ for _ in ()).throw(HTTPException(404,'Not found'))
@app.delete('/api/users/{id}')
def delete(id:int,r:Request): auth(r); c=conn(); c.execute('DELETE FROM users WHERE id=?',(id,)); c.commit(); c.close(); write_cfg(); return {'ok':True}
@app.get('/api/settings')
def get_settings(r:Request): auth(r); return settings()
@app.post('/api/settings')
def set_settings(x:dict,r:Request):
 auth(r); allowed={'listen_port','server_address','server_name','public_key','short_id','private_key'}; c=conn();
 for k,v in x.items():
  if k in allowed:c.execute('INSERT INTO settings(key,value) VALUES(?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value',(k,str(v)))
 c.commit(); c.close(); write_cfg(); return {'ok':True}
@app.get('/api/qr/{id}')
def qr(id:int,r:Request):
 auth(r); c=conn(); u=c.execute('SELECT * FROM users WHERE id=?',(id,)).fetchone(); c.close();
 if not u: raise HTTPException(404,'Not found')
 s=settings(); link=f"vless://{u['uuid']}@{s['server_address']}:{s['listen_port']}?type=tcp&security=reality&sni={s['server_name']}&fp=chrome&pbk={s['public_key']}&sid={s['short_id']}&flow=xtls-rprx-vision#{u['name']}"; import io; b=io.BytesIO(); qrcode.make(link).save(b,'PNG'); return Response(b.getvalue(),media_type='image/png')
@app.get('/sub/{token}')
def sub(token:str):
 c=conn(); u=c.execute('SELECT * FROM users WHERE sub_token=? AND enabled=1',(token,)).fetchone(); c.close();
 if not u: raise HTTPException(404,'Not found')
 s=settings(); link=f"vless://{u['uuid']}@{s['server_address']}:{s['listen_port']}?type=tcp&security=reality&sni={s['server_name']}&fp=chrome&pbk={s['public_key']}&sid={s['short_id']}&flow=xtls-rprx-vision#{u['name']}"; return PlainTextResponse(base64.b64encode(link.encode()).decode())
