import re, math
NEGATIVE = {'anatomy':'bad anatomy, extra limbs, bad proportions','hands':'bad hands, extra fingers, missing fingers','face':'deformed face, asymmetrical eyes','crop':'cropped head, cropped feet, out of frame','quality':'blurry, low quality, plastic skin','duplicate':'duplicate person, multiple people','watermark':'watermark, unwanted text'}
def family(name):
    n=name.lower()
    for pattern,label in [(r'illustrious','Illustrious'),(r'pony','Pony'),(r'flux','FLUX'),(r'sdxl|realvisxl|juggernaut.?xl|dreamshaper.?xl|sd_xl','SDXL'),(r'sd.?1[._ -]?5|realistic.?vision|dreamshaper.?8','SD1.5')]:
        if re.search(pattern,n):return label
    return 'Unknown'
def compatibility(model,lora,declared='Auto'):
    a,b=family(model),family(lora) if declared=='Auto' else declared
    if 'Unknown' in (a,b):return 'Chưa xác định: kiểm tra Base Model trên Civitai.'
    if a==b:return 'Cùng dòng (ước tính theo tên / khai báo); chưa xác minh trọng số.'
    if {a,b}<={'SDXL','Pony','Illustrious'}:return 'Khác dòng SDXL: có thể nạp nhưng chất lượng không đảm bảo.'
    return 'Không tương thích theo dòng model.'
def selected(c,info):
    if not c.get('lora_enabled', True):
        return []
    available=info.get('LoraLoader',{}).get('input',{}).get('required',{}).get('lora_name',[[]])[0]
    result=[]

    def add_lora(name,base,model_strength,clip_strength,trigger):
        if not name:
            return
        if name not in available:
            raise ValueError('Không tìm thấy LoRA: '+name)
        if 'faceid' in name.lower():
            raise ValueError('Không chọn IPAdapter FaceID trong Character LoRA: '+name)
        if any(x[0]==name for x in result):
            raise ValueError('LoRA bị chọn trùng: '+name)

        model_family=family(c.get('model',''))
        declared=(base or 'Auto').strip()
        lora_family=family(name) if declared.lower()=='auto' else family(declared)
        if model_family!='Unknown' and lora_family!='Unknown':
            if model_family!=lora_family and not {model_family,lora_family}<={'SDXL','Pony','Illustrious'}:
                raise ValueError(name+': Không tương thích với checkpoint '+c.get('model','')+
                                 ' (Checkpoint '+model_family+', LoRA '+lora_family+').')

        m=float(model_strength if model_strength not in ('',None) else .8)
        cl=float(clip_strength if clip_strength not in ('',None) else m)
        if not all(math.isfinite(x) and 0<=x<=2 for x in (m,cl)):
            raise ValueError('LoRA strength phải từ 0 đến 2')
        result.append((name,m,cl,trigger or ''))

    # Legacy slots remain supported for V3.1 profiles.
    for suffix in ('','2','3'):
        add_lora(c.get('lora'+suffix,''),
                 c.get('lora_base'+suffix,'Auto'),
                 c.get('lora_strength'+suffix,.8),
                 c.get('lora_clip'+suffix,''),
                 c.get('lora_trigger'+suffix,''))

    # V3.2 role-based character LoRAs.
    roles=c.get('lora_roles',{})
    for role in ('face','body','style'):
        item=roles.get(role,{})
        if not isinstance(item,dict) or not item.get('enabled',False):
            continue
        add_lora(item.get('file',''),item.get('base_model','Auto'),
                 item.get('model_strength',.8),item.get('clip_strength',''),
                 item.get('trigger',''))
    return result

def negative(c):
    keys=c.get('smart_negative', '')
    return ', '.join(filter(None,[c.get('negative','')]+[v for k,v in NEGATIVE.items() if k in keys.split(',')]))
