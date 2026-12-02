from flask import Flask, request, jsonify, send_from_directory, session, abort
from pathlib import Path
import engine, threading, uuid, json, os, secrets, random, subprocess, time
import character_manager as characters
from PIL import Image
BASE=Path(__file__).resolve().parent; OUT=BASE/'outputs'; OUT.mkdir(exist_ok=True); UP=BASE/'mobile_uploads'; UP.mkdir(exist_ok=True); PRO=BASE/'mobile_profiles'; PRO.mkdir(exist_ok=True)
app=Flask(__name__); app.secret_key=secrets.token_bytes(32); app.config.update(MAX_CONTENT_LENGTH=20*1024*1024,SESSION_COOKIE_HTTPONLY=True,SESSION_COOKIE_SAMESITE='Strict')
password=os.environ.get("HAD_PASSWORD") or secrets.token_urlsafe(12); lock=threading.Lock(); stop=threading.Event(); state=dict(busy=False,phase='Sẵn sàng',pct=None,done=0,total=0,images=[])
@app.before_request
def auth():
    if request.path=='/login':return
    if not session.get('ok'):return ('<meta name="viewport" content="width=device-width"><form action="/login" method="post"><h2>HAD AI Studio</h2><input name="password" type="password" placeholder="Mật khẩu trên PC" required><button>Đăng nhập</button></form>',401) if request.path=='/' else abort(401)
    if request.method=='POST' and request.headers.get('X-HAD')!='1':abort(403)
@app.post('/login')
def login():
    if not secrets.compare_digest(request.form.get('password',''),password):abort(403)
    session['ok']=True;return '<script>location.replace("/")</script>'
@app.get('/')
def index():return send_from_directory(BASE,'mobile.html')
@app.get('/models')
def models():
    info=engine.api('/object_info');return jsonify({k:info[n]['input']['required'][p][0] for k,n,p in [('model','CheckpointLoaderSimple','ckpt_name'),('lora','LoraLoader','lora_name'),('sampler','KSampler','sampler_name'),('scheduler','KSampler','scheduler')]})
@app.get('/status')
def status():
    with lock:return jsonify(state)
@app.get('/gpu')
def gpu():
    try:return jsonify(text=subprocess.check_output(['nvidia-smi','--query-gpu=name,temperature.gpu,memory.used,memory.total','--format=csv,noheader'],text=True,timeout=4).strip())
    except Exception:return jsonify(text='Không đọc được GPU')
@app.post('/upload')
def upload():
    f=request.files['image']; name=uuid.uuid4().hex+'.png'; im=Image.open(f.stream); im.thumbnail((4096,4096)); im.convert('RGB').save(UP/name);return jsonify(name=name)
def local(name,folder):
    if not name:return None
    if Path(name).name!=name or not (folder/name).is_file():raise ValueError('Ảnh không hợp lệ')
    return folder/name
@app.get('/gallery')
def gallery():return jsonify([p.name for p in sorted(OUT.glob('*.png'),key=lambda p:p.stat().st_mtime,reverse=True)[:100]])
@app.get('/image/<name>')
def picture(name):return send_from_directory(OUT,name)
@app.get('/metadata/<name>')
def metadata(name):
    if Path(name).name!=name or not name.lower().endswith('.png'):abort(400)
    sidecar=OUT/(Path(name).stem+'.json')
    if not sidecar.is_file():return jsonify(error='Ảnh chưa có metadata'),404
    return jsonify(json.loads(sidecar.read_text(encoding='utf-8')))
@app.get('/profiles')
def profiles():
    names=set(characters.list_profiles())
    # Migrate legacy mobile profiles into the shared PC/iPhone store.
    for old in PRO.glob('*.json'):
        if old.stem not in names:
            try:
                characters.save_profile(old.stem,json.loads(old.read_text(encoding='utf8')))
                names.add(old.stem)
            except Exception:
                pass
    return jsonify(sorted(names))

@app.route('/profile/<name>',methods=['GET','POST'])
def profile(name):
    if not name or len(name)>80 or any(not(c.isalnum() or c in ' _-') for c in name):abort(400)
    try:
        if request.method=='POST':
            if not isinstance(request.json,dict):return jsonify(error='Profile phải là JSON object'),400
            characters.save_profile(name,request.json)
            return jsonify(ok=True,name=name)
        return jsonify(characters.load_profile(name))
    except FileNotFoundError:
        abort(404)
    except Exception as e:
        return jsonify(error=str(e)),400

@app.get('/profile/<name>/versions')
def profile_versions(name):
    try:return jsonify(characters.list_versions(name))
    except Exception as e:return jsonify(error=str(e)),400

@app.post('/profile/<name>/restore')
def profile_restore(name):
    version=(request.json or {}).get('version','')
    try:
        characters.restore_version(name,version)
        return jsonify(ok=True,profile=characters.load_profile(name))
    except Exception as e:return jsonify(error=str(e)),400
@app.post('/stop')
def cancel():stop.set();return jsonify(ok=True)
@app.post('/generate')
def generate():
    c=dict(request.json); defaults=dict(lora='',negative='',width=768,height=1344,count=1,steps=35,cfg=5,seed=-1,sampler='dpmpp_2m_sde',scheduler='karras',denoise=.55,upscale='Không',face_enabled=False,dual=True,identity_base=True,detail=False,angles=False,face_weight=1.,face_v2=1.2,face_lora=.6,face_start=0.,face_end=1.,face_size=768,face_feather=20,detail_steps=25,detail_denoise=.3,lora_strength=.8,lora_enabled=True,smart_negative="",lora_roles={},**{k+s:v for s in ("","2","3") for k,v in (("lora_base","Auto"),("lora_clip",""),("lora_trigger",""))},lora2="",lora3="",lora_strength2=.8,lora_strength3=.8)
    c={**defaults,**{k:v for k,v in c.items() if k in defaults or k in ('model','prompt','face','source','refine','camera','lora_roles')}}
    try:
        for k in ('width','height','count','steps','seed','face_size','face_feather','detail_steps'):c[k]=int(c[k])
        for k in ('cfg','denoise','face_weight','face_v2','face_lora','face_start','face_end','detail_denoise','lora_strength'):c[k]=float(c[k])
        if not c['prompt'].strip() or not c['model'] or not all(64<=c[k]<=1536 and c[k]%8==0 for k in ('width','height')) or not 1<=c['count']<=20 or not 1<=c['steps']<=100 or not -1<=c['seed']<2**64:raise ValueError('Kiểm tra prompt, kích thước, seed và số ảnh')
        face=local(c.get('face'),UP) if c['face_enabled'] else None; src=local(c.get('source'),UP)
        if c['face_enabled'] and not face:raise ValueError('Chọn ảnh FaceID')
        if c.get('refine'):
            if not face or not src:raise ValueError('Sửa mặt cần ảnh nguồn và FaceID')
            c.update(refine_only=True,dual=True,angles=False,count=1)
        if c.get('camera')=='full':c['prompt']='(full body:1.4), entire person, feet visible, wide shot, '+c['prompt'];c['negative']+=', cropped feet, close-up'
        elif c.get('camera')=='portrait':c['prompt']='portrait, '+c['prompt']
        elif c.get('camera')=='half':c['prompt']='waist up, '+c['prompt']
    except Exception as e:return jsonify(error=str(e)),400
    views=['front view, facing camera','strict side profile, 90 degree view','rear view, back facing camera'] if c['angles'] else ['']*c['count']
    with lock:
        if state['busy']:return jsonify(error='Đang có tác vụ mobile'),409
        stop.clear();state.update(busy=True,phase='Chuẩn bị',pct=None,done=0,total=len(views),images=[])
    def progress(phase,pct,label):
        with lock:state.update(phase=label,pct=pct,kind=phase)
    def worker():
        try:
            info=engine.api('/object_info'); f=engine.upload(face) if face else None;s=engine.upload(src) if src else None; fixed=c['seed'] if c['seed']>=0 else random.randrange(2**32)
            for i,angle in enumerate(views):
                if stop.is_set():raise RuntimeError('Đã dừng')
                job=dict(c,seed=fixed if c['angles'] or c['seed']>=0 else random.randrange(2**32));progress('wait',None,f'Ảnh {i+1}/{len(views)}');g=engine.graph(job,info,s,f,angle)
                started=time.monotonic()
                for data in engine.execute(g,stop,progress):
                    name=uuid.uuid4().hex+'.png'
                    image_path=OUT/name
                    image_path.write_bytes(data)
                    metadata={**job,'angle':angle,'seconds':round(time.monotonic()-started,2),'workflow':g,'created_at':time.strftime('%Y-%m-%dT%H:%M:%S')}
                    image_path.with_suffix('.json').write_text(json.dumps(metadata,ensure_ascii=False,indent=2),encoding='utf-8')
                    with lock:state['images'].append(name)
                with lock:state['done']=i+1
            progress('success',100,'Hoàn thành')
        except Exception as e:progress('error',0,str(e))
        finally:
            with lock:state['busy']=False
    threading.Thread(target=worker,daemon=True).start();return jsonify(ok=True)
if __name__=='__main__':
    host=os.environ.get('HAD_BIND','127.0.0.1');print('Mật khẩu iPhone:',password,flush=True);print('Địa chỉ: http://'+host+':7860',flush=True);app.run(host=host,port=7860,debug=False,threaded=True)
