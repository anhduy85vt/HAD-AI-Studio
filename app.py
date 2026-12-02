import tkinter as tk
from tkinter import ttk,filedialog,messagebox,simpledialog
from pathlib import Path
import json,threading,queue,os,uuid
from PIL import Image,ImageTk
import lora_tools
import character_manager as characters
import engine, random, datetime, time
BASE=Path(__file__).resolve().parent; OUT=BASE/'outputs';OUT.mkdir(exist_ok=True)
root=tk.Tk();root.title('HAD AI Studio V3.2');root.geometry(f'{min(1320,root.winfo_screenwidth()-60)}x{min(900,root.winfo_screenheight()-100)}');root.configure(bg='#171b24')
style=ttk.Style();style.theme_use('clam');style.configure('.',background='#171b24',foreground='#e8edf5',fieldbackground='#252d3b');style.configure('TButton',background='#34445b');style.map('TCombobox',fieldbackground=[('readonly','#252d3b')],foreground=[('readonly','#ffffff')])
pane=ttk.Panedwindow(root,orient='horizontal');pane.pack(fill='both',expand=True)
outer=ttk.Frame(pane);right=ttk.Frame(pane,padding=8);pane.add(outer,weight=1);pane.add(right,weight=1)
canvas=tk.Canvas(outer,bg='#171b24',highlightthickness=0);scroll=ttk.Scrollbar(outer,orient='vertical',command=canvas.yview);scroll.pack(side='right',fill='y');canvas.pack(side='top',fill='both',expand=True);canvas.configure(yscrollcommand=scroll.set)
left=ttk.Frame(canvas,padding=8);win=canvas.create_window((0,0),window=left,anchor='nw');left.bind('<Configure>',lambda e:canvas.configure(scrollregion=canvas.bbox('all')));canvas.bind('<Configure>',lambda e:canvas.itemconfigure(win,width=e.width))
def wheel(e):
    if str(e.widget).startswith(str(canvas)):
        canvas.yview_scroll(-int(e.delta/120),'units')

# A mouse wheel over a read-only dropdown must scroll the settings panel,
# not cycle through and silently change the selected value.
def wheel_over_combo(e):
    delta = -1 if e.delta > 0 else 1 if e.delta < 0 else 0
    if delta:
        canvas.yview_scroll(delta, 'units')
    return 'break'

# Override ttk's default Combobox wheel binding (which changes its value).
root.bind_class('TCombobox', '<MouseWheel>', wheel_over_combo)
root.bind_all('<MouseWheel>',wheel)
footer=ttk.Frame(outer,padding=5);footer.pack(side='bottom',fill='x',before=canvas)
stop=threading.Event()

ttk.Label(left,text='HAD AI Studio V3.2',font=('Segoe UI',22,'bold')).pack(anchor='w')
V={}; combos={}; q=queue.Queue();busy=False;photos=[];files=[]
def field(parent,key,label,default,choices=None,width=14):
    row=ttk.Frame(parent);row.pack(fill='x',pady=2);ttk.Label(row,text=label,width=17).pack(side='left');v=V[key]=tk.StringVar(value=str(default))
    if choices is not None:
        e=ttk.Combobox(row,textvariable=v,values=choices,state='readonly',width=width);combos[key]=e
    else:e=ttk.Entry(row,textvariable=v,width=width)
    e.pack(side='left',fill='x',expand=True);return row
field(left,'model','Checkpoint','',[],40);field(left,'lora','LoRA (tùy chọn)','',[''],40)
def refresh():
    try:
        info=engine.api('/object_info')
        for key,node,param in [('model','CheckpointLoaderSimple','ckpt_name'),('lora','LoraLoader','lora_name'),('sampler','KSampler','sampler_name'),('scheduler','KSampler','scheduler')]:
            vals=info[node]['input']['required'][param][0];vals=(['']+[x for x in vals if 'faceid' not in x.lower()]) if key=='lora' else vals;combos[key]['values']=vals
            if V[key].get() not in vals and vals:V[key].set(next((x for x in vals if 'RealVisXL_V5.0_fp16' in x),vals[0]))
        for k in ('lora2','lora3'):combos[k]['values']=combos['lora']['values']
        for combo in role_combos.values(): combo['values']=combos['lora']['values']
        vals=info.get('ControlNetLoader',{}).get('input',{}).get('required',{}).get('control_net_name',[[]])[0];combos['controlnet']['values']=['']+list(vals)
        status.set('Kết nối ComfyUI thành công.')
    except Exception as e:status.set(str(e))
ttk.Button(left,text='Kết nối / tải model',command=refresh).pack(fill='x')
lora_on=tk.BooleanVar(value=True)
smart_vars={k:tk.BooleanVar(value=False) for k in lora_tools.NEGATIVE}
lf=ttk.LabelFrame(left,text='Character LoRA — tối đa 3');lf.pack(fill='x',pady=4)
for suffix in ('','2','3'):
    if suffix:field(lf,'lora'+suffix,'LoRA '+suffix,'',[''],40)
    field(lf,'lora_base'+suffix,'Base '+(suffix or '1'),'Auto',['Auto','SDXL','SD1.5','Pony','Illustrious','FLUX','Unknown'])
    if suffix:field(lf,'lora_strength'+suffix,'Model strength',.8)
    field(lf,'lora_clip'+suffix,'CLIP (trống=Model)','')
    field(lf,'lora_trigger'+suffix,'Trigger words','')
def lora_check():
    messagebox.showinfo('Tương thích (ước tính)', '\n'.join(V['lora'+x].get()+': '+lora_tools.compatibility(V['model'].get(),V['lora'+x].get(),V['lora_base'+x].get()) for x in ('','2','3') if V['lora'+x].get()) or 'Chưa chọn LoRA')
ttk.Button(lf,text='Kiểm tra Base Model',command=lora_check).pack(fill='x')


# V3.2: Character LoRA roles
role_vars = {}
role_combos = {}
role_panel = ttk.LabelFrame(left, text="Character LoRA Roles ? V3.2")
role_panel.pack(fill="x", pady=5)

for role in ("face", "body", "style"):
    box = ttk.LabelFrame(role_panel, text=role.title() + " LoRA")
    box.pack(fill="x", padx=4, pady=3)
    values = {
        "file": tk.StringVar(value=""),
        "base_model": tk.StringVar(value="Auto"),
        "model_strength": tk.StringVar(value="0.8"),
        "clip_strength": tk.StringVar(value="0.8"),
        "trigger": tk.StringVar(value=""),
        "enabled": tk.BooleanVar(value=False)
    }
    role_vars[role] = values

    ttk.Checkbutton(box, text="Enable role", variable=values["enabled"]).pack(anchor="w")
    ttk.Label(box, text="LoRA file").pack(anchor="w")
    combo = ttk.Combobox(box, textvariable=values["file"], values=[""], state="readonly")
    combo.pack(fill="x")
    role_combos[role] = combo

    row = ttk.Frame(box)
    row.pack(fill="x", pady=2)
    ttk.Label(row, text="Base").pack(side="left")
    ttk.Combobox(
        row, textvariable=values["base_model"],
        values=["Auto", "SDXL", "SD1.5", "Pony", "Illustrious", "FLUX", "Unknown"],
        state="readonly", width=12
    ).pack(side="left", padx=3)
    ttk.Label(row, text="Model").pack(side="left")
    ttk.Entry(row, textvariable=values["model_strength"], width=6).pack(side="left", padx=3)
    ttk.Label(row, text="CLIP").pack(side="left")
    ttk.Entry(row, textvariable=values["clip_strength"], width=6).pack(side="left", padx=3)

    ttk.Label(box, text="Trigger words").pack(anchor="w")
    ttk.Entry(box, textvariable=values["trigger"]).pack(fill="x")

# Body Shape Control
body_shape_vars = {}
body_shape_panel = ttk.LabelFrame(left, text='Body Shape Control — điều chỉnh vóc dáng')
body_shape_panel.pack(fill='x', pady=5)
body_shape_options = {
 'height': ('Chiều cao / chân', ['Theo prompt','Thấp','Trung bình','Cao','Chân dài']),
 'bust': ('Vòng ngực', ['Theo prompt','Nhỏ tự nhiên','Tự nhiên','Đầy đặn','Rất đầy đặn']),
 'waist': ('Vòng eo', ['Theo prompt','Tự nhiên','Thon','Rất thon']),
 'hips': ('Hông', ['Theo prompt','Hẹp','Cân đối','Rộng','Rất rộng']),
 'curves': ('Đường cong', ['Theo prompt','Thẳng','Cân đối','Cong quyến rũ','Đồng hồ cát']),
 'thighs': ('Đùi', ['Theo prompt','Thon','Cân đối','Đầy đặn','Săn chắc']),
 'muscle': ('Cơ bắp', ['Theo prompt','Mềm mại','Tự nhiên','Săn chắc','Thể thao'])
}
for key, (label, options) in body_shape_options.items():
    row = ttk.Frame(body_shape_panel)
    row.pack(fill='x', padx=5, pady=2)
    ttk.Label(row, text=label, width=17).pack(side='left')
    var = tk.StringVar(value='Theo prompt')
    body_shape_vars[key] = var
    ttk.Combobox(row, textvariable=var, values=options, state='readonly', width=22).pack(side='left', fill='x', expand=True)

field(body_shape_panel, 'body_shape_strength', 'Độ ưu tiên vóc dáng', '1.55', ['1.0','1.2','1.4','1.55','1.7','1.8'])

# Skin tone is a prompt-level body attribute; it does not modify Face LoRA identity.
skin_tone_var = tk.StringVar(value='Theo prompt')
skin_tone_options = ['Theo prompt', 'Trắng sáng', 'Trắng hồng', 'Trắng tự nhiên', 'Vàng sáng', 'Vàng tự nhiên', 'Da bánh mật', 'Da nâu']
skin_row = ttk.Frame(body_shape_panel)
skin_row.pack(fill='x', padx=5, pady=2)
ttk.Label(skin_row, text='Màu da', width=17).pack(side='left')
ttk.Combobox(skin_row, textvariable=skin_tone_var, values=skin_tone_options, state='readonly', width=22).pack(side='left', fill='x', expand=True)
# Character Accessories — reusable per-character prompt snippets
accessory_items = []
accessory_panel = ttk.LabelFrame(left, text='Character Accessories — phụ kiện riêng')
accessory_panel.pack(fill='x', pady=5)
accessory_summary = tk.StringVar(value='Chưa có phụ kiện')
ttk.Label(accessory_panel, textvariable=accessory_summary, wraplength=520).pack(anchor='w', padx=5)
def refresh_accessory_summary():
    enabled = [x for x in accessory_items if x.get('enabled', True)]
    accessory_summary.set('Đang bật: ' + (', '.join(x.get('name','Phụ kiện') for x in enabled) if enabled else 'Chưa có phụ kiện'))
def edit_accessories():
    win = tk.Toplevel(root); win.title('Quản lý phụ kiện nhân vật'); win.geometry('620x430')
    lb = tk.Listbox(win, bg='#252d3b', fg='white', selectmode='browse', height=12)
    lb.pack(fill='both', expand=True, padx=8, pady=8)
    def redraw():
        lb.delete(0, 'end')
        for item in accessory_items:
            state = 'BẬT' if item.get('enabled', True) else 'TẮT'
            lb.insert('end', f"[{state}] {item.get('category','Khác')} — {item.get('name','Phụ kiện')} | {item.get('prompt','')[:65]}")
        refresh_accessory_summary()
    def selected():
        return lb.curselection()[0] if lb.curselection() else None
    def edit_item(index=None):
        old = accessory_items[index].copy() if index is not None else {'name':'','category':'Khác','prompt':'','enabled':True}
        dlg = tk.Toplevel(win); dlg.title('Thêm / sửa phụ kiện'); dlg.transient(win); dlg.grab_set()
        frm = ttk.Frame(dlg, padding=10); frm.pack(fill='both', expand=True)
        namev=tk.StringVar(value=old.get('name','')); catv=tk.StringVar(value=old.get('category','Khác')); enabledv=tk.BooleanVar(value=old.get('enabled',True))
        ttk.Label(frm,text='Tên phụ kiện').pack(anchor='w'); ttk.Entry(frm,textvariable=namev).pack(fill='x')
        ttk.Label(frm,text='Loại').pack(anchor='w',pady=(8,0))
        ttk.Combobox(frm,textvariable=catv,state='readonly',values=['Bông tai','Dây chuyền','Khoen rốn','Vòng tay','Đồng hồ','Kính','Nhẫn','Khác']).pack(fill='x')
        ttk.Label(frm,text='Prompt riêng (tiếng Anh)').pack(anchor='w',pady=(8,0))
        pv=tk.Text(frm,height=6,wrap='word');pv.pack(fill='both',expand=True);pv.insert('1.0',old.get('prompt',''))
        ttk.Checkbutton(frm,text='Bật phụ kiện khi tạo ảnh',variable=enabledv).pack(anchor='w',pady=5)
        def save_item():
            item={'name':namev.get().strip(),'category':catv.get(),'prompt':pv.get('1.0','end').strip(),'enabled':enabledv.get()}
            if not item['name'] or not item['prompt']:
                messagebox.showwarning('Thiếu thông tin','Nhập tên và prompt riêng cho phụ kiện.',parent=dlg);return
            if index is None: accessory_items.append(item)
            else: accessory_items[index]=item
            redraw();dlg.destroy();schedule_autosave()
        ttk.Button(frm,text='Lưu phụ kiện',command=save_item).pack(fill='x',pady=(5,0))
    def add(): edit_item()
    def edit():
        i=selected()
        if i is not None: edit_item(i)
    def toggle_item():
        i=selected()
        if i is not None: accessory_items[i]['enabled']=not accessory_items[i].get('enabled',True);redraw();schedule_autosave()
    def remove():
        i=selected()
        if i is not None and messagebox.askyesno('Xóa phụ kiện','Xóa phụ kiện đã chọn?',parent=win):
            accessory_items.pop(i);redraw();schedule_autosave()
    bar=ttk.Frame(win);bar.pack(fill='x',padx=8,pady=(0,8))
    for label,cmd in [('＋ Thêm',add),('Sửa',edit),('Bật / Tắt',toggle_item),('Xóa',remove)]:ttk.Button(bar,text=label,command=cmd).pack(side='left',expand=True,fill='x',padx=2)
    redraw()
ttk.Button(accessory_panel,text='＋ Quản lý / thêm phụ kiện',command=edit_accessories).pack(fill='x',padx=5,pady=4)
def reset_body_shape():
    for var in body_shape_vars.values(): var.set('Theo prompt')
    skin_tone_var.set('Theo prompt')
ttk.Button(body_shape_panel, text='Đặt lại vóc dáng', command=reset_body_shape).pack(fill='x', padx=5, pady=3)
def textbox(label,default,h):
    ttk.Label(left,text=label).pack(anchor='w');t=tk.Text(left,height=h,width=55,bg='#252d3b',fg='white',insertbackground='white',wrap='word');t.pack(fill='x');t.insert('1.0',default);return t
prompt=textbox('Prompt (tiếng Anh)','Full body fashion photograph, head to toe, feet visible, young adult woman, natural skin texture, detailed eyes, wide shot',4)
neg=textbox('Negative prompt','blurry, bad anatomy, extra limbs, cropped feet, close-up, plastic skin, watermark',2)
nf=ttk.LabelFrame(left,text='Smart Negative (tùy chọn)');nf.pack(fill='x')
for k,v in smart_vars.items():ttk.Checkbutton(nf,text=k,variable=v).pack(side='left')
settings=ttk.Frame(left);settings.pack(fill='x');a=ttk.Frame(settings);a.pack(side='left',fill='x',expand=True);b=ttk.Frame(settings);b.pack(side='left',fill='x',expand=True)
for parent,key,label,val,choices in [(a,'width','Rộng',1344,None),(b,'height','Cao',768,None),(a,'count','Số ảnh',3,None),(b,'steps','Steps',30,None),(a,'cfg','CFG',5,None),(b,'denoise','Denoise img2img',.55,None),(a,'sampler','Sampler','dpmpp_2m_sde',['dpmpp_2m_sde','dpmpp_2m','euler']),(b,'scheduler','Scheduler','karras',['karras','normal']),(a,'seed','Seed (-1 random)',-1,None),(b,'upscale','Upscale','Không',['Không','2048','3840'])]:field(parent,key,label,val,choices,12)
for key,label in [('source','Ảnh img2img'),('face','Ảnh FaceID')]:
    r=field(left,key,label,'',None,20);ttk.Button(r,text='Chọn',command=lambda k=key:V[k].set(filedialog.askopenfilename(filetypes=[('Ảnh','*.png *.jpg *.jpeg *.webp')]))).pack(side='left')
advanced=ttk.Frame(left);advanced.pack(fill='x')
field(advanced,'face_weight','FaceID weight',.8)
for k,label,val in [('face_v2','FaceID V2 Weight',1.0),('face_start','Start At',0),('face_end','End At',1),('face_lora','FaceID LoRA',.6),('lora_strength','LoRA Strength',.8)]:field(advanced,k,label,val)
field(advanced,'face_size','Độ phân giải mặt','768',['512','768','1024'])
field(advanced,'face_feather','Hòa viền mặt',20)
field(advanced,'detail_steps','FaceDetailer steps',20)
field(advanced,'detail_denoise','FaceDetailer denoise',.4)
field(advanced,'camera','Khoảng cách máy','Theo prompt',['Theo prompt','Toàn thân','Bán thân','Chân dung'])
field(advanced,'controlnet','ControlNet SDXL','',[''])
r=field(advanced,'pose','Ảnh xương OpenPose','');ttk.Button(r,text='Chọn',command=lambda:V['pose'].set(filedialog.askopenfilename())).pack(side='left')
field(advanced,'pose_strength','Pose strength',.8)
def preset(mode):
    prefix={'Toàn thân':'full body, head to toe, feet visible, camera pulled back','Chân dung':'portrait, detailed eyes, natural skin','Thời trang':'professional fashion editorial, full body','Điện ảnh':'cinematic photography, wide shot, natural lighting'}[mode]
    prompt.delete('1.0','end');prompt.insert('1.0','(solo:1.3), one adult woman, '+prefix)
    neg.delete('1.0','end');neg.insert('1.0','multiple people, twins, duplicate person, bad anatomy, extra limbs, cropped head, cropped feet, blurry, watermark')
pr=ttk.Frame(left);pr.pack(fill='x')
for name in ['Toàn thân','Chân dung','Thời trang','Điện ảnh']:ttk.Button(pr,text=name,command=lambda n=name:preset(n)).pack(side='left',expand=True)
def check():
    try:
        info=engine.api('/object_info'); lines=[]
        for n in ['IPAdapterUnifiedLoaderFaceID','IPAdapterFaceID','FaceDetailer','UltralyticsDetectorProvider','UpscaleModelLoader']:
            lines.append(n+': '+('Có node' if n in info else 'THIẾU'))
        for n,k,expected in [('LoraLoader','lora_name','ip-adapter-faceid-plusv2_sdxl_lora.safetensors'),('UltralyticsDetectorProvider','model_name','bbox/face_yolov8m.pt'),('UpscaleModelLoader','model_name','RealESRGAN_x4plus.pth')]:
            vals=info.get(n,{}).get('input',{}).get('required',{}).get(k,[[]])[0];lines.append(expected+': '+('Có' if expected in vals else 'Chưa thấy'))
        messagebox.showinfo('Kiểm tra addon (chưa chạy inference)','\n'.join(lines))
    except Exception as e:messagebox.showerror('Kết nối',str(e))
ttk.Button(left,text='Kiểm tra addon',command=check).pack(fill='x')
face_on=tk.BooleanVar(value=False);detail=tk.BooleanVar(value=False);angles=tk.BooleanVar(value=False)
def toggle(parent,label,var):
    row=ttk.Frame(parent);row.pack(fill='x',pady=1)
    ttk.Label(row,text=label).pack(side='left')
    btn=tk.Button(row,width=10,fg='white',relief='flat',command=lambda:var.set(not var.get()))
    btn.pack(side='right')
    def update(*_):
        btn.configure(text='BẬT' if var.get() else 'TẮT',bg='#16803c' if var.get() else '#475569',activebackground='#34445b',activeforeground='white')
    var.trace_add('write',update);update()
dual=tk.BooleanVar(value=True);identity_base=tk.BooleanVar(value=True)
toggle(lf,"Bật LoRA nhân vật",lora_on)
toggle(left,"FaceID cả hai lượt",identity_base)
toggle(left,'Khóa khuôn mặt (FaceID)',face_on)
toggle(left,'Dual Pass (toàn thân rồi sửa mặt)',dual)
toggle(left,'FaceDetailer (cần addon)',detail)
toggle(left,'3 góc trước / nghiêng / sau (theo prompt)',angles)

def config():return {'accessories':[dict(x) for x in accessory_items],'body_shape':{k:v.get() for k,v in body_shape_vars.items()},'skin_tone':skin_tone_var.get(),'lora_roles':{r:{k:v.get() for k,v in fields.items()} for r,fields in role_vars.items()},**{k:v.get() for k,v in V.items()},'prompt':prompt.get('1.0','end').strip(),'negative':neg.get('1.0','end').strip(),'lora_enabled':lora_on.get(),'smart_negative':','.join(k for k,v in smart_vars.items() if v.get()),'face_enabled':face_on.get(),'identity_base':identity_base.get(),'dual':dual.get(),'detail':detail.get(),'angles':angles.get()}
def save(path):Path(path).write_text(json.dumps(config(),ensure_ascii=False,indent=2),encoding='utf-8')
def load(path):
    c=path if isinstance(path,dict) else json.loads(Path(path).read_text(encoding='utf-8'))
    accessory_items.clear(); accessory_items.extend(dict(x) for x in c.get('accessories', []) if isinstance(x, dict)); refresh_accessory_summary()
    for k,v in V.items():
        if k in c:v.set(c[k])
    for t,k in [(prompt,'prompt'),(neg,'negative')]:t.delete('1.0','end');t.insert('1.0',c.get(k,''))
    lora_on.set(c.get('lora_enabled',True))
    for k,v in smart_vars.items():v.set(k in c.get('smart_negative','').split(','))
    identity_base.set(c.get('identity_base',True));dual.set(c.get('dual',True));face_on.set(c.get('face_enabled',bool(c.get('face'))));detail.set(c.get('detail',False));angles.set(c.get('angles',False))
    for key, var in body_shape_vars.items(): var.set(c.get("body_shape", {}).get(key, "Theo prompt"))
    skin_tone_var.set(c.get('skin_tone', 'Theo prompt'))
    roles = c.get("lora_roles", {})
    for role, fields in role_vars.items():
        saved = roles.get(role, {})
        for key, var in fields.items():
            if key in saved:
                var.set(saved[key])

def profile(save_mode):
    try:
        p=(filedialog.asksaveasfilename(defaultextension='.json') if save_mode else filedialog.askopenfilename(filetypes=[('Profile','*.json')]))
        if p:(save if save_mode else load)(p)
    except Exception as e:messagebox.showerror('Profile',str(e))
r=ttk.Frame(left);r.pack(fill='x');ttk.Button(r,text='Lưu profile JSON',command=lambda:profile(True)).pack(side='left');ttk.Button(r,text='Mở profile JSON',command=lambda:profile(False)).pack(side='left')
char_box=ttk.LabelFrame(left,text='Character Profile — dùng chung Desktop / iPhone');char_box.pack(fill='x',pady=4)
char_name=tk.StringVar();char_combo=ttk.Combobox(char_box,textvariable=char_name,state='readonly');char_combo.pack(fill='x')
def refresh_characters():
    try:
        names=characters.list_profiles();char_combo['values']=names
        # Keep the selector empty on a fresh session; never preselect an old character.
        if char_name.get() and char_name.get() not in names:char_name.set('')
    except Exception as e:messagebox.showerror('Character Profile',str(e))
def create_new_profile():
    try:
        name=simpledialog.askstring('Tạo Profile mới','Nhập tên profile mới:')
        if not name or not name.strip():return
        name=name.strip()
        if name in characters.list_profiles():
            messagebox.showwarning('Tạo Profile mới','Tên profile đã tồn tại. Hãy chọn tên khác.')
            return
        reset_to_new_profile()
        characters.save_profile(name,config())
        refresh_characters();char_name.set(name)
        status.set('Đã tạo profile mới: '+name+' — cấu hình trống, sẵn sàng thiết lập.')
    except Exception as e:messagebox.showerror('Tạo Profile mới',str(e))

def save_character():
    try:
        name=char_name.get().strip() or simpledialog.askstring('Character Profile','Tên nhân vật mới')
        if not name:return
        characters.save_profile(name,config());refresh_characters();char_name.set(name)
        messagebox.showinfo('Character Profile','Đã lưu profile và tạo lịch sử phiên bản nếu profile đã tồn tại.')
    except Exception as e:messagebox.showerror('Character Profile',str(e))
def open_character():
    try:
        if not char_name.get():raise ValueError('Chọn profile nhân vật')
        load(characters.load_profile(char_name.get()))
    except Exception as e:messagebox.showerror('Character Profile',str(e))
def restore_character():
    try:
        name=char_name.get()
        if not name:raise ValueError('Chọn profile nhân vật')
        versions=characters.list_versions(name)
        if not versions:raise ValueError('Profile chưa có phiên bản cũ')
        version=simpledialog.askstring('Khôi phục phiên bản','Nhập tên phiên bản:\n'+'\n'.join(versions),initialvalue=versions[-1])
        if version:
            characters.restore_version(name,version);load(characters.load_profile(name))
    except Exception as e:messagebox.showerror('Character Profile',str(e))
buttons=ttk.Frame(char_box);buttons.pack(fill='x')
ttk.Button(buttons,text='＋ Tạo Profile mới',command=create_new_profile).pack(side='left',expand=True,fill='x')
ttk.Button(buttons,text='Lưu nhân vật',command=save_character).pack(side='left',expand=True,fill='x')
ttk.Button(buttons,text='Mở nhân vật',command=open_character).pack(side='left',expand=True,fill='x')
ttk.Button(buttons,text='Lịch sử / Khôi phục',command=restore_character).pack(side='left',expand=True,fill='x')
ttk.Button(char_box,text='Làm mới danh sách',command=refresh_characters).pack(fill='x')

status=tk.StringVar(value='Khởi động ComfyUI trước.')
phase_text=tk.StringVar(value='Đang chờ'); total_text=tk.StringVar(value='Tổng: 0/0 ảnh'); clock=tk.StringVar(value='00:00')
pr=ttk.Frame(footer);pr.pack(fill='x');ttk.Label(pr,textvariable=phase_text).pack(side='left');ttk.Label(pr,textvariable=clock).pack(side='right')
style.configure('Live.Horizontal.TProgressbar',troughcolor='#30394a',background='#2563eb',thickness=22)
progress=ttk.Progressbar(footer,style='Live.Horizontal.TProgressbar',maximum=100);progress.pack(fill='x',pady=3)
ttk.Label(footer,textvariable=total_text).pack(anchor='w')
overall=ttk.Progressbar(footer,maximum=100,style='Total.Horizontal.TProgressbar');style.configure('Total.Horizontal.TProgressbar',background='#16a34a',troughcolor='#30394a',thickness=12);overall.pack(fill='x')
ttk.Label(footer,textvariable=status,wraplength=540).pack(fill='x')
run_started=0
colors={'wait':'#eab308','sample':'#2563eb','detail':'#9333ea','upscale':'#06b6d4','success':'#16a34a','error':'#dc2626'}
def live(phase,pct,label):
    progress.stop();style.configure('Live.Horizontal.TProgressbar',background=colors.get(phase,'#64748b'))
    if pct is None:
        progress.configure(mode='indeterminate',value=0);progress.start(15)
    else:progress.configure(mode='determinate',value=max(0,min(100,pct)))
    phase_text.set(label+(f' — {pct:.0f}%' if pct is not None else ''))

def run(sweep=False,refine_path=None):
    global busy,run_started
    if busy:return
    try:
        c=config();save(BASE/'settings.json')
        c['face_size']=int(c['face_size']);c['face_feather']=int(c['face_feather'])
        if c['face_size'] not in (512,768,1024) or not 0<=c['face_feather']<=64:raise ValueError('Kiểm tra kích thước mặt và hòa viền')
        if refine_path:
            if not c['face_enabled']:raise ValueError('Bật FaceID trước khi sửa mặt')
            c.update(source=str(refine_path),refine_only=True,dual=True,angles=False,count='1',pose='',upscale='Không')
        for k in ['width','height','count','steps','seed']:c[k]=int(c[k])
        for k in ['cfg','denoise','face_weight','detail_denoise','face_v2','face_start','face_end','face_lora','lora_strength']:c[k]=float(c[k])
        c['detail_steps']=int(c['detail_steps']);c['pose_strength']=float(c['pose_strength'])
        if not 0<=c['pose_strength']<=2:raise ValueError('Pose strength không hợp lệ')
        if c['pose'] and (not Path(c['pose']).is_file() or not c['controlnet']):raise ValueError('Chọn ảnh xương và model ControlNet SDXL')
        camera={'Toàn thân':'(full body:1.4), wide shot, entire person from head to shoes, feet visible, camera pulled back','Bán thân':'medium shot, waist up','Chân dung':'close-up portrait'}
        if c['camera'] in camera:c['prompt']=camera[c['camera']]+', '+c['prompt']
        # Body Shape Control V2: weighted SDXL prompt tokens instead of weak plain keywords.
        # The weight is adjustable; only explicitly selected controls are injected.
        shape_tokens = {
            'height': {
                'Thấp': 'shorter adult woman, petite stature, shorter legs',
                'Trung bình': 'average adult female height, balanced leg length',
                'Cao': 'tall adult woman, long vertical proportions',
                'Chân dài': 'long legs, long-legged proportions, elongated lower body'
            },
            'bust': {
                'Nhỏ tự nhiên': 'small natural bust, subtle chest proportions',
                'Tự nhiên': 'natural medium bust, anatomically balanced chest',
                'Đầy đặn': 'full natural bust, fuller chest proportions',
                'Rất đầy đặn': 'very full natural bust, prominent but realistic chest proportions'
            },
            'waist': {
                'Tự nhiên': 'natural waist width, realistic torso proportions',
                'Thon': 'slim defined waist, narrower midsection',
                'Rất thon': 'very slim defined waist, distinctly narrow midsection'
            },
            'hips': {
                'Hẹp': 'narrow hips, slim pelvic silhouette',
                'Cân đối': 'balanced hip width, proportional pelvis',
                'Rộng': 'wide hips, fuller hip silhouette',
                'Rất rộng': 'very wide hips, pronounced hip width'
            },
            'curves': {
                'Thẳng': 'straight body silhouette, minimal waist-to-hip contrast',
                'Cân đối': 'balanced feminine body proportions, moderate natural curves',
                'Cong quyến rũ': 'curvy feminine figure, pronounced waist-to-hip contrast',
                'Đồng hồ cát': 'hourglass figure, narrow defined waist, full hips, balanced bust-to-hip proportions'
            },
            'thighs': {
                'Thon': 'slim thighs, narrow upper legs',
                'Cân đối': 'balanced thigh volume, proportional upper legs',
                'Đầy đặn': 'fuller thighs, fuller upper-leg volume',
                'Săn chắc': 'toned firm thighs, athletic upper legs'
            },
            'muscle': {
                'Mềm mại': 'soft natural physique, gentle muscle definition',
                'Tự nhiên': 'natural untrained physique, subtle muscle definition',
                'Săn chắc': 'toned physique, visible but moderate muscle definition',
                'Thể thao': 'athletic physique, defined functional musculature'
            }
        }
        body_weight = float(c.get('body_shape_strength', 1.55))
        if not 1.0 <= body_weight <= 1.8:
            raise ValueError('Độ ưu tiên vóc dáng phải từ 1.0 đến 1.8')
        selected_shape = [
            f'({shape_tokens[k][v]}:{body_weight:.2f})'
            for k, v in c.get('body_shape', {}).items()
            if k in shape_tokens and v in shape_tokens[k]
        ]
        if selected_shape:
            c['prompt'] = c['prompt'] + ', ' + ', '.join(selected_shape)
            c['prompt'] += ', (clearly defined overall body silhouette:1.3), (consistent body proportions from shoulders to feet:1.25), (visible waist and hip proportions:1.2)'
            c['negative'] += ', contradictory body proportions, undefined waist, straight rectangular torso, short legs, narrow hips, overly wide waist, inconsistent anatomy'
        skin_tokens = {
            'Trắng sáng': 'fair light skin tone',
            'Trắng hồng': 'fair skin with a soft pink undertone',
            'Trắng tự nhiên': 'natural fair skin tone',
            'Vàng sáng': 'light warm golden skin tone',
            'Vàng tự nhiên': 'natural warm golden skin tone',
            'Da bánh mật': 'warm honey-brown skin tone',
            'Da nâu': 'rich natural brown skin tone'
        }
        skin_token = skin_tokens.get(c.get('skin_tone', 'Theo prompt'))
        if skin_token:
            skin_weight = 1.55
            c['prompt'] += f', ({skin_token}:{skin_weight:.2f}), (consistent skin color over face, neck, arms and legs:1.25), (natural realistic skin pigmentation:1.2)'
            # Suppress competing complexion descriptions so the selected tone is not diluted.
            c['negative'] += ', overly pale skin, excessively dark skin, orange skin, gray skin, patchy skin tone, mismatched face and body skin color'
        accessory_prompts = [x.get('prompt','').strip() for x in c.get('accessories', []) if x.get('enabled', True) and x.get('prompt','').strip()]
        if accessory_prompts: c['prompt'] += ', ' + ', '.join(accessory_prompts)
        if c['camera']=='Toàn thân':c['negative']+=', close-up, cropped legs, cropped feet, out of frame'
        if not (0<=c['face_weight']<=2 and 0<c['detail_denoise']<=1 and 1<=c['detail_steps']<=100):raise ValueError('Thông số nâng cao không hợp lệ')
        if not (0<=c['face_v2']<=3 and 0<=c['face_start']<c['face_end']<=1 and 0<=c['face_lora']<=2 and 0<=c['lora_strength']<=2):raise ValueError('Kiểm tra trọng số và Start/End.')
        if sweep and (not c['face_enabled'] or c['angles']):raise ValueError('Thử Weight cần bật FaceID và tắt 3 góc.')
        assert c['model'] and c['prompt'],'Chọn model và nhập prompt.'
        assert all(64<=c[k]<=1536 and c[k]%8==0 for k in ['width','height']),'Kích thước phải là bội số 8, tối đa 1536.'
        assert 1<=c['count']<=100 and 1<=c['steps']<=100 and 0<=c['cfg']<=30 and 0<c['denoise']<=1 and -1<=c['seed']<2**64,'Thông số không hợp lệ.'
        if c['face_enabled'] and not c['face']:raise ValueError('FaceID đang bật: hãy chọn ảnh tham chiếu.')
        for k in ['source']+(['face'] if c['face_enabled'] else []):
            if c[k] and not Path(c[k]).is_file():raise ValueError('Không tìm thấy '+k)
    except Exception as e:messagebox.showerror('Lỗi',str(e));return
    stop.clear();busy=True;go.configure(state='disabled');views=['front view, facing camera','strict side profile, 90 degree view','rear view, back facing camera'] if c['angles'] else ['']*c['count'];views=['']*4 if sweep else views;run_started=time.monotonic();total_text.set(f"Tổng: 0/{len(views)} ảnh");overall.configure(value=0);live("wait",None,"Đang chuẩn bị")
    def worker():
        try:
            info=engine.api('/object_info');src=engine.upload(c['source']) if c['source'] else None;face=engine.upload(c['face']) if c['face_enabled'] else None
            q.put(('status',f'FaceID: {bool(face)} | FaceDetailer: {c["detail"]} | 3 góc: {c["angles"]}'))
            if c['pose']:c['pose_uploaded']=engine.upload(c['pose'])
            fixed=c["seed"] if c["seed"]>=0 else random.randrange(2**32)
            for i,angle in enumerate(views):
                if stop.is_set():raise RuntimeError("Đã dừng.")
                started=time.monotonic()
                job=dict(c);job['seed']=c['seed'] if c['seed']>=0 else random.randrange(2**32)
                if c['angles']:job['seed']=fixed
                if sweep:job.update(seed=fixed,face_weight=[0.65,.85,1.,1.2][i])
                q.put(('status',f'Seed: {job["seed"]}'))
                q.put(('status',f'Đang tạo ảnh {i+1}/{len(views)}'))
                graph=engine.graph(job,info,src,face,angle)
                q.put(('status','Workflow: '+', '.join(n['class_type'] for n in graph.values())))
                for data in engine.execute(graph,stop,lambda phase,pct,label:q.put(("live",(phase,pct,f"Ảnh {i+1}/{len(views)} | {label}")))):
                    path=OUT/(uuid.uuid4().hex+'.png');path.write_bytes(data);path.with_suffix('.json').write_text(json.dumps({**job,'angle':angle,'seconds':round(time.monotonic()-started,2),'workflow':graph},ensure_ascii=False,indent=2),encoding='utf-8');q.put(('image',path))
                q.put(('status',f'Ảnh {i+1}: {time.monotonic()-started:.1f} giây | Weight {job["face_weight"]}'))
                q.put(('progress',(i+1,len(views))))
            q.put(('status','Hoàn thành. Ảnh đã lưu.'));q.put(('live',('success',100,'Hoàn thành')))
        except Exception as e:q.put(('status','Lỗi: '+str(e)));q.put(('live',('error',0,'Đã dừng' if stop.is_set() else 'Lỗi')))
        finally:q.put(('done',None))
    threading.Thread(target=worker,daemon=True).start()
go=ttk.Button(footer,text='TẠO ẢNH',command=run);go.pack(fill='x')
bar=ttk.Frame(footer);bar.pack(fill='x');ttk.Button(bar,text='Dừng',command=stop.set).pack(side='left',expand=True,fill='x');ttk.Button(bar,text='Thử 4 Weight',command=lambda:run(True)).pack(side='left',expand=True,fill='x');ttk.Button(bar,text='Thư mục ảnh',command=lambda:os.startfile(OUT)).pack(side='left',expand=True,fill='x')
ttk.Label(right,text='Ảnh kết quả',font=('Segoe UI',18)).pack();preview=ttk.Label(right);preview.pack(fill='both',expand=True);gallery=tk.Listbox(right,height=4,bg='#252d3b',fg='white');gallery.pack(fill='x')
def show(path):
    im=Image.open(path);im.thumbnail((max(180,right.winfo_width()-25),max(150,root.winfo_height()-410)));photo=ImageTk.PhotoImage(im);preview.configure(image=photo);preview.image=photo
gallery.bind('<<ListboxSelect>>',lambda e:show(files[gallery.curselection()[0]]) if gallery.curselection() else None)
def use_face():
    if gallery.curselection():path=files[gallery.curselection()[0]]
    elif files:path=files[-1]
    else:return
    V['face'].set(str(path));face_on.set(True)
def face_preview(*args):
    try:
        im=Image.open(V['face'].get());im.thumbnail((120,120));photo=ImageTk.PhotoImage(im);ref.configure(image=photo);ref.image=photo
    except Exception:ref.configure(image='');ref.image=None
ref=ttk.Label(right);ref.pack();V['face'].trace_add('write',face_preview)
ttk.Button(right,text='Dùng ảnh kết quả làm FaceID (khóa tham chiếu)',command=use_face).pack(fill='x')
def reuse_seed():
    if not files:return
    path=files[gallery.curselection()[0]] if gallery.curselection() else files[-1]
    V['seed'].set(str(json.loads(path.with_suffix('.json').read_text(encoding='utf-8'))['seed']))
ttk.Button(right,text='Dùng lại seed ảnh đã chọn',command=reuse_seed).pack(fill='x')
def compare():
    if not files:return
    path=files[gallery.curselection()[0]] if gallery.curselection() else files[-1]
    other=filedialog.askopenfilename(title='Chọn ảnh so sánh',filetypes=[('Ảnh','*.png *.jpg *.jpeg *.webp')])
    if not other:return
    top=tk.Toplevel(root);top.title('So sánh ảnh');top.photos=[]
    for name,p in [('Kết quả',path),('Ảnh so sánh',other)]:
        frame=ttk.Frame(top);frame.pack(side='left');ttk.Label(frame,text=name).pack();im=Image.open(p);im.thumbnail((root.winfo_screenwidth()//2-60,root.winfo_screenheight()-160));photo=ImageTk.PhotoImage(im);top.photos.append(photo);ttk.Label(frame,image=photo).pack()
def refine_selected():
    if busy:return
    path=files[gallery.curselection()[0]] if gallery.curselection() else (files[-1] if files else filedialog.askopenfilename(filetypes=[('Ảnh','*.png *.jpg *.jpeg *.webp')]))
    if path:run(refine_path=path)
ttk.Button(right,text='Sửa riêng khuôn mặt',command=refine_selected).pack(fill='x')
def restore_selected_settings():
    try:
        if not files:raise ValueError('Chưa có ảnh trong thư viện')
        path=files[gallery.curselection()[0]] if gallery.curselection() else files[-1]
        sidecar=path.with_suffix('.json')
        if not sidecar.is_file():raise FileNotFoundError('Ảnh này chưa có metadata JSON')
        load(json.loads(sidecar.read_text(encoding='utf-8')))
        messagebox.showinfo('Khôi phục','Đã khôi phục thông số từ ảnh đã chọn.')
    except Exception as e:messagebox.showerror('Khôi phục thông số',str(e))
ttk.Button(right,text='Khôi phục thông số ảnh đã chọn',command=restore_selected_settings).pack(fill='x')
def zoom_face():
    path=files[gallery.curselection()[0]] if gallery.curselection() else (files[-1] if files else None)
    if not path:return
    top=tk.Toplevel(root);top.title('Phóng ảnh – kéo để xem chi tiết');im=Image.open(path);im=im.resize((im.width*2,im.height*2),Image.Resampling.LANCZOS);top.photo=ImageTk.PhotoImage(im);cv=tk.Canvas(top,width=800,height=650);cv.pack(fill='both',expand=True);cv.create_image(0,0,anchor='nw',image=top.photo);cv.configure(scrollregion=cv.bbox('all'));cv.bind('<ButtonPress-1>',lambda e:cv.scan_mark(e.x,e.y));cv.bind('<B1-Motion>',lambda e:cv.scan_dragto(e.x,e.y,gain=1))
ttk.Button(right,text='Phóng ảnh kiểm tra mặt',command=zoom_face).pack(fill='x')
ttk.Button(right,text='So sánh ảnh cạnh nhau',command=compare).pack(fill='x')
vram=tk.StringVar(value='VRAM: chưa đo');ttk.Label(right,textvariable=vram).pack()
def monitor():
    def read():
        try:
            d=engine.api('/system_stats')['devices'][0];q.put(('vram',f'VRAM: {(d["vram_total"]-d["vram_free"])/2**30:.2f} / {d["vram_total"]/2**30:.2f} GiB'))
        except Exception:q.put(('vram','VRAM: không đọc được'))
    threading.Thread(target=read,daemon=True).start();root.after(10000,monitor)
root.after(1000,monitor)
log=tk.Text(right,height=4,bg='#252d3b',fg='white');log.pack(fill='x')
def poll():
    global busy
    try:
        while True:
            k,v=q.get_nowait()
            if k=='status':
                status.set(v[:1500]);line=str(datetime.datetime.now())+' '+v+'\n';log.insert('end',line);log.see('end')
                with (BASE/'studio.log').open('a',encoding='utf-8') as f:f.write(line)
            elif k=='vram':vram.set(v)
            elif k=='progress':overall.configure(value=100*v[0]/v[1]);total_text.set(f'Tổng: {v[0]}/{v[1]} ảnh — {100*v[0]/v[1]:.0f}% đã lưu')
            elif k=='live':live(*v)
            elif k=='image':files.append(v);gallery.insert('end',v.name+' | seed '+str(json.loads(v.with_suffix('.json').read_text(encoding='utf-8'))['seed']));show(v)
            elif k=='done':busy=False;go.configure(state='normal')
    except queue.Empty:pass
    if busy:
        sec=int(time.monotonic()-run_started);clock.set(f"{sec//60:02d}:{sec%60:02d}")
    root.after(150,poll)
# Start with a fresh, unsaved configuration on every launch.
# Existing settings.json remains on disk as a backup, but is never auto-loaded.
def reset_to_new_profile():
    blank = {
        'prompt': 'Full body fashion photograph, head to toe, feet visible, adult woman, natural skin texture, detailed eyes, wide shot',
        'negative': 'blurry, bad anatomy, extra limbs, cropped feet, close-up, plastic skin, watermark',
        'lora_enabled': False,
        'smart_negative': '',
        'face_enabled': False,
        'identity_base': False,
        'dual': True,
        'detail': False,
        'angles': False,
        'width': '832',
        'height': '1216',
        'count': '1',
        'steps': '28',
        'cfg': '5',
        'denoise': '0.55',
        'sampler': 'dpmpp_2m_sde',
        'scheduler': 'karras',
        'seed': '-1',
        'upscale': 'Không',
        'source': '',
        'face': '',
        'face_weight': '0.8',
        'face_v2': '1.0',
        'face_start': '0',
        'face_end': '1',
        'face_lora': '0.6',
        'lora_strength': '0.8',
        'face_size': '768',
        'face_feather': '20',
        'detail_steps': '20',
        'detail_denoise': '0.4',
        'camera': 'Theo prompt',
        'controlnet': '',
        'pose': '',
        'pose_strength': '0.8',
        'model': V['model'].get(),
        'lora': '',
        'lora2': '',
        'lora3': '',
        'lora_base': 'Auto',
        'lora_base2': 'Auto',
        'lora_base3': 'Auto',
        'lora_strength2': '0.8',
        'lora_strength3': '0.8',
        'lora_clip': '',
        'lora_clip2': '',
        'lora_clip3': '',
        'lora_trigger': '',
        'lora_trigger2': '',
        'lora_trigger3': ''
    }
    for key,var in V.items():
        if key in blank: var.set(blank[key])
    reset_body_shape()
    accessory_items.clear(); refresh_accessory_summary()
    prompt.delete('1.0','end');prompt.insert('1.0',blank['prompt'])
    neg.delete('1.0','end');neg.insert('1.0',blank['negative'])
    for key,var in smart_vars.items():var.set(False)
    for role,fields in role_vars.items():
        for key,var in fields.items():
            defaults={'file':'','base_model':'Auto','model_strength':'0.8','clip_strength':'0.8','trigger':'','enabled':False}
            var.set(defaults[key])
    lora_on.set(False);face_on.set(False);identity_base.set(False)
    dual.set(True);detail.set(False);angles.set(False)
    char_name.set('')

# Restore the last working session on launch; fall back to a clean profile only once.
SESSION_FILE = BASE / 'last_session.json'
try:
    if SESSION_FILE.is_file():
        load(SESSION_FILE)
        status.set('Đã khôi phục phiên làm việc gần nhất.')
    else:
        reset_to_new_profile()
except Exception as e:
    reset_to_new_profile()
    status.set('Không thể khôi phục phiên trước: ' + str(e))
# Load the existing output gallery on startup, preserving image/JSON pairs.
for existing in sorted(OUT.glob('*.png'),key=lambda p:p.stat().st_mtime):
    files.append(existing)
    try:
        meta=json.loads(existing.with_suffix('.json').read_text(encoding='utf-8'))
        gallery.insert('end',existing.name+' | seed '+str(meta.get('seed','?')))
    except Exception:
        gallery.insert('end',existing.name+' | no metadata')
refresh_characters()

# Auto-save the complete UI state after a short debounce whenever a control changes.
_autosave_job = None
def schedule_autosave(*_):
    global _autosave_job
    if _autosave_job is not None:
        try: root.after_cancel(_autosave_job)
        except Exception: pass
    _autosave_job = root.after(450, autosave_session)

def autosave_session():
    global _autosave_job
    _autosave_job = None
    try:
        SESSION_FILE.write_text(json.dumps(config(), ensure_ascii=False, indent=2), encoding='utf-8')
    except Exception as e:
        status.set('Lỗi tự lưu phiên: ' + str(e))

for var in list(V.values()) + [v for fields in role_vars.values() for v in fields.values()] + list(body_shape_vars.values()) + [skin_tone_var, lora_on, face_on, identity_base, dual, detail, angles] + list(smart_vars.values()):
    var.trace_add('write', schedule_autosave)
prompt.bind('<KeyRelease>', schedule_autosave)
neg.bind('<KeyRelease>', schedule_autosave)

def close_studio():
    autosave_session()
    root.destroy()

root.protocol('WM_DELETE_WINDOW', close_studio)
root.after(150,poll);root.mainloop()
