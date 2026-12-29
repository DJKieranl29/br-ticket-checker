import io, os, time, subprocess, tkinter as tk, numpy as np
from PIL import Image, ImageTk
import mac, panel, Quartz as CG
from AppKit import NSImage, NSImageView
from Foundation import NSData, NSMakeRect
root=tk.Tk(); root.withdraw(); print("    scan tk",root.tk.call("info","patchlevel"),flush=True)
pic,_=panel.render("VALID","VALID",["x"],None,1)
rgba=mac.see_through(pic,panel.CLEAR); W,H=rgba.size; keep=[]; hs=[]; T="systemTransparent"; clicks=[]
back=tk.Toplevel(root); back.geometry("700x760+50+40"); back.configure(bg="#308030")
def make(name,clear=True,bg=T):
    i=len(hs); t=tk.Toplevel(root,bg=bg); t.overrideredirect(True)
    t.geometry(f"{W}x{H}+100+{90+90*i}"); cv=tk.Canvas(t,bg=bg,highlightthickness=0,width=W,height=H); cv.pack(fill="both",expand=True)
    h=mac.float_window(t,clear=T if clear else None,alpha=.96); mac.place(h,100,90+90*i,W,H)
    cv.bind("<Button-1>",lambda e:clicks.append((name,e.x,e.y))); hs.append((name,90+90*i)); return t,cv,h
def img(im): p=ImageTk.PhotoImage(im); keep.append(p); return p
def png(im): b=io.BytesIO(); im.save(b,"PNG"); return b.getvalue()
t,cv,h=make("later image"); root.after(1200,lambda cv=cv:cv.create_image(0,0,image=img(rgba),anchor="nw"))
t,cv,h=make("shape only"); root.after(1200,lambda cv=cv:cv.create_rectangle(0,0,W,H,fill="#101010"))
t,cv,h=make("image+shape"); root.after(1200,lambda cv=cv:(cv.create_rectangle(0,0,W,H,fill="#101010"),cv.create_image(0,0,image=img(rgba),anchor="nw")))
t,cv,h=make("solid window",False,"#14161c"); root.after(1200,lambda cv=cv:cv.create_image(0,0,image=img(pic),anchor="nw"))
t,cv,h=make("tk png"); keep.append(tk.PhotoImage(data=png(rgba))); root.after(1200,lambda cv=cv,p=keep[-1]:cv.create_image(0,0,image=p,anchor="nw"))
t,cv,h=make("native")
def native(n):
    d=png(rgba); im=NSImage.alloc().initWithData_(NSData.dataWithBytes_length_(d,len(d)))
    v=NSImageView.alloc().initWithFrame_(NSMakeRect(0,0,W,H)); v.setImage_(im); v.setImageScaling_(1); v.setAutoresizingMask_(18); n.contentView().addSubview_(v); keep.append(v)
root.after(1200,lambda n=h[1]:native(n))
def look():
    subprocess.run(["screencapture","-x","p.png"]); im=Image.open("p.png").convert("RGB"); n=im.width/root.winfo_screenwidth()
    for name,y in hs:
        a=np.asarray(im.crop((int(100*n),int(y*n),int((100+W)*n),int((y+H)*n)))).reshape(-1,3); print("    scan panel",name,"dark share",round(float((a.sum(1)<120).mean()),2),flush=True)
    im.crop((0,0,int(800*n),int(820*n))).save("shots/probe.png")
    m=mac.Mouse()
    for i,(name,y) in enumerate(hs):
        def press(y=y): m.move(140,y+20); m.button(True); m.button(False)
        root.after(300*i,press)
    root.after(3000,lambda:(print("    scan clicks",clicks,flush=True),os._exit(0)))
root.after(3500,look); root.mainloop()
