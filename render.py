#!/usr/bin/env python3
"""Render animated scenes from JSON to MP4. Requires Pillow and FFmpeg."""
from __future__ import annotations
import json, math, os, subprocess, sys
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

def load_font(path, size):
    candidates = [path] if path else []
    candidates += ["NotoSansBengali-Regular.ttf", "NotoSansBengali.ttf",
                   "DejaVuSans.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"]
    for candidate in candidates:
        if candidate:
            try: return ImageFont.truetype(candidate, size)
            except OSError: pass
    return ImageFont.load_default()

def ease(p, mode="smooth"):
    p=max(0.0,min(1.0,p))
    if mode=="linear": return p
    if mode=="ease_in": return p*p
    if mode=="ease_out": return 1-(1-p)*(1-p)
    if mode in ("ease_in_out", "smooth", "smoothstep"): return p*p*(3-2*p)
    raise ValueError(f"Unsupported easing mode: {mode}")

def value_at(obj, t, duration):
    out=dict(obj)
    start=float(obj.get("start",0)); end=float(obj.get("end",duration))
    p=ease((t-start)/max(end-start,1e-6),obj.get("easing","smooth"))
    for key,val in obj.get("to",{}).items():
        base=obj.get(key,val)
        if isinstance(base,(int,float)) and isinstance(val,(int,float)):
            out[key]=base+(val-base)*p
    return out

def rgba(color, opacity=1):
    c=Image.new("RGBA",(1,1),color).getpixel((0,0))
    return (*c[:3],max(0,min(255,int(255*opacity))))

def draw_person(layer, obj, t):
    d=ImageDraw.Draw(layer); x,y=obj["x"],obj["y"]; s=obj.get("size",180)
    skin=obj.get("skin","#F2C6A0"); shirt=obj.get("shirt",obj.get("color","#2563EB"))
    pants=obj.get("pants","#263238"); hair=obj.get("hair","#202124")
    walk=math.sin(t*8) if obj.get("walk") else 0
    arm=walk*s*.13; leg=walk*s*.16; lw=max(3,int(s*.045))
    head=s*.19; neck=y-s*.69; hip=y-s*.32
    # legs, torso, arms
    d.line((x,hip,x-leg,y),fill=pants,width=lw)
    d.line((x,hip,x+leg,y),fill=pants,width=lw)
    d.line((x,neck,x,hip),fill=shirt,width=max(lw,int(s*.12)))
    d.line((x,neck+s*.06,x-s*.20-arm,hip-s*.02),fill=skin,width=lw)
    d.line((x,neck+s*.06,x+s*.20+arm,hip-s*.02),fill=skin,width=lw)
    # head and hair
    d.ellipse((x-head,neck-2*head,x+head,neck),fill=skin)
    d.pieslice((x-head,neck-2*head,x+head,neck),180,360,fill=hair)
    # eyes and mouth; speech can be a list of [start,end] intervals
    eye_y=neck-head*.82
    d.ellipse((x-head*.48,eye_y,x-head*.30,eye_y+head*.18),fill="#222222")
    d.ellipse((x+head*.30,eye_y,x+head*.48,eye_y+head*.18),fill="#222222")
    speaking=any(a<=t<=b for a,b in obj.get("speaking",[]))
    mouth_y=neck-head*.28
    if speaking and int(t*10)%2==0:
        d.ellipse((x-head*.22,mouth_y-head*.04,x+head*.22,mouth_y+head*.22),fill="#7A263A")
    else:
        d.arc((x-head*.22,mouth_y-head*.08,x+head*.22,mouth_y+head*.18),0,180,fill="#7A263A",width=max(2,lw//3))

def draw_object(frame, obj, t, duration, font_path):
    o=value_at(obj,t,duration); kind=o["type"]; x=o.get("x",0); y=o.get("y",0)
    opacity=float(o.get("opacity",1))
    layer=Image.new("RGBA",frame.size,(0,0,0,0)); d=ImageDraw.Draw(layer)
    color=rgba(o.get("color","#000000"),opacity)
    if kind=="circle":
        r=o["r"]; d.ellipse((x-r,y-r,x+r,y+r),fill=color)
    elif kind=="rect":
        w,h=o["w"],o["h"]; d.rectangle((x-w/2,y-h/2,x+w/2,y+h/2),fill=color)
    elif kind=="text":
        f=load_font(font_path,int(o.get("size",40)))
        text=o["text"]; max_width=o.get("max_width")
        if max_width:
            words=text.split(); lines=[]; line=""
            for word in words:
                test=(line+" "+word).strip()
                if d.textbbox((0,0),test,font=f)[2] > max_width and line:
                    lines.append(line); line=word
                else: line=test
            if line: lines.append(line)
            text="\n".join(lines)
        d.multiline_text((x,y),text,font=f,fill=color,anchor=o.get("anchor","mm"),
                         align=o.get("align","center"),spacing=o.get("spacing",8))
    elif kind=="person":
        draw_person(layer,o,t)
        if opacity < 1:
            alpha=layer.getchannel("A").point(lambda a: int(a*max(0,min(1,opacity))))
            layer.putalpha(alpha)
    elif kind=="image":
        path=Path(o["src"])
        if not path.exists(): raise FileNotFoundError(f"Image asset not found: {path}")
        im=Image.open(path).convert("RGBA").resize((int(o["w"]),int(o["h"])))
        if opacity<1: im.putalpha(im.getchannel("A").point(lambda a:int(a*opacity)))
        layer.alpha_composite(im,(int(x-o["w"]/2),int(y-o["h"]/2)))
    else: raise ValueError(f"Unknown object type: {kind}")
    frame.alpha_composite(layer)

def validate(cfg):
    if not isinstance(cfg.get("scenes"),list) or not cfg["scenes"]:
        raise ValueError("scene JSON must contain a non-empty 'scenes' array")
    fps=int(cfg.get("fps",24)); w=int(cfg.get("width",1280)); h=int(cfg.get("height",720))
    if not (1<=fps<=60 and 16<=w<=3840 and 16<=h<=2160):
        raise ValueError("Use fps 1-60, width 16-3840 and height 16-2160")
    for i,sc in enumerate(cfg["scenes"]):
        if float(sc.get("duration",0))<=0: raise ValueError(f"Scene {i+1}: duration must be positive")
        for obj in sc.get("objects",[]):
            if obj.get("type") not in {"circle","rect","text","person","image"}:
                raise ValueError(f"Scene {i+1}: unsupported object type {obj.get('type')!r}")
    return w,h,fps

def main(src,out):
    cfg=json.loads(Path(src).read_text(encoding="utf-8")); w,h,fps=validate(cfg)
    audio=cfg.get("audio")
    if audio and not Path(audio).is_file():
        raise FileNotFoundError(f"Audio file not found: {audio}")
    cmd=["ffmpeg","-y","-loglevel","error","-f","rawvideo","-pix_fmt","rgba",
         "-s",f"{w}x{h}","-r",str(fps),"-i","-","-an","-c:v","libx264",
         "-pix_fmt","yuv420p",out]
    proc=subprocess.Popen(cmd,stdin=subprocess.PIPE)
    try:
        for sc in cfg["scenes"]:
            duration=float(sc["duration"]); total=math.ceil(duration*fps)
            for i in range(total):
                t=i/fps; frame=Image.new("RGBA",(w,h),sc.get("background","#FFFFFF"))
                for obj in sc.get("objects",[]): draw_object(frame,obj,t,duration,cfg.get("font"))
                proc.stdin.write(frame.tobytes())
        proc.stdin.close()
        if proc.wait()!=0: raise RuntimeError("FFmpeg failed while encoding the video")
    except Exception:
        if proc.stdin and not proc.stdin.closed: proc.stdin.close()
        proc.kill(); raise
    if audio:
        temp=str(Path(out).with_name(Path(out).stem+"_audio.mp4"))
        subprocess.run(["ffmpeg","-y","-loglevel","error","-i",out,"-i",audio,
                        "-map","0:v:0","-map","1:a:0","-c:v","copy","-c:a","aac",
                        "-shortest",temp],check=True)
        os.replace(temp,out)

if __name__=="__main__":
    if len(sys.argv)!=3: sys.exit("Usage: python render.py scene.json output.mp4")
    try: main(sys.argv[1],sys.argv[2])
    except Exception as exc: sys.exit(f"Render error: {exc}")
