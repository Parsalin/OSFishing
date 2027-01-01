"""How a held tool points, from the animation's own arm pose: finds HOLD_ROT and HOLD_POS for GatherTool.lsl.
Matched what was seen in-world for the minnow net. Needs numpy; Blender's Python has it. Run from the repo root."""
import sys,math; sys.path.insert(0,'lsl/Animations')
import make_animations as m, numpy as np
def handR(p):
    q=m.pose_quats(p); wr={}
    for n,par,o,_ in m.SKEL: wr[n]=q[n] if par is None else m.qmul(wr[par],q[n])
    R=np.array(m.qmat(wr['rHand'])); P=np.array([[0,1,0],[0,0,1],[1,0,0]],float)  # SL(x fwd,y left,z up)->bvh
    return P.T@R@P
def rz(a):a=math.radians(a);return np.array([[math.cos(a),-math.sin(a),0],[math.sin(a),math.cos(a),0],[0,0,1]])
def ry(a):a=math.radians(a);return np.array([[math.cos(a),0,math.sin(a)],[0,1,0],[-math.sin(a),0,math.cos(a)]])
def rx(a):a=math.radians(a);return np.array([[1,0,0],[0,math.cos(a),-math.sin(a)],[0,math.sin(a),math.cos(a)]])
def eul(M): # llEuler2Rot is Rx*Ry*Rz as matrices (measured in-world with the straw hat)
    return [round(math.degrees(v),1) for v in(math.atan2(-M[1,2],M[2,2]),math.asin(M[0,2]),math.atan2(-M[0,1],M[0,0]))]
idle=handR(m.anim_net_idle()[0][1]); sw=[handR(p) for _,p in m.anim_net_sweep()]
f=lambda v:[round(float(x),2) for x in v]
show=lambda L:(f(idle@L@[0,-1,0]),f(idle@L@[0,0,1]))
print('now: hoop dir, opening',show(rz(65)))
for t in (20,35,50):
    best=max(range(-180,180,5),key=lambda r:(idle@rz(t)@ry(r)@[0,0,1])[2]); L=rz(t)@ry(best)
    print(t,'roll',best,'hoop,open',show(L),'euler',eul(L)); 
    print('   sweep hoop/open z:',[(f(R@L@[0,-1,0]),round(float((R@L@[0,0,1])[2]),2)) for R in sw[2:7]])
    palm=np.array([0,0,-.015]); g=np.array([0,.2,.06]); print('   pos',f(palm-L@g), [round(float(x),3) for x in palm-L@g])
