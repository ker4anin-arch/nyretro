import os,secrets,json,threading,io,socket,time
from pathlib import Path
from flask import Flask,request,session,abort,send_file,send_from_directory,redirect,jsonify
import qrcode
from waitress import serve
os.chdir(Path(__file__).parent)
app=Flask(__name__,static_folder=None)
app.config.update(MAX_CONTENT_LENGTH=8192,SESSION_COOKIE_SAMESITE='Strict')
app.secret_key=secrets.token_hex(32)
pin=os.getenv('ADMIN_PIN') or str(secrets.randbelow(90000000)+10000000)
token=secrets.token_urlsafe(12)
deck=json.loads(Path('deck.json').read_text())
slides=deck['slides']
lock=threading.RLock()
file=Path(os.getenv('STATE','session.json'))
db=json.loads(file.read_text()) if file.exists() else dict(i=0,answers={},votes={},users={},closed=[],rev=0)
online={}
def save():
 tmp=file.with_suffix('.tmp')
 tmp.write_text(json.dumps(db,ensure_ascii=False))
 tmp.replace(file)
def admin():
 if not session.get('admin'):abort(403)
def auth():
 if not session.get('admin') and not session.get('uid'):abort(403)
@app.after_request
def headers(r):
 r.headers['Cache-Control']='private, max-age=3600' if request.path.startswith('/media/') else 'no-store'
 r.headers['Referrer-Policy']='no-referrer'
 return r
@app.route('/')
def home():return redirect('/screen')
@app.route('/join')
def join():
 if request.args.get('key')==token:
  session.setdefault('uid',secrets.token_hex(16))
  return redirect('/join')
 auth()
 return send_file('phone.html')
@app.route('/screen',methods=['GET','POST'])
@app.route('/admin',methods=['GET','POST'])
def page():
 if request.method=='POST' and secrets.compare_digest(request.form.get('pin','').encode(),pin.encode()):
  session['admin']=True
  return redirect(request.path)
 if not session.get('admin'):
  return """<!doctype html><meta name=viewport content="width=device-width,initial-scale=1"><body style="background:#07251e;color:wheat;text-align:center;padding-top:20vh"><h1>Болото · 2026</h1><form method=post><input style="padding:14px" type=password required name=pin placeholder="Код ведущего"><button style="padding:14px">Войти</button></form>"""
 return send_file('screen.html' if request.path=='/screen' else 'phone.html')
@app.get('/media/<name>')
def media(name):
 admin()
 return send_from_directory('media',name)
@app.get('/deck')
def data():
 admin()
 return deck
@app.get('/qr')
def qr():
 admin()
 b=io.BytesIO()
 qrcode.make(url+'/join?key='+token).save(b,format='PNG')
 return app.response_class(b.getvalue(),mimetype='image/png')
def options(i):
 k=slides[i]['kind']
 if k=='law':return deck['laws']
 if k=='vote':return [r['body'] for r in db['answers'].get(str(i-1),[]) if r['ok']]
 return []
def results(i):
 opts=options(i)
 v=list(db['votes'].get(str(i),{}).values())
 return sorted([[s,v.count(j)] for j,s in enumerate(opts)],key=lambda x:-x[1])
@app.get('/state')
def state():
 auth()
 with lock:
  u=session.get('uid')
  if u:online[u]=time.time()
  i=db['i'];s=slides[i];k=s['kind'];j=str(i)
  a=db['answers'].get(j,[])
  out=dict(signal=db.get('signal',''),i=i,rev=db['rev'],closed=j in db['closed'],s=s,options=options(i),registered=u in db['users'],voted=u in db['votes'].get(j,{}),names=deck['names'] if k=='thanks' else [deck['names'][p] for p in (4,17,15)] if k=='wish' else [])
  if session.get('admin'):
   out.update(rows=a,counts=results(i-1 if k=='result' else i),online=[n for key,n in db['users'].items() if time.time()-online.get(key,0)<12])
  return out
@app.post('/do')
def action():
 auth()
 x=request.get_json();op=x['op'];u=session.get('uid')
 with lock:
  i=db['i'];j=str(i);k=slides[i]['kind']
  if op=='name' and u:
   n=str(x['name']).strip()[:28]
   if not n:abort(400)
   db['users'][u]=n
  elif x.get('i')!=i and op!='go':abort(409)
  elif op=='send' and u in db['users']:
   if j in db['closed'] or k in ('','result','join'):abort(409)
   if k in ('law','vote'):
    v=db['votes'].setdefault(j,{})
    if u in v or x['choice'] not in range(len(options(i))):abort(409)
    v[u]=x['choice']
   else:
    body=str(x['body']).strip()[:170]
    if not body:abort(400)
    to=x.get('to','') if k in ('thanks','wish') else ''
    if to and to not in deck['names']:abort(400)
    db['answers'].setdefault(j,[]).append(dict(body=body,to=to,author='' if k=='anon' else db['users'][u],ok=False))
  else:
   admin()
   if op=='go':
    db['signal']='';db['i']=max(0,min(int(x['target']),len(slides)-1));db['rev']+=1
   elif op=='close':
    if j in db['closed']:db['closed'].remove(j)
    else:db['closed'].append(j)
   elif op=='allow':
    r=db['answers'][j][int(x['id'])]
    r['ok']=not r['ok']
   elif op=='all':
    for r in db['answers'].get(j,[]):r['ok']=True
   elif op in ['skip','repeat']:
    db['rev']+=1
    db['signal']=op
   else:abort(400)
  save()
 return {'ok':True}
@app.get('/export')
def export():
 admin()
 with lock:
  obj=[dict(scene=s['title'],answers=db['answers'].get(str(i),[]),votes=results(i)) for i,s in enumerate(slides) if s['kind']]
  return app.response_class(json.dumps(obj,ensure_ascii=False,indent=2),mimetype='application/json',headers={'Content-Disposition':'attachment; filename=retro.json'})
if __name__=='__main__':
 try:
  with socket.socket(socket.AF_INET,socket.SOCK_DGRAM) as sock:
   sock.connect(('192.0.2.1',80));ip=sock.getsockname()[0]
 except OSError:ip='127.0.0.1'
 url=os.getenv('PUBLIC_URL',f'http://{ip}:8080').rstrip('/')
 print(f'Экран {url}/screen   Пульт {url}/admin',flush=True)
 if not os.getenv('ADMIN_PIN'):print(f'Код {pin}',flush=True)
 serve(app,host=os.getenv('BIND','0.0.0.0'),port=8080,threads=12)
