# Validasi independen: Newton-Raphson buatan sendiri (bukan pandapower), model pi saluran & trafo.
import numpy as np
SB=1.0; f=50.0
def run(buses, grid_bus, branches, pq):
    # buses: {name: vn_kv}; branches: (a,b,r_pu,x_pu,b_pu_total, max_i_ka, vn_kv, kind)
    names=list(buses); idx={n:i for i,n in enumerate(names)}; n=len(names)
    Y=np.zeros((n,n),complex)
    for a,b,r,x,bs,*_ in branches:
        i,j=idx[a],idx[b]; y=1/(r+1j*x); ysh=1j*bs/2
        Y[i,i]+=y+ysh; Y[j,j]+=y+ysh; Y[i,j]-=y; Y[j,i]-=y
    S=np.zeros(n,complex)
    for b,(p,q) in pq.items(): S[idx[b]]=(p+1j*q)/SB   # injeksi (+ = generasi)
    V=np.ones(n,complex); sl=idx[grid_bus]; pq_i=[i for i in range(n) if i!=sl]
    for it in range(30):
        I=Y@V; Sc=V*np.conj(I); mis=S-Sc
        dP=mis.real[pq_i]; dQ=mis.imag[pq_i]; F=np.r_[dP,dQ]
        if np.abs(F).max()<1e-12: break
        # Jacobian numerik
        th=np.angle(V); m=np.abs(V); J=np.zeros((2*len(pq_i),2*len(pq_i)))
        def fv(th,m):
            v=m*np.exp(1j*th); s=v*np.conj(Y@v); d=S-s; return np.r_[d.real[pq_i],d.imag[pq_i]]
        x0=np.r_[th[pq_i],m[pq_i]]
        for k in range(len(x0)):
            h=1e-7; xp=x0.copy(); xp[k]+=h
            t2=th.copy(); m2=m.copy(); t2[pq_i]=xp[:len(pq_i)]; m2[pq_i]=xp[len(pq_i):]
            J[:,k]=-(fv(t2,m2)-F)/h
        dx=np.linalg.solve(J,F)
        th[pq_i]+=dx[:len(pq_i)]; m[pq_i]+=dx[len(pq_i):]; V=m*np.exp(1j*th)
    return names,idx,V,Y
def report(names,idx,V,branches,buses):
    for nme in names: print(f"  {nme:10s} V={abs(V[idx[nme]]):.4f} pu  {np.degrees(np.angle(V[idx[nme]])):6.2f} deg  {abs(V[idx[nme]])*buses[nme]:.3f} kV")
    tot=0
    for a,b,r,x,bs,imax,vn,kind in branches:
        i,j=idx[a],idx[b]; y=1/(r+1j*x); ysh=1j*bs/2
        Iij=(V[i]-V[j])*y+V[i]*ysh; Iji=(V[j]-V[i])*y+V[j]*ysh
        Sij=V[i]*np.conj(Iij)*SB; Sji=V[j]*np.conj(Iji)*SB; loss=(Sij+Sji).real*1000; tot+=loss
        ib=SB/(np.sqrt(3)*vn)  # kA basis
        ld=max(abs(Iij),abs(Iji))*ib/imax*100 if imax else float('nan')
        print(f"  {kind:6s} {a}-{b}: P={Sij.real:.4f} MW Q={Sij.imag:.4f} MVAr rugi={loss:.3f} kW loading={ld:.1f}%")
    print(f"  total rugi cabang = {tot:.2f} kW")
def line(a,b,vn,L,R,X,C,imax):
    zb=vn**2/SB; return (a,b,R*L/zb,X*L/zb,2*np.pi*f*C*1e-9*L*zb,imax,vn,"line")
def trafo(a,b,vn_lv,sn,vk,vkr):
    z=vk/100*SB/sn; r=vkr/100*SB/sn; x=np.sqrt(z*z-r*r); return (a,b,r,x,0,None,vn_lv,"trafo")
print("Jaringan A (isi_3bus)")
bA={"Bus 1":20,"Bus 2":20,"Bus 3":20}
brA=[line("Bus 1","Bus 2",20,5.0,0.6,0.35,10,0.18),line("Bus 2","Bus 3",20,6.0,0.6,0.35,10,0.18)]
pqA={"Bus 2":(-3.0,-1.0),"Bus 3":(-2.5-0.0+0.5,-0.8)}
bq=run(bA,"Bus 1",brA,pqA); report(*bq[:3],brA,bA)
V=bq[2];Y=bq[3];Sgrid=V[0]*np.conj((Y@V)[0]); print(f"  daya dari grid = {Sgrid.real:.3f} MW")
print("Jaringan B (isi_radial)")
bB={"Bus 110":110,"Bus 1":20,"Bus 2":20,"Bus 3":20}
brB=[trafo("Bus 110","Bus 1",20,25.0,12.0,0.41),line("Bus 1","Bus 2",20,3.0,0.15,0.10,10,0.4),line("Bus 1","Bus 3",20,4.0,0.15,0.10,10,0.4)]
pqB={"Bus 2":(-4.0,-1.2),"Bus 3":(-3.0+1.5,-0.9)}
bq=run(bB,"Bus 110",brB,pqB); report(*bq[:3],brB,bB)
V=bq[2];Y=bq[3];Sgrid=V[0]*np.conj((Y@V)[0]); print(f"  daya dari grid = {Sgrid.real:.3f} MW")
