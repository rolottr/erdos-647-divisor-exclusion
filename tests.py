"""Small checks that do not go through the C++ reader, plus malformed-certificate rejection tests."""
from math import gcd,isqrt
from pathlib import Path
import subprocess,sys,tempfile

def check(ok,why):
    if not ok:
        raise ValueError(why)
def direct(x):
    return sum(x%d==0 for d in range(1,x+1))
def pairs(x):
    return 2*sum(x%d==0 for d in range(1,isqrt(x)+1))-(x>0 and isqrt(x)**2==x)
def case(n):
    return max(i+t[i] for i in range(n))
t=[direct(i) for i in range(4097)]
check(t[0]==0 and t[1]==1 and t[24]==8,"values")
for i in range(1,len(t)):
    check(t[i]==pairs(i),"pair count")
    for d in range(1,isqrt(i-1)+1):
        if i%d==0:
            check(2*t[d]<=t[i],"small-divisor bound")
for n in range(1,1025):
    ok=case(n)<=n+2
    shifts=all(t[n-k]<=k+2 for k in range(1,n))
    fail=any(t[n-k]>=k+3 for k in range(1,n))
    check(ok==shifts and ok!=fail,"shift transfer")
check(case(24)==26 and case(25)==32,"boundary")
check(any(t[24-k]>=k+2 for k in range(1,24)),"undetected off-by-one")
check(2*t[2]>t[4],"no square equality counterexample")
print("small direct comparisons 1..4096, shift and maximum 1..1024, equality controls",flush=True)
files=Path("certificate.txt").read_text().splitlines()
header=files[0].split()
check(len(files)==int(header[-1])+1 and len(files)>2,"test inputs")
L=10**23
B=104*10**21
check(header[1:3]==[str(L),str(B)],"base endpoints")
# Every fallback row (n, k, d) is re-checked here against the criterion proved in Lean as
# Barrier.reject: d | n-k, d^2 < n-k and k+3 <= 2*tau(d) imply `not Good n`. Divisor counts
# come from trial division in Python, not from the C++ programs.
def tau(x):
    r=1
    p=2
    while p*p<=x:
        e=0
        while x%p==0:
            x//=p
            e+=1
        r*=e+1
        p+=1 if p==2 else 2
    return r*(2 if x>1 else 1)
cache={}
def row_ok(n,k,d):
    if not (L<n<=B and n%360360==0 and 0<k<n and d>0 and (n-k)%d==0 and d*d<n-k):
        return False
    if d not in cache:
        cache[d]=tau(d)
    return k+3<=2*cache[d]
rows=[tuple(map(int,line.split())) for line in files[1:]]
check(all(row_ok(*r) for r in rows),"fallback rows against Barrier.reject")
check(len({r[0] for r in rows})==len(rows),"distinct fallback rows")
n0,k0,d0=rows[0]
check(not row_ok(n0,k0,d0+1),"corrupt divisor control")
check(not row_ok(n0,2*cache[d0]-2,d0),"corrupt offset control")
print("fallback rows",len(rows),"with",len(cache),"distinct divisors re-validated in Python",flush=True)
# Run all failures through the actual certificate reader.
def change(s,j,v):
    a=s.split()
    a[j]=str(v)
    return ' '.join(a)
def negative(label,rows,expected):
    with tempfile.TemporaryDirectory(dir=".") as home:
        path=Path(home)/"broken.txt"
        path.write_text('\n'.join(rows)+'\n')
        p=subprocess.run([sys.argv[1],str(path)],capture_output=True,text=True,timeout=30)
        check(p.returncode==1 and "REJECT "+expected in p.stderr,label+" "+p.stderr)
        print(label,p.stderr.strip(),flush=True)
negative("lower endpoint",[change(files[0],1,L+1)]+files[1:],"endpoints")
negative("upper endpoint",[change(files[0],2,B-1)]+files[1:],"endpoints")
negative("omitted last row",files[:-1],"missing or oversized field")
def path_order(line):
    n=int(line.split()[0])
    m=360360
    address=[]
    for p in (2,3,2,2,19,17,29,23,31):
        address.append((n//m)%p)
        m*=p
    return address
trim=files.copy()
trim.remove(min(files[1:],key=path_order))
trim[0]=change(files[0],-1,len(trim)-1)
negative("omission with adjusted header",trim,"missing fallback")
negative("duplicate",[files[0],files[2]]+files[2:],"duplicate")
negative("extra row",files+[files[1]],"extra records")
for j,v in [(0,L),(1,0),(2,1),(2,300000000001)]:
    negative("corrupt field "+str(j),[files[0],change(files[1],j,v)]+files[2:],"invalid certificate")
