import time, subprocess, sys, tkinter as tk, numpy as np
from PIL import Image, ImageTk
import mac, panel, checker as c
from pretend import screen
def lines(im):
    H=im.height;k=H/1080
    g=im.crop((int(8*k),int(H-332*k),int(209*k),int(H-7*k)))
    for sc in (1,2,3):
        t=time.perf_counter(); r=c.ocr(g,scale=sc,invert=True); print(f"    scan {im.size} x{sc} {(time.perf_counter()-t)*1000:.0f}ms",[(int(l[0]),int(l[1]),l[2]) for l in r],flush=True)
for size in ((1920,1080),(1804,1015)):
    im=screen(ticket=False).resize(size,Image.LANCZOS); lines(im)
    s=c.Schedule(); t=time.perf_counter(); print("    scan update",s.update(im),s.complete,s.ordered(),s.top,s.bottom,s.fits,s.unreadable,f"{time.perf_counter()-t:.1f}s",flush=True)
root=tk.Tk(); root.overrideredirect(True); root.geometry("10x10+-9000+-9000")
pic,_=panel.render("VALID","VALID",["x"],None,1)
rgba=mac.see_through(pic,panel.CLEAR); keep=[]; hs=[]
def make(top,kind,im,y):
    top.configure(bg="systemTransparent")
    if kind=="label": w=tk.Label(top,bg="systemTransparent",bd=0,highlightthickness=0); 
    else: w=tk.Canvas(top,bg="systemTransparent",highlightthickness=0,width=im.width,height=im.height)
    w.pack(); h=mac.float_window(top,clear="systemTransparent",alpha=.96); p=ImageTk.PhotoImage(im); keep.append(p)
    w.config(image=p) if kind=="label" else w.create_image(0,0,image=p,anchor="nw")
    mac.place(h,100,y,im.width,im.height); hs.append((kind,im.mode,y,h[1] is not None,im.size))
back=tk.Toplevel(root); back.geometry("700x700+50+60"); back.configure(bg="#308030")
make(root,"label",rgba,120)
def top(): t=tk.Toplevel(root); t.overrideredirect(True); return t
make(top(),"label",rgba,240); make(top(),"canvas",rgba,360); make(top(),"canvas",pic,480); make(top(),"label",pic,600)
def look():
    subprocess.run(["screencapture","-x","p.png"]); im=Image.open("p.png").convert("RGB"); n=im.width/root.winfo_screenwidth()
    for kind,mode,y,found,size in hs:
        a=np.asarray(im.crop((int(100*n),int(y*n),int((100+size[0])*n),int((y+size[1])*n)))).reshape(-1,3); print("    scan panel",kind,mode,"native",found,"dark share",round(float((a.sum(1)<120).mean()),2),flush=True)
    im.crop((0,0,int(800*n),int(800*n))).save("shots/probe.png"); root.destroy()
root.after(3000,look); root.mainloop()
