import tkinter as tk
from tkinter import ttk, filedialog as fd, messagebox as mb
from pathlib import Path
import os,sys,subprocess,threading,queue,json,ctypes
ctypes.windll.user32.SetProcessDPIAware()
r=tk.Tk()
import openvino as ov
available={d.split('.')[0] for d in ov.Core().available_devices}
choices=[d for d in ('NPU','GPU','CPU') if d in available]
r.title('LocalScribe 0.1  |  인터뷰 녹취  ·  Qwen3 AUTO')
r.geometry(f'1060x{max(800,min(1140,r.winfo_screenheight()-130))}')
r.minsize(990,800)
bg='#F1F4F8'; ink='#103D40'; muted='#50647B'; blue='#006962'; white='#FFFFFF'
r.configure(bg=bg)
font='맑은 고딕'
r.option_add('*Font',(font,10))
style=ttk.Style()
style.theme_use('clam')
style.configure('TCombobox',padding=7,arrowsize=14)
style.map('TCombobox',fieldbackground=[('readonly',white)],foreground=[('readonly',ink)])
style.configure('Horizontal.TProgressbar',background='#168578',troughcolor='#DFE7EE',borderwidth=0)
def frame(p,color=white,**kw):
    return tk.Frame(p,bg=color,**kw)
def lab(p,s,size=10,color=ink,bold=False,**kw):
    return tk.Label(p,text=s,bg=p['bg'],fg=color,font=(font,size,'bold' if bold else 'normal'),anchor='w',**kw)
def btn(p,s,fn,primary=False):
    c=blue if primary else '#E9F0FA'
    return tk.Button(p,text=s,command=fn,bg=c,fg=white if primary else '#194572',
        font=(font,10,'bold'),relief='flat',bd=0,padx=15,pady=8,cursor='hand2',
        activebackground='#C9DEF9',activeforeground=ink)
def note(s,tag=''):
    log.configure(state='normal')
    log.insert('end',s+'\n',tag)
    log.see('end')
    log.configure(state='disabled')
def clear():
    log.configure(state='normal')
    log.delete('1.0','end')
    log.configure(state='disabled')
paths=[]; dest=''; proc=None; results=[]; events=queue.Queue()
def select(files=None):
    global paths
    files=files or fd.askopenfilenames(title='인터뷰 녹음 선택',filetypes=[('녹음 및 영상','*.m4a *.mp3 *.wav *.mp4 *.aac *.ogg *.flac *.webm *.wma *.opus *.mov'),('모든 파일','*.*')])
    if not files:return
    paths=list(files)
    filename.config(text=Path(paths[0]).name+(f' 외 {len(paths)-1}개' if len(paths)>1 else ''))
    clear()
    for f in paths:note(Path(f).name,'head')
    status.config(text=f'{len(paths)}개 파일 준비 완료')
    start.config(state='normal')
    bar['value']=0
    reset_results()
def folder():
    global dest
    d=fd.askdirectory(title='녹취록 저장 폴더')
    if d:dest=d;location.config(text=d)
def reset_folder():
    global dest
    dest='';location.config(text='녹음 파일과 같은 폴더')
def reset_results():
    results.clear()
    result.set('저장된 녹취록')
    result['values']=[]
    for b in links:b.config(state='disabled')
def open_result(i):
    try:
        path=Path(results[result.current()][max(i,0)])
        os.startfile(str(path.parent if i<0 else path))
    except OSError as e:mb.showerror('파일 열기',str(e))
def read(p,job):
    try:
        p.stdin.write(json.dumps(job)+'\n');p.stdin.flush()
        for line in p.stdout:
            events.put(json.loads(line))
    except Exception as e:events.put(['fatal',str(e)])
    events.put(['exit',p.wait()])
from dialogs import Review,Editor
review=None
def send(msg):
    global review
    if msg['action'] in ('cancel','accept'):review=None
    try:
        proc.stdin.write(json.dumps(msg)+'\n');proc.stdin.flush()
    except Exception as e:note(str(e),'err')
def save_links(pair):
    results.append(pair);result['values']=[Path(x[0]).name for x in results]
    result.current(len(results)-1)
    for b in links:b.config(state='normal')
    note('저장 완료  '+pair[0],'ok')
def edit(existing=False):
    f=fd.askopenfilename(title='태그를 수정할 Qwen 자막',filetypes=[('Qwen 자막','*.srt')]) if existing or not results else results[result.current()][1]
    if f:
        try:return Editor(r,f,save_links)
        except (OSError,ValueError) as e:mb.showerror('태그 편집',str(e))
def begin():
    global proc,stopped,errors,done
    if not paths or proc:return
    c=people.get().strip().removesuffix('명')
    if c=='AUTO':count=-1
    elif c=='구분 안 함':count=0
    elif c.isdecimal() and 1<=int(c)<=999:count=int(c)
    else:return mb.showwarning('화자 수','참여 인원을 숫자로 입력하거나 목록에서 선택하세요.')
    job=dict(batch=int(batch.get()),parallel=parallel.get(),paths=paths,mixed=language.current()==1,count=count,dest=dest,
             speaker_device=speaker_device.get(),
             device=device.get())
    try:
        proc=subprocess.Popen([str(Path(sys.executable).with_name('python.exe')),'-s','-B','-X','utf8',str(Path(__file__).with_name('worker.py'))],
            stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,text=True,encoding='utf-8',
            creationflags=subprocess.CREATE_NO_WINDOW,env=dict(os.environ,HF_HUB_OFFLINE='1',PYTHONUTF8='1'))
    except OSError as e:return mb.showerror('실행 오류',str(e))
    stopped=done=False;errors=0
    clear();reset_results()
    for w in controls:w.config(state='disabled')
    stop.config(state='normal')
    status.config(text=device.get()+' 준비 중… 첫 실행은 시간이 걸립니다.')
    bar['value']=0
    threading.Thread(target=read,args=(proc,job),daemon=True).start()
    r.after(100,poll)
def cancel():
    global stopped
    if proc and mb.askyesno('녹취 중지','현재 녹취를 중지할까요? 작성된 부분은 파일로 남습니다.'):
        stopped=True;proc.terminate()
def close():
    if proc:cancel()
    if not proc or stopped:
        if review:review.close()
        r.destroy()
def poll():
    global proc,errors,done,idx,review
    while not events.empty():
        kind,*v=events.get()
        if kind=='file':
            idx=v[0];note(f'[{idx+1}/{len(paths)}]  '+Path(paths[idx]).name,'head')
        elif kind=='note':note(v[0],'ok')
        elif kind=='status':status.config(text=v[0])
        elif kind=='line':
            note(v[0]+'    '+v[1]);bar['value']=100*(idx+v[2])/len(paths)
            status.config(text=f'{idx+1}/{len(paths)}  ·  녹취 중    '+v[0])
        elif kind=='saved':save_links(v)
        elif kind=='review':
            status.config(text='화자 확인 대기 중')
            if review:review.update(v[1],v[2],v[3])
            else:review=Review(r,send,*v)
        elif kind=='audio':
            if review:review.audio(v[0])
        elif kind in ('error','fatal'):
            if review:review.close();review=None
            errors+=1;note('오류  '+v[0],'err')
        elif kind=='done':done=True
        elif kind=='exit':
            if review:review.close();review=None
            proc=None
            for w in controls:w.config(state='normal')
            language.config(state='readonly');device.config(state='readonly');speaker_device.config(state='readonly');batch.config(state='readonly');stop.config(state='disabled')
            msg=f'{len(results)}개 완료' + (f'  ·  {errors}개 실패' if errors else '')
            if stopped:msg='중지됨 · 작성된 부분은 저장 폴더에서 확인하세요.'
            elif not done:msg='실행 오류 · 파일과 메모리 상태를 확인하세요.'
            else:bar['value']=100
            status.config(text=msg)
            return
    r.after(100,poll)

top=frame(r,ink,padx=26,pady=8);top.pack(fill='x')
lab(top,'인터뷰 녹취',17,white,True).pack(side='left')
lab(top,'Qwen3 AUTO   ·   예측 배치',10,'#B9D9EE').pack(side='right')
panel=frame(r,padx=20,pady=9);panel.pack(fill='x',padx=22,pady=(9,6))
panel.columnconfigure(1,weight=1)
def title(s,i):lab(panel,s,10,ink,True,width=9).grid(row=i,column=0,sticky='w',pady=8)
title('녹음 파일',0)
filename=lab(panel,'녹음 또는 영상을 선택하세요. 여러 개도 가능합니다.',color=muted,width=20)
filename.grid(row=0,column=1,sticky='ew')
choose=btn(panel,'파일 선택',select);choose.grid(row=0,column=2,sticky='ew')
title('녹취 설정',1)
opts=frame(panel);opts.grid(row=1,column=1,columnspan=2,sticky='ew',pady=5)
language=ttk.Combobox(opts,values=['한국어','한국어 + 영어'],state='readonly',width=13)
language.current(0);language.pack(side='left')
lab(opts,'화자 수',10,ink,True).pack(side='left',padx=(26,10))
people=ttk.Combobox(opts,values=['구분 안 함','AUTO']+[f'{i}명' for i in range(1,13)],width=10)
people.set('AUTO');people.pack(side='left')

title('저장 위치',2)
location=lab(panel,'녹음 파일과 같은 폴더',color=muted,width=20);location.grid(row=2,column=1,sticky='ew')
group=frame(panel);group.grid(row=2,column=2)
change=btn(group,'변경',folder);change.pack(side='left')
reset=btn(group,'기본값',reset_folder);reset.pack(side='left',padx=(5,0))
actions=frame(r,bg);actions.pack(fill='x',padx=22,pady=5)
start=btn(actions,'화자 분석 · 녹취',begin,True);start.pack(side='right');start.config(state='disabled')
stop=btn(actions,'중지',cancel);stop.pack(side='right',padx=8);stop.config(state='disabled')
status=lab(actions,'파일 선택 대기 중',10,muted,True);status.pack(side='left')
bar=ttk.Progressbar(r,maximum=100);bar.pack(fill='x',padx=22,pady=(6,14),ipady=1)
body=frame(r,padx=18,pady=12);body.pack(fill='both',expand=True,padx=22,pady=(0,18))
toolbar=frame(body);toolbar.pack(fill='x')
lab(toolbar,'녹취 미리보기',11,ink,True).pack(side='left')
import_tags=btn(toolbar,'SRT 불러오기',lambda:edit(True));import_tags.pack(side='right')
retag=btn(toolbar,'결과 태그 수정',edit);retag.pack(side='right',padx=8)
bottom=frame(body);bottom.pack(side='bottom',fill='x',pady=(10,0))
links=[]
for name,i in [('폴더 열기',-1),('자막 SRT',1),('원고 TXT',0)]:
    b=btn(bottom,name,lambda n=i:open_result(n));b.pack(side='right',padx=(6,0));links.append(b)
result=ttk.Combobox(bottom,state='readonly',width=13);result.pack(side='left',fill='x',expand=True)
reset_results()
scroll=ttk.Scrollbar(body);scroll.pack(side='right',fill='y',pady=(8,0))
log=tk.Text(body,wrap='word',height=5,width=30,bg='#F6F8FC',fg=ink,relief='flat',padx=12,pady=9,
            spacing3=5,font=(font,10),yscrollcommand=scroll.set)
log.pack(fill='both',expand=True,pady=(8,0));scroll.config(command=log.yview)
for name,color in [('ok','#06735C'),('err','#B73337'),('head',blue)]:log.tag_configure(name,foreground=color)
note('AUTO로 화자를 분석한 뒤 대표 음성을 듣고 이름이나 역할을 입력하세요.')
note('녹취 후에는 결과 태그 수정으로 화자 전체 또는 선택한 발언만 바꿀 수 있습니다.')
title('음성 인코더',3)
devices=frame(panel);devices.grid(row=3,column=1,columnspan=2,sticky='ew',pady=(10,0))
device=ttk.Combobox(devices,values=choices,state='readonly',width=15)
device.current(0);device.pack(side='left')
lab(devices,'화자 분석',10,ink,True).pack(side='left',padx=(22,10))
speaker_device=ttk.Combobox(devices,values=choices,state='readonly',width=15)
speaker_device.current(0);speaker_device.pack(side='left')
title('GPU 배치',4)
labrow=frame(panel);labrow.grid(row=4,column=1,columnspan=2,sticky='ew',pady=(8,0))
batch=ttk.Combobox(labrow,values=['1','2','4','8'],width=5,state='readonly')
batch.set('4');batch.pack(side='left')
parallel=tk.BooleanVar(value=True)
toggle=tk.Checkbutton(labrow,text='다음 묶음 미리 인코딩',variable=parallel,bg=white,fg=ink,activebackground=white,cursor='hand2')
toggle.pack(side='left',padx=(10,6))
lab(labrow,'8은 메모리 사용량이 큽니다',9,muted).pack(side='left')
controls=[import_tags,retag,choose,language,people,device,speaker_device,batch,toggle,change,reset,start]
r.protocol('WM_DELETE_WINDOW',close)
if len(sys.argv)>1:select(sys.argv[1:])
if __name__=='__main__':r.mainloop()
