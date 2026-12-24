#!/usr/bin/env python3
"""Render animated scenes from JSON to MP4. Requires Pillow and FFmpeg."""
from __future__ import annotations
import array, json, math, os, subprocess, sys
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from lip_sync import viseme_at, viseme_geometry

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

def load_audio_envelope(path, fps, sample_rate=8000):
    """Decode narration to a smoothed per-frame RMS envelope (language independent)."""
    result = subprocess.run(
        ["ffmpeg", "-v", "error", "-i", str(path), "-f", "s16le", "-ac", "1",
         "-ar", str(sample_rate), "-"],
        capture_output=True, check=True
    )
    samples = array.array("h")
    samples.frombytes(result.stdout[:len(result.stdout) - len(result.stdout) % 2])
    if sys.byteorder != "little":
        samples.byteswap()
    window = max(1, sample_rate // fps)
    levels = []
    previous = 0.0
    for start in range(0, len(samples), window):
        chunk = samples[start:start + window]
        if not chunk:
            break
        rms = math.sqrt(sum(value * value for value in chunk) / len(chunk))
        raw = max(0.0, min(1.0, (rms - 350.0) / 4200.0))
        previous = previous * 0.35 + raw * 0.65
        levels.append(previous)
    return levels


def rgba(color, opacity=1):
    c=Image.new("RGBA",(1,1),color).getpixel((0,0))
    return (*c[:3],max(0,min(255,int(255*opacity))))

def draw_person(layer, obj, t):
    """Draw an articulated cartoon character with walk, wave, blink and expression states."""
    d = ImageDraw.Draw(layer)
    x, y = float(obj["x"]), float(obj["y"])
    s = float(obj.get("size", 180))
    skin = obj.get("skin", "#F2C6A0")
    shirt = obj.get("shirt", obj.get("color", "#2563EB"))
    pants = obj.get("pants", "#263238")
    hair = obj.get("hair", "#202124")
    shoe = obj.get("shoes", "#292524")
    line = obj.get("outline", "#263238")
    lw = max(3, int(s * 0.035))
    head_r = s * 0.19
    neck_y = y - s * 0.69
    shoulder_y = y - s * 0.59
    hip_y = y - s * 0.31
    gait = math.sin(t * float(obj.get("walk_speed", 8))) if obj.get("walk") else 0.0
    stride = gait * s * 0.105
    arm_swing = -gait * s * 0.11
    pose = obj.get("arm_pose", "swing")
    # Ground shadow anchors the character visually.
    d.ellipse((x-s*.22, y-s*.025, x+s*.22, y+s*.025), fill=(30, 45, 55, 55))
    # Legs use two segments and visible shoes for a readable walking cycle.
    left_hip=(x-s*.055, hip_y); right_hip=(x+s*.055, hip_y)
    left_knee=(x-s*.08-stride*.45, y-s*.16)
    right_knee=(x+s*.08+stride*.45, y-s*.16)
    left_foot=(x-stride, y-s*.015); right_foot=(x+stride, y-s*.015)
    for hip,knee,foot in ((left_hip,left_knee,left_foot),(right_hip,right_knee,right_foot)):
        d.line((hip,knee,foot), fill=line, width=lw+3, joint="curve")
        d.line((hip,knee,foot), fill=pants, width=lw, joint="curve")
        fx,fy=foot
        d.rounded_rectangle((fx-s*.065,fy-s*.035,fx+s*.035,fy+s*.005),
                            radius=max(2,int(s*.018)),fill=shoe,outline=line,width=max(1,lw//3))
        d.ellipse((knee[0]-lw/2,knee[1]-lw/2,knee[0]+lw/2,knee[1]+lw/2),fill=pants)
    # Torso and neck.
    d.rounded_rectangle((x-s*.115, shoulder_y, x+s*.115, hip_y+s*.025),
                        radius=int(s*.045), fill=shirt, outline=line, width=max(1,lw//2))
    d.rounded_rectangle((x-s*.045, neck_y-s*.02, x+s*.045, neck_y+s*.07),
                        radius=int(s*.02), fill=skin)
    # Arms are independently articulated at shoulder and elbow.
    for side in (-1,1):
        shoulder=(x+side*s*.105, shoulder_y+s*.035)
        if pose=="wave" and side==int(obj.get("wave_side",1)):
            elbow=(x+side*s*.19, shoulder_y-s*.16+math.sin(t*5)*s*.015)
            hand=(x+side*s*.22, shoulder_y-s*.34)
        elif pose=="hands_on_hips":
            elbow=(x+side*s*.22, shoulder_y+s*.19)
            hand=(x+side*s*.13, hip_y-s*.015)
        else:
            elbow=(x+side*s*.18+arm_swing, shoulder_y+s*.19)
            hand=(x+side*s*.20+arm_swing*1.35, hip_y-s*.02)
        d.line((shoulder,elbow,hand),fill=line,width=lw+3,joint="curve")
        d.line((shoulder,elbow,hand),fill=skin,width=lw,joint="curve")
        d.ellipse((elbow[0]-lw/2,elbow[1]-lw/2,elbow[0]+lw/2,elbow[1]+lw/2),fill=skin)
        hr=s*.035
        d.ellipse((hand[0]-hr,hand[1]-hr,hand[0]+hr,hand[1]+hr),fill=skin,outline=line,width=1)
    # Head, ears, hair and facial features.
    head_box=(x-head_r,neck_y-2*head_r,x+head_r,neck_y)
    d.ellipse((x-head_r-s*.025,neck_y-head_r*.9,x-head_r*.55,neck_y-head_r*.35),fill=skin,outline=line,width=1)
    d.ellipse((x+head_r*.55,neck_y-head_r*.9,x+head_r+s*.025,neck_y-head_r*.35),fill=skin,outline=line,width=1)
    d.ellipse(head_box,fill=skin,outline=line,width=max(1,lw//3))
    d.pieslice(head_box,180,360,fill=hair)
    # Optional fringe gives the silhouette a less geometric look.
    d.polygon([(x-head_r*.95,neck_y-head_r*.94),(x-head_r*.25,neck_y-head_r*1.12),
               (x+head_r*.05,neck_y-head_r*.82),(x+head_r*.48,neck_y-head_r*1.03),
               (x+head_r*.95,neck_y-head_r*.88),(x+head_r*.75,neck_y-head_r*.48),
               (x-head_r*.8,neck_y-head_r*.5)],fill=hair)
    eye_y=neck_y-head_r*.78
    blink_period=float(obj.get("blink_period",3.7))
    blink=abs((t+float(obj.get("blink_offset",0.4)))%blink_period-0.12)<0.055
    look=float(obj.get("look",0))
    for side in (-1,1):
        ex=x+side*head_r*.39
        if blink:
            d.line((ex-head_r*.12,eye_y,ex+head_r*.12,eye_y),fill=line,width=max(2,lw//3))
        else:
            d.ellipse((ex-head_r*.12,eye_y-head_r*.10,ex+head_r*.12,eye_y+head_r*.12),fill="#FFFFFF")
            d.ellipse((ex+look-head_r*.045,eye_y-head_r*.035,ex+look+head_r*.045,eye_y+head_r*.055),fill="#202124")
        brow_y=eye_y-head_r*.19
        d.line((ex-head_r*.13,brow_y,ex+head_r*.10,brow_y-head_r*.025),fill=hair,width=max(2,lw//3))
    speaking=any(a<=t<=b for a,b in obj.get("speaking",[]))
    audio_level=float(obj.get("_audio_level",0.0)) if obj.get("lip_sync") else 0.0
    mouth_y=neck_y-head_r*.28
    expression=obj.get("expression","smile")
    viseme_state=obj.get("_viseme_state")
    if viseme_state:
        pose=viseme_state.get("viseme","REST")
        opening=float(viseme_state.get("opening",0.0))
        geometry=viseme_geometry(pose, opening)
        half_width=head_r*geometry["width"]
        height=max(1.0,head_r*geometry["height"])
        shape=geometry["shape"]
        if shape in ("closed","line","lip_bite"):
            y_offset=head_r*.025 if shape=="lip_bite" else 0
            d.line((x-half_width,mouth_y+y_offset,x+half_width,mouth_y+y_offset),
                   fill="#7A263A",width=max(2,lw//3))
        elif shape=="teeth":
            d.rounded_rectangle((x-half_width,mouth_y-height,x+half_width,mouth_y+height),
                                radius=max(1,int(height*.35)),fill="#8F263D",outline=line,width=1)
            d.line((x-half_width*.68,mouth_y,x+half_width*.68,mouth_y),
                   fill="#F7EBDD",width=max(1,lw//5))
        elif shape=="tongue":
            d.ellipse((x-half_width,mouth_y-height,x+half_width,mouth_y+height),
                      fill="#8F263D",outline=line,width=1)
            d.arc((x-half_width*.45,mouth_y,x+half_width*.45,mouth_y+height*.75),
                  5,175,fill="#F3A0A6",width=max(1,lw//5))
        else:
            d.ellipse((x-half_width,mouth_y-height,x+half_width,mouth_y+height),
                      fill="#8F263D",outline=line,width=1)
            if shape=="wide":
                d.line((x-half_width*.58,mouth_y-height*.45,x+half_width*.58,mouth_y-height*.45),
                       fill="#F7EBDD",width=max(1,lw//6))
    elif audio_level > 0.06:
        opening=head_r*(0.035+0.24*min(1.0,audio_level))
        d.ellipse((x-head_r*.19,mouth_y-opening,x+head_r*.19,mouth_y+opening),
                  fill="#8F263D",outline=line,width=1)
    elif speaking and int(t*9)%2==0:
        d.ellipse((x-head_r*.20,mouth_y-head_r*.05,x+head_r*.20,mouth_y+head_r*.24),fill="#8F263D",outline=line,width=1)
    elif expression=="sad":
        d.arc((x-head_r*.20,mouth_y-head_r*.05,x+head_r*.20,mouth_y+head_r*.24),190,350,fill="#7A263A",width=max(2,lw//3))
    elif expression=="surprised":
        d.ellipse((x-head_r*.10,mouth_y-head_r*.08,x+head_r*.10,mouth_y+head_r*.20),outline="#7A263A",width=max(2,lw//3))
    else:
        d.arc((x-head_r*.22,mouth_y-head_r*.10,x+head_r*.22,mouth_y+head_r*.20),5,175,fill="#7A263A",width=max(2,lw//3))


    # Polished facial and costume details: nose, cheek tint, eye highlights and shirt collar.
    nose_x=x+head_r*.035
    d.line((nose_x,eye_y+head_r*.10,nose_x-head_r*.035,eye_y+head_r*.25,
            nose_x+head_r*.045,eye_y+head_r*.27),fill="#B87968",width=max(1,lw//5))
    cheek_y=eye_y+head_r*.30
    for side in (-1,1):
        cx=x+side*head_r*.62
        d.ellipse((cx-head_r*.12,cheek_y-head_r*.035,cx+head_r*.12,cheek_y+head_r*.035),
                  fill=(232,125,125,42))
        if not blink:
            d.ellipse((x+side*head_r*.39-head_r*.018,eye_y-head_r*.025,
                       x+side*head_r*.39+head_r*.018,eye_y+head_r*.012),fill="#FFFFFF")
    # Neckline and collar make the torso read as clothing rather than a flat block.
    collar_y=shoulder_y+s*.025
    d.line((x-s*.055,collar_y,x,collar_y+s*.065,x+s*.055,collar_y),
           fill=line,width=max(2,lw//3))
    d.line((x-s*.085,hip_y-s*.13,x-s*.065,hip_y-s*.02),
           fill=rgba("#FFFFFF",0.28),width=max(1,lw//5))
    # Hair highlight gives the head a softer, more dimensional silhouette.
    d.arc((x-head_r*.78,neck_y-head_r*.94,x+head_r*.48,neck_y-head_r*.28),
          195,300,fill=rgba("#FFFFFF",0.22),width=max(1,lw//4))

def apply_camera(frame, camera, t, duration):
    """Apply an animated pan/zoom camera; x/y are pixel offsets from frame center."""
    if not camera:
        return frame
    start=float(camera.get("start",0)); end=float(camera.get("end",duration))
    p=ease((t-start)/max(end-start,1e-6),camera.get("easing","smooth"))
    origin=camera.get("from",{})
    target=camera.get("to",{})
    cx=frame.width/2 + float(origin.get("x",0)) + (float(target.get("x",origin.get("x",0)))-float(origin.get("x",0)))*p
    cy=frame.height/2 + float(origin.get("y",0)) + (float(target.get("y",origin.get("y",0)))-float(origin.get("y",0)))*p
    z0=float(origin.get("zoom",1)); z1=float(target.get("zoom",z0))
    zoom=z0+(z1-z0)*p
    if not 0.1 <= zoom <= 4:
        raise ValueError("Camera zoom must be between 0.1 and 4")
    cw,ch=frame.width/zoom,frame.height/zoom
    crop=frame.crop((cx-cw/2,cy-ch/2,cx+cw/2,cy+ch/2))
    return crop.resize(frame.size,Image.Resampling.LANCZOS)


def apply_transition(frame, transition, t, duration):
    """Fade a scene in and out through black to create a clean scene transition."""
    if not transition:
        return frame
    if isinstance(transition,str):
        transition={"type":transition}
    mode=transition.get("type","cut")
    if mode=="cut":
        return frame
    if mode!="fade":
        raise ValueError(f"Unsupported transition type: {mode}")
    fade=max(0.0,float(transition.get("duration",0.5)))
    if fade==0:
        return frame
    strength=min(1.0,max(0.0,t/fade),max(0.0,(duration-t)/fade))
    overlay=Image.new("RGBA",frame.size,(0,0,0,255))
    return Image.blend(overlay,frame,strength)



def draw_background(frame, background):
    """Draw a flat colour or a lightweight vertical gradient background."""
    if isinstance(background, str):
        frame.paste(Image.new("RGBA", frame.size, background))
        return
    if not isinstance(background, dict):
        raise ValueError("background must be a color string or gradient object")
    kind=background.get("type","gradient")
    if kind!="gradient":
        raise ValueError(f"Unsupported background type: {kind}")
    top=Image.new("RGBA",(1,1),background.get("top","#16233F")).getpixel((0,0))
    bottom=Image.new("RGBA",(1,1),background.get("bottom","#6B8FB3")).getpixel((0,0))
    bands=max(32,min(160,frame.height//8))
    d=ImageDraw.Draw(frame)
    for i in range(bands):
        p=i/max(1,bands-1)
        c=tuple(int(top[k]+(bottom[k]-top[k])*p) for k in range(3))
        y0=round(i*frame.height/bands)
        y1=round((i+1)*frame.height/bands)
        d.rectangle((0,y0,frame.width,y1),fill=(*c,255))
    # Atmospheric glow near the horizon.
    glow=background.get("glow")
    if glow:
        glow_layer=Image.new("RGBA",frame.size,(0,0,0,0))
        gd=ImageDraw.Draw(glow_layer)
        gx=float(glow.get("x",frame.width*.5)); gy=float(glow.get("y",frame.height*.58))
        radius=float(glow.get("radius",frame.width*.38))
        col=Image.new("RGBA",(1,1),glow.get("color","#FFFFFF")).getpixel((0,0))
        for j in range(10,0,-1):
            r=radius*j/10
            alpha=int(float(glow.get("opacity",0.10))*(11-j)/10*255)
            gd.ellipse((gx-r,gy-r,gx+r,gy+r),fill=(*col[:3],alpha))
        frame.alpha_composite(glow_layer)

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
        transition=sc.get("transition")
        if isinstance(transition,dict) and float(transition.get("duration",0.5))<0:
            raise ValueError(f"Scene {i+1}: transition duration cannot be negative")
        camera=sc.get("camera")
        if camera:
            for state in (camera.get("from",{}),camera.get("to",{})):
                if not 0.1<=float(state.get("zoom",1))<=4:
                    raise ValueError(f"Scene {i+1}: camera zoom must be between 0.1 and 4")
        for obj in sc.get("objects",[]):
            if obj.get("type") not in {"circle","rect","text","person","image"}:
                raise ValueError(f"Scene {i+1}: unsupported object type {obj.get('type')!r}")
    return w,h,fps

def main(src,out):
    cfg=json.loads(Path(src).read_text(encoding="utf-8")); w,h,fps=validate(cfg)
    audio=cfg.get("audio")
    if audio and not Path(audio).is_file():
        raise FileNotFoundError(f"Audio file not found: {audio}")
    wants_lip_sync = any(
        obj.get("type") == "person" and obj.get("lip_sync")
        for scene in cfg["scenes"] for obj in scene.get("objects", [])
    )
    if wants_lip_sync and not audio:
        raise ValueError("Set top-level 'audio' to use person lip_sync")
    envelope = load_audio_envelope(audio, fps) if wants_lip_sync else []
    frame_index = 0
    cmd=["ffmpeg","-y","-loglevel","error","-f","rawvideo","-pix_fmt","rgba",
         "-s",f"{w}x{h}","-r",str(fps),"-i","-","-an","-c:v","libx264",
         "-pix_fmt","yuv420p",out]
    proc=subprocess.Popen(cmd,stdin=subprocess.PIPE)
    try:
        for sc in cfg["scenes"]:
            duration=float(sc["duration"]); total=math.ceil(duration*fps)
            for i in range(total):
                t=i/fps; frame=Image.new("RGBA",(w,h),(0,0,0,255))
                draw_background(frame,sc.get("background","#FFFFFF"))
                for obj in sc.get("background_objects",[]):
                    draw_object(frame,obj,t,duration,cfg.get("font"))
                for obj in sc.get("objects",[]):
                    if obj.get("type") == "person" and (obj.get("lip_sync") or obj.get("phonemes")):
                        obj = dict(obj)
                        if obj.get("phonemes"):
                            obj["_viseme_state"] = viseme_at(t, obj["phonemes"])
                        elif obj.get("lip_sync"):
                            obj["_audio_level"] = envelope[frame_index] if frame_index < len(envelope) else 0.0
                    draw_object(frame,obj,t,duration,cfg.get("font"))
                frame=apply_camera(frame,sc.get("camera"),t,duration)
                frame=apply_transition(frame,sc.get("transition"),t,duration)
                proc.stdin.write(frame.tobytes())
                frame_index += 1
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
