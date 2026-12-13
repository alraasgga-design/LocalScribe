import tkinter as tk
from tkinter import ttk,messagebox as mb
from pathlib import Path
import base64,ctypes
from results import clean,load_rows,save_copy
ink='#112F43'
accent='#006858'
soft='#E5F1F1'
muted='#456277'
font='맑은 고딕'
def button(parent,text,fn,primary=False):
    return tk.Button(parent,text=text,command=fn,relief='flat',bg=accent if primary else soft,fg='white' if primary else ink,font=(font,10,'bold'),padx=12,pady=7,cursor='hand2')
def label(p,text,bold=False,color=ink,size=10,**kw):
    return tk.Label(p,text=text,bg=p['bg'],fg=color,font=(font,size,'bold' if bold else 'normal'),anchor='w',**kw)
def window(r,title):
    w=tk.Toplevel(r,bg='white')
    w.title(title);w.transient(r)
    width=min(1180,r.winfo_screenwidth()-40)
    height=min(1000,r.winfo_screenheight()-120)
    w.geometry(f'{width}x{height}+{(r.winfo_screenwidth()-width)//2}+{(r.winfo_screenheight()-height)//2}')
    w.minsize(min(945,width),min(650,height))
    w.grab_set()
    return w
def panel(p,bg='white',side='top'):
    f=tk.Frame(p,bg=bg,padx=18,pady=10)
    f.pack(fill='x',side=side)
    return f
def length(t):
    m,s=divmod(round(t),60)
    return f'{m:02}:{s:02}'
class Review:
    def __init__(self,r,send,filename,profiles,votes,count,limit):
        self.send=send
        self.r=r
        self.buf=None
        self.w=w=window(r,'Qwen3 AUTO  ·  화자 확인 및 태그')
        w.protocol('WM_DELETE_WINDOW',self.skip)
        top=panel(w,ink)
        label(top,'화자 확인 및 태그',True,'white',15).pack(side='left')
        label(top,filename,False,'#C9E8DE',width=34).pack(side='right')
        self.summary=label(w,'',True,accent,12);self.summary.pack(fill='x',padx=20,pady=(14,2))
        self.detail=label(w,'',False,muted,9);self.detail.pack(fill='x',padx=20)
        ctrl=panel(w)
        label(ctrl,'화자 수',True).pack(side='left')
        self.count=ttk.Combobox(ctrl,values=['AUTO']+[str(i) for i in range(1,min(12,limit)+1)],width=7)
        self.count.pack(side='left',padx=10)
        self.limit=limit
        button(ctrl,'다시 구분',self.regroup).pack(side='left')
        button(ctrl,'재생 중지',self.stop).pack(side='right')
        bottom=panel(w,side='bottom')
        self.confirm=button(bottom,'태그 적용하고 녹취',self.accept,True);self.confirm.pack(side='right')
        button(bottom,'이 파일 건너뛰기',self.skip).pack(side='left')
        label(w,'빈칸은 화자 번호로 표시합니다. 같은 태그를 입력하면 한 화자로 합칩니다.',False,muted,9).pack(side='bottom',anchor='w',padx=18)
        self.feedback=label(w,'',True,accent,9)
        self.feedback.pack(side='bottom',anchor='w',padx=18)
        area=tk.Frame(w,bg='white')
        area.pack(fill='both',expand=True,padx=16,pady=8)
        self.canvas=c=tk.Canvas(area,bg='white',highlightthickness=0)
        bar=ttk.Scrollbar(area,command=c.yview)
        c.configure(yscrollcommand=bar.set)
        bar.pack(side='right',fill='y');c.pack(side='left',fill='both',expand=True)
        self.table=tk.Frame(c,bg='white')
        win=c.create_window(0,0,window=self.table,anchor='nw')
        self.table.bind('<Configure>',lambda e:c.configure(scrollregion=c.bbox('all')))
        c.bind('<Configure>',lambda e:c.itemconfig(win,width=e.width))
        w.bind('<MouseWheel>',lambda e:c.yview_scroll(-int(e.delta/120),'units'))
        self.update(profiles,votes,count)
    def update(self,profiles,votes,count):
        self.stop()
        self.profiles=profiles
        self.count.set('AUTO' if count<0 else str(count))
        agreement=votes.count(len(profiles))
        self.summary.config(text=f"AUTO 추정  {len(profiles)}명   ·   기준 {len(votes)}개 중 {agreement}개 일치" if count<0 else f'직접 지정  {count}명')
        self.detail.config(text=('추정 범위 '+str(min(votes))+'~'+str(max(votes))+'명   ·   ' if min(votes)!=max(votes) else '')+'짧은 발언과 겹치는 목소리는 구분이 어려울 수 있습니다. 대표 음성을 확인하세요.')
        self.feedback.config(text='발언 시간과 비율은 감지된 음성 구간 기준입니다.')
        for widget in self.table.winfo_children():widget.destroy()
        self.entries={}
        self.table.columnconfigure(2,weight=1)
        total=sum(p['seconds'] for p in profiles)
        for i,txt in enumerate(['번호','시간 · 비율','이름 또는 역할','대표 음성']):
            label(self.table,txt,True,muted,9).grid(row=0,column=i,sticky='w',padx=8,pady=6)
        for j,p in enumerate(profiles):
            row=j+1
            key=p['id']
            label(self.table,'화자 '+key,True).grid(row=row,column=0,padx=8,sticky='w')
            label(self.table,f"{length(p['seconds'])}  ·  {p['seconds']/total:.1%}",False,muted,9).grid(row=row,column=1,sticky='w',padx=8)
            entry=tk.Entry(self.table,bg='#F3F7FB',relief='solid',bd=1,fg=ink,width=12,font=(font,11))
            entry.grid(row=row,column=2,ipady=7,pady=9,padx=8,sticky='ew')
            self.entries[key]=entry
            samples=tk.Frame(self.table,bg='white')
            samples.grid(row=row,column=3,sticky='w')
            for k,(a,b) in enumerate(p['clips']):
                button(samples,'▶ '+length(a),lambda i=j,l=k:self.listen(i,l)).pack(side='left',padx=3)
        self.canvas.yview_moveto(0)
        self.confirm.config(state='normal')
    def regroup(self):
        value=self.count.get().strip().upper().removesuffix('명')
        if value=='AUTO':count=-1
        elif value.isdecimal() and 1<=int(value)<=self.limit:count=int(value)
        else:return mb.showwarning('화자 수',f'AUTO 또는 1~{self.limit} 사이의 수를 입력하세요.',parent=self.w)
        if any(e.get().strip() for e in self.entries.values()) and not mb.askyesno('다시 구분','화자 번호가 바뀔 수 있어 입력한 태그가 초기화됩니다. 계속할까요?',parent=self.w):return
        self.stop()
        self.confirm.config(state='disabled')
        self.send(dict(action='regroup',count=count))
    def listen(self,j,k):
        self.feedback.config(text='화자 '+self.profiles[j]['id']+'  ·  '+length(self.profiles[j]['clips'][k][0])+' 부분')
        self.send(dict(action='play',index=j,clip=k))
    def audio(self,encoded):
        self.stop()
        self.buf=ctypes.create_string_buffer(base64.b64decode(encoded))
        if not ctypes.windll.winmm.PlaySoundW(ctypes.cast(self.buf,ctypes.c_void_p),None,7):
            self.feedback.config(text='재생하지 못했습니다. 오디오 출력 장치를 확인하세요.')
    def stop(self):
        if self.buf is not None:
            ctypes.windll.winmm.PlaySoundW(None,None,0)
            self.buf=None
    def close(self):
        self.stop()
        self.w.destroy()
    def skip(self):
        self.close()
        self.send(dict(action='cancel'))
    def accept(self):
        try:tags={k:clean(e.get()) or '화자 '+k for k,e in self.entries.items()}
        except ValueError as e:return mb.showerror('태그',str(e),parent=self.w)
        if len(set(tags.values()))<len(tags) and not mb.askyesno('태그 확인','같은 이름을 한 화자로 합칠까요?',parent=self.w):return
        self.close()
        self.send(dict(action='accept',tags=tags))

class Editor:
    def __init__(self,r,path,callback):
        self.path=Path(path)
        self.rows=load_rows(path)
        self.callback=callback
        self.w=w=window(r,'Qwen3 AUTO  ·  녹취 후 태그 수정')
        title=panel(w,ink)
        label(title,'태그 수정',True,'white',14).pack(side='left')
        label(title,self.path.name,False,'#C9E8DE',width=40).pack(side='right')
        label(w,'발언을 선택하고 새 이름을 입력한 뒤 적용 범위를 선택하세요.',False,muted).pack(anchor='w',padx=18,pady=10)
        bottom=panel(w,side='bottom')
        button(bottom,'새 TXT · SRT 저장',self.save,True).pack(side='right')
        button(bottom,'실행 취소',self.undo).pack(side='left')
        self.info=label(bottom,'원본은 유지됩니다.',False,muted,9)
        self.info.pack(side='left',padx=12)
        c=panel(w,side='bottom')
        label(c,'새 태그',True).pack(side='left')
        self.entry=ttk.Combobox(c,width=14)
        self.entry.pack(side='left',padx=12)
        button(c,'선택 발언에 적용',lambda:self.apply(False)).pack(side='left',padx=4)
        button(c,'같은 화자 전체 변경',lambda:self.apply(True)).pack(side='left',padx=4)
        a=tk.Frame(w,bg='white');a.pack(fill='both',expand=True,padx=18)
        style=ttk.Style(w)
        style.configure('Tags.Treeview',rowheight=42,font=(font,10))
        t=self.tree=ttk.Treeview(a,columns=('time','tag','line'),show='headings',style='Tags.Treeview',selectmode='extended')
        for key,name,width in [('time','시각',140),('tag','화자 태그',200),('line','발언 내용',500)]:
            t.heading(key,text=name);t.column(key,width=width,stretch=key=='line')
        scroll=ttk.Scrollbar(a,command=t.yview)
        t.config(yscrollcommand=scroll.set)
        scroll.pack(side='right',fill='y');t.pack(fill='both',expand=True)
        self.history=[]
        self.refresh()
        t.selection_set('0')
        t.bind('<<TreeviewSelect>>',self.select)
        self.select()
    def select(self,*_):
        items=self.tree.selection()
        if items:self.entry.set(self.rows[int(items[0])][2])
    def refresh(self):
        self.entry.config(values=list(dict.fromkeys(r[2] for r in self.rows)))
        for i,(a,b,tag,text) in enumerate(self.rows):
            values=(a[:8],tag,text.replace('\n',' '))
            if self.tree.exists(str(i)):self.tree.item(str(i),values=values)
            else:self.tree.insert('','end',iid=str(i),values=values)
    def apply(self,bulk):
        try:new=clean(self.entry.get())
        except ValueError as e:return mb.showwarning('태그',str(e),parent=self.w)
        sel=list(map(int,self.tree.selection()))
        if not sel or not new:return mb.showwarning('태그','발언을 선택하고 새 태그를 입력하세요.',parent=self.w)
        old={self.rows[i][2] for i in sel}
        if bulk and len(old)!=1:return mb.showwarning('태그','한 화자의 발언을 선택하세요.',parent=self.w)
        if bulk:sel=[i for i,r in enumerate(self.rows) if r[2] in old]
        self.history.append([(i,self.rows[i][2]) for i in sel])
        for i in sel:self.rows[i][2]=new
        self.info.config(text=f'{len(sel)}개 변경 · 저장 전')
        self.refresh()
    def undo(self):
        if self.history:
            for i,old in self.history.pop():self.rows[i][2]=old
            self.refresh();self.select()
            self.info.config(text='마지막 수정 취소')
    def save(self):
        try:files=save_copy(self.path,self.rows)
        except OSError as e:return mb.showerror('저장 실패',str(e),parent=self.w)
        self.w.destroy()
        self.callback([str(p) for p in files])
