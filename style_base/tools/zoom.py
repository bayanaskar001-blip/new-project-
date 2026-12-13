import cv2, numpy as np, sys
cap=cv2.VideoCapture(sys.argv[1]); fps=cap.get(5)
frames=[]; i=0
while True:
    ok,f=cap.read()
    if not ok: break
    if i%max(1,int(fps/10))==0: frames.append((i/fps,cv2.cvtColor(cv2.resize(f,(360,640)),cv2.COLOR_BGR2GRAY)))
    i+=1
orb=cv2.ORB_create(1500); bf=cv2.BFMatcher(cv2.NORM_HAMMING,crossCheck=True)
prev=None; cum=1.0
for t,g in frames:
    if prev is not None:
        k1,d1=orb.detectAndCompute(prev,None); k2,d2=orb.detectAndCompute(g,None)
        s=None;n=0
        if d1 is not None and d2 is not None:
            m=bf.match(d1,d2)
            if len(m)>30:
                p1=np.float32([k1[x.queryIdx].pt for x in m]);p2=np.float32([k2[x.trainIdx].pt for x in m])
                M,inl=cv2.estimateAffinePartial2D(p1,p2,ransacReprojThreshold=2)
                if M is not None: s=np.hypot(M[0,0],M[1,0]); n=int(inl.sum()); tx,ty=M[0,2],M[1,2]
        if s is None or n<25: print(f'{t:5.1f} CUT/new shot'); cum=1.0
        else:
            cum*=s; print(f'{t:5.1f} scale_step={s:.4f} cum={cum:.3f} dx={tx:+.1f} dy={ty:+.1f} inl={n}')
    prev=g
