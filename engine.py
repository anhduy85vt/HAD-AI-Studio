import lora_tools
import json, urllib.request as u, urllib.parse as p, uuid, time, random
URL='http://127.0.0.1:8188'
def api(path,data=None):
    req=u.Request(URL+path,data=None if data is None else json.dumps(data).encode(),headers={'Content-Type':'application/json'})
    try:
        with u.urlopen(req,timeout=60) as r:return json.load(r)
    except u.HTTPError as e: raise RuntimeError(e.read().decode(errors='replace')) from e

def upload(path):
    from pathlib import Path
    b=uuid.uuid4().hex; name=uuid.uuid4().hex+Path(path).suffix
    body=(f'--{b}\r\nContent-Disposition: form-data; name="image"; filename="{name}"\r\nContent-Type: application/octet-stream\r\n\r\n').encode()+Path(path).read_bytes()+f'\r\n--{b}--\r\n'.encode()
    with u.urlopen(u.Request(URL+'/upload/image',data=body,headers={'Content-Type':'multipart/form-data; boundary='+b}),timeout=60) as r:
        x=json.load(r);return '/'.join(filter(None,[x.get('subfolder'),x['name']]))

def graph(c,info,source=None,face=None,angle=''):
    g={}
    def add(kind,**kw):
        if kind not in info:raise RuntimeError('Thiếu node '+kind+'; chạy INSTALL_ADDONS.bat và khởi động lại ComfyUI.')
        k=str(len(g)+1);g[k]={'class_type':kind,'inputs':kw};return [k,0]
    def port(a,i):return [a[0],i]
    ck=add('CheckpointLoaderSimple',ckpt_name=c['model']); model=ck; clip=port(ck,1);vae=port(ck,2)
    active=lora_tools.selected(c,info)
    for name,ms,cs,trigger in active:
        l=add('LoraLoader',model=model,clip=clip,lora_name=name,strength_model=ms,strength_clip=cs);model=l;clip=port(l,1)
    triggers=', '.join(x[3].strip() for x in active if x[3].strip())
    base_model=model
    dual=bool(face and c.get('face_enabled',True) and c.get('dual') and 'rear view' not in angle)
    if face and c.get('face_enabled',True) and not (c.get('dual') and 'rear view' in angle):
        im=add('LoadImage',image=face)
        loader=add('IPAdapterUnifiedLoaderFaceID',model=model,preset='FACEID PLUS V2',lora_strength=c.get("face_lora",.6),provider='CPU')
        model=add('IPAdapterFaceID',model=loader,ipadapter=port(loader,1),image=im,weight=c.get('face_weight',.8),weight_faceidv2=c.get("face_v2",1.),weight_type='linear',combine_embeds='concat',start_at=c.get("face_start",0.),end_at=c.get("face_end",1.),embeds_scaling='V only')
    face_model=model
    if dual and not c.get("identity_base",True):model=base_model
    if c.get('dual') and 'rear view' in angle:model=base_model
    pos=add('CLIPTextEncode',clip=clip,text=', '.join(filter(None,[angle,triggers,c['prompt']])));neg=add('CLIPTextEncode',clip=clip,text=lora_tools.negative(c))
    if c.get('pose_uploaded'):
        pose=add('LoadImage',image=c['pose_uploaded']); cn=add('ControlNetLoader',control_net_name=c['controlnet'])
        applied=add('ControlNetApplyAdvanced',positive=pos,negative=neg,control_net=cn,image=pose,strength=c.get('pose_strength',.8),start_percent=0.,end_percent=.85)
        sample_pos,sample_neg=applied,port(applied,1)
    else:sample_pos,sample_neg=pos,neg
    if c.get('refine_only'):
        if not source:raise ValueError('Thiếu ảnh cần sửa')
        im=add('LoadImage',image=source)
    elif source:
        im=add('LoadImage',image=source);im=add('ImageScale',image=im,upscale_method='lanczos',width=c['width'],height=c['height'],crop='center');latent=add('VAEEncode',pixels=im,vae=vae)
    else:latent=add('EmptyLatentImage',width=c['width'],height=c['height'],batch_size=1)
    seed=c['seed'] if c['seed']>=0 else random.randrange(2**32)
    def sample(lat,steps,denoise):return add('KSampler',model=model,positive=sample_pos,negative=sample_neg,latent_image=lat,seed=seed,steps=steps,cfg=c['cfg'],sampler_name=c['sampler'],scheduler=c['scheduler'],denoise=denoise)
    if not c.get('refine_only'):im=add('VAEDecode',samples=sample(latent,c['steps'],c['denoise'] if source else 1.),vae=vae)
    if (dual or c['detail'] or c.get('refine_only')) and not (c.get('dual') and 'rear view' in angle):
        detector=add('UltralyticsDetectorProvider',model_name='bbox/face_yolov8m.pt')
        args=dict(image=im,model=face_model if dual else model,clip=clip,vae=vae,positive=pos,negative=neg,bbox_detector=detector,guide_size=float(c.get('face_size',768)),guide_size_for=True,max_size=float(c.get('face_size',768)),seed=seed,steps=c.get('detail_steps',20),cfg=c['cfg'],sampler_name=c['sampler'],scheduler=c['scheduler'],denoise=c.get('detail_denoise',.25),feather=c.get("face_feather",20),noise_mask=True,force_inpaint=True,bbox_threshold=.5,bbox_dilation=10,bbox_crop_factor=3.,sam_detection_hint='center-1',sam_dilation=0,sam_threshold=.93,sam_bbox_expansion=0,sam_mask_hint_threshold=.7,sam_mask_hint_use_negative='False',drop_size=10,wildcard='',cycle=1)
        im=add('FaceDetailer',**args)
    if c['upscale']!='Không' and not c.get('refine_only'):
        up=add('UpscaleModelLoader',model_name='RealESRGAN_x4plus.pth');im=add('ImageUpscaleWithModel',upscale_model=up,image=im)
        w=int(c['upscale']);h=round(w*c['height']/c['width']);im=add('ImageScale',image=im,upscale_method='lanczos',width=w,height=h,crop='disabled')
    add('SaveImage',images=im,filename_prefix='HAD_V32');return g

def execute(g,stop=None,progress=None):
    # WebSocket is optional; HTTP history remains the authoritative completion signal.
    import threading
    client=str(uuid.uuid4()); ws=None; finished=threading.Event(); target=[None]
    try:
        import websocket
        ws=websocket.create_connection(URL.replace('http://','ws://',1)+'/ws?clientId='+client,timeout=2)
    except Exception:
        if progress:progress('wait',None,'Chờ ComfyUI (không có dữ liệu step)')
    def listen():
        while not finished.is_set():
            try:
                raw=ws.recv()
                if not isinstance(raw,str):continue
                event=json.loads(raw);d=event.get('data',{});kind=event.get('type')
                if d.get('prompt_id')!=target[0] or not target[0]:continue
                node=g.get(str(d.get('node')),{}).get('class_type','')
                if kind=='executing' and progress:
                    phase='detail' if node=='FaceDetailer' else 'upscale' if 'Upscale' in node else 'sample' if node=='KSampler' else 'wait'
                    progress(phase,None,node or 'Đang lưu ảnh')
                if kind=='progress' and progress and d.get('max',0)>0:
                    phase='detail' if node=='FaceDetailer' else 'sample' if node=='KSampler' else 'wait'
                    progress(phase,100*d['value']/d['max'],f'{node} | Step {d["value"]}/{d["max"]}')
            except Exception as e:
                if type(e).__name__=='WebSocketTimeoutException':continue
                break
    try:
        pid=api('/prompt',{'prompt':g,'client_id':client})['prompt_id'];target[0]=pid
        if ws:threading.Thread(target=listen,daemon=True).start()
        yield from _wait(g,pid,stop)
    finally:
        finished.set()
        if ws:ws.close()

def _wait(g,pid,stop=None):
    end=time.monotonic()+3600
    while time.monotonic()<end:
        if stop is not None and stop.is_set():
            api('/queue',{'delete':[pid]})
            running=api('/queue').get('queue_running',[])
            if any(len(x)>1 and x[1]==pid for x in running):api('/interrupt',{})
            raise RuntimeError('Đã yêu cầu dừng tạo ảnh.')
        h=api('/history/'+pid).get(pid)
        if h:
            if h.get('status',{}).get('status_str')=='error':raise RuntimeError(str(h['status']))
            for o in h.get('outputs',{}).values():
                for im in o.get('images',[]):
                    if im.get('type')=='output':
                        with u.urlopen(URL+'/view?'+p.urlencode(im),timeout=120) as r:yield r.read()
            return
        time.sleep(2)
    raise TimeoutError('Hết thời gian chờ; kiểm tra cửa sổ ComfyUI.')
