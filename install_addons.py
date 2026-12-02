from pathlib import Path
import subprocess as s, urllib.request as u, sys
default=Path.home()/'Downloads'/'ComfyUI_windows_portable'
def valid(p):return (p/'ComfyUI'/'main.py').is_file() and (p/'python_embeded'/'python.exe').is_file()
root=next((p for p in [default,default/'ComfyUI_windows_portable'] if valid(p)),None)
if root is None:
    from tkinter import Tk,filedialog
    win=Tk();win.withdraw();chosen=filedialog.askdirectory(title='Chon thu muc ComfyUI portable');win.destroy()
    if not chosen:sys.exit('Da huy.')
    root=Path(chosen)
    if not valid(root) and valid(root/'ComfyUI_windows_portable'):root=root/'ComfyUI_windows_portable'
print('ComfyUI:',root,flush=True)
comfy=root/'ComfyUI';py=root/'python_embeded'/'python.exe'
if not py.is_file() or not (comfy/'main.py').is_file():sys.exit('Khong tim thay ComfyUI portable.')
def run(*args):s.check_call([str(a) for a in args])
for name,url in [('ComfyUI_IPAdapter_plus','https://github.com/cubiq/ComfyUI_IPAdapter_plus.git'),('ComfyUI-Impact-Pack','https://github.com/ltdrdata/ComfyUI-Impact-Pack.git'),('ComfyUI-Impact-Subpack','https://github.com/ltdrdata/ComfyUI-Impact-Subpack.git')]:
    dest=comfy/'custom_nodes'/name
    if not dest.exists():run('git','clone',url,dest)
    if (dest/'requirements.txt').exists():run(py,'-m','pip','install','-r',dest/'requirements.txt')
run(py,'-m','pip','install','insightface','onnxruntime')
models=comfy/'models'
items=[('ipadapter/ip-adapter-faceid-plusv2_sdxl.bin','https://huggingface.co/h94/IP-Adapter-FaceID/resolve/main/ip-adapter-faceid-plusv2_sdxl.bin'),('loras/ip-adapter-faceid-plusv2_sdxl_lora.safetensors','https://huggingface.co/h94/IP-Adapter-FaceID/resolve/main/ip-adapter-faceid-plusv2_sdxl_lora.safetensors'),('clip_vision/CLIP-ViT-H-14-laion2B-s32B-b79K.safetensors','https://huggingface.co/h94/IP-Adapter/resolve/main/models/image_encoder/model.safetensors'),('ultralytics/bbox/face_yolov8m.pt','https://huggingface.co/Bingsu/adetailer/resolve/main/face_yolov8m.pt'),('upscale_models/RealESRGAN_x4plus.pth','https://github.com/xinntao/Real-ESRGAN/releases/download/v0.1.0/RealESRGAN_x4plus.pth')]
for name,url in items:
    path=models/name;path.parent.mkdir(parents=True,exist_ok=True)
    if not path.exists():
        print('Downloading',name,flush=True);tmp=path.with_suffix(path.suffix+'.part');u.urlretrieve(url,tmp);tmp.replace(path)
print('Hoan thanh. Khoi dong lai ComfyUI. InsightFace co the tai buffalo_l lan dau.')
