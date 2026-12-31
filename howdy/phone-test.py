#!/usr/bin/python3
"""Watches for infrared from other devices for 20 seconds, our light off. Saves no pictures."""
import sys,time,hashlib,numpy as np,cv2,dlib
sys.path.insert(0,"/lib/security/howdy")
import recorders.video_capture as vc
det=dlib.get_frontal_face_detector()
input("Hold your phone facing you. Press Enter, then lock and unlock it with your face 3 times. ")
r=vc.InfraredReader(vc.find_camera()); t0=time.monotonic(); n=0; hits=[]; seen=set(); dup=0
while time.monotonic()-t0<20:
    f=r._frame()
    if f is None: print("camera stopped"); break
    n+=1; h=hashlib.md5(f.tobytes()).digest(); dup+=h in seen; seen.add(h)
    p=np.percentile(f[::4,::4],99)-64
    if p>60: hits.append((time.monotonic()-t0,p,f.copy() if len(hits)<12 else None))
r.release()
print("frames",n,"repeated",dup,"bright",len(hits),"| our light:",open(vc.LIGHT).read().strip())
print("times:"," ".join("%.2f:%.0f"%(t,p) for t,p,_ in hits[:40]))
for t,p,f in hits:
    if f is None: break
    g=np.clip((f.astype(float)-64)*255/max(p,1),0,255).astype(np.uint8)
    d=det(g,1); print("  %.2fs faces %d"%(t,len(d)),[(round(x.center().x/640,2),round(x.center().y/480,2)) for x in d])
print("COULD NOT READ THE CAMERA" if n < 600 else "DONE" + (": your phone (or another device) lights your face in infrared." if hits else ": no infrared seen."))
