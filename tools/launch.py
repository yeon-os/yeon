"""Compare ways of starting the test machine and count the stalls.

    python tools/launch.py service direct service direct

"service" is VBoxManage startvm, "direct" is VBoxHeadless. Turn the serial port
on first and off afterwards. Run in the project folder.
"""
import os,sys,time,subprocess,ctypes; sys.path.insert(0,'tools'); import vm, film
from ctypes import wintypes as w
from PIL import Image
V=vm.VBM; H=V.replace('VBoxManage','VBoxHeadless'); k=ctypes.WinDLL('kernel32',use_last_error=True)
k.GetCurrentProcess.restype=w.HANDLE; k.SetProcessAffinityMask.argtypes=[w.HANDLE,ctypes.c_size_t]
def aff(m): assert k.SetProcessAffinityMask(k.GetCurrentProcess(),m)
def sh(*a): return subprocess.run([V,*a],capture_output=True,text=True).stdout
MASK={'direct':0xFFFF,'service':0xFFFF}
res={n:[] for n in MASK}
def prio(): return ' '.join(subprocess.run(['powershell','-NoProfile','-c',"Get-CimInstance Win32_Process -Filter \"Name like 'VBox%'\" | % { $_.Name.Replace('.exe','')+'='+$_.Priority }"],capture_output=True,text=True).stdout.split()); res={n:[] for n in MASK}
sh('controlvm',vm.VM,'poweroff'); time.sleep(3)
for n in sys.argv[1:]:
    if os.path.exists('out/s.png'): os.remove('out/s.png')
    try: open('out/serial.log','w').close()
    except OSError: pass
    aff(MASK[n]); t=time.time(); p=subprocess.Popen([H,'--startvm',vm.VM,'--vrde','off'] if n=='direct' else [V,'startvm',vm.VM,'--type','headless'],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL); time.sleep(3); pr=prio(); aff(0xFFFF); login=None
    while time.time()-t<170:
        time.sleep(1.5)
        if time.time()-t<9: continue
        sh('controlvm',vm.VM,'screenshotpng','out/s.png')
        try: im=Image.open('out/s.png').convert('RGB')
        except OSError: continue
        if film.colorful(im) and not film.menu_bar(im): login=round(time.time()-t,1); break
    if login:
        try: vm.main('type','systemd-analyze | head -n 1 | sudo tee /dev/ttyS0'); time.sleep(3)
        except Exception: pass
    print(time.strftime('%H:%M:%S',time.localtime(t)),n,login,pr,open('out/serial.log',errors='replace').read().strip()[-68:],flush=True); res[n].append(login or 0)
    sh('controlvm',vm.VM,'poweroff'); p.wait(30); time.sleep(3)
for n,v in res.items(): g=[x for x in v if x]; print(n,v,'stalled',len(v)-len(g),'mean of others',round(sum(g)/max(len(g),1),1))
