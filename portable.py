"""Windows portable edition. No automatic network requests."""
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import tkinter as tk
from tkinter import messagebox, ttk
import webbrowser

APP = Path(__file__).resolve().parent
HOME = APP.parent
WEIGHT = HOME / 'model' / 'model.safetensors'
TOKEN = APP / 'tokenizer.json'
CACHE = Path(os.environ['LOCALAPPDATA']) / 'LocalScribe' / '0.1'
MODEL = CACHE / 'fp16'
SHA = 'eceffd53d29eba47f68da83c3c5efb312c356ceea1721b8b5129e6e1f43e49dc'
URL = 'https://huggingface.co/TeamUNIVA/qwen3_asr_1.7b_ko/resolve/a8b7485274ac50e80a685f3813489fed475adc5f/model.safetensors?download=true'
FILES = ['encoder.xml','encoder.bin','decoder.xml','decoder.bin','emb.npy','model/tokenizer.json']
PY = str(Path(sys.executable).with_name('python.exe'))

def ready():
    try:
        record = json.loads((MODEL/'ready.json').read_text())
        return record['sha'] == SHA and all((MODEL/f).stat().st_size == record[f] > 0 for f in FILES)
    except (OSError, ValueError, KeyError, TypeError):
        return False

def prepare(update):
    if ready():
        return
    if WEIGHT.stat().st_size != 4698521600:
        raise ValueError('모델 크기가 다릅니다. 다운로드가 끝났는지 확인하세요.')
    CACHE.mkdir(parents=True, exist_ok=True)
    if shutil.disk_usage(CACHE).free < 10 * 2**30:
        raise ValueError('사용자 폴더가 있는 드라이브에 10 GiB 이상 여유 공간을 확보하세요.')
    update('1 / 3    모델 무결성 확인 중')
    with WEIGHT.open('rb') as f:
        if hashlib.file_digest(f, 'sha256').hexdigest() != SHA:
            raise ValueError('지원하는 모델과 다릅니다. 다운로드 버튼에서 원본을 다시 받아 주세요.')
    with tempfile.TemporaryDirectory(dir=CACHE) as folder:
        stage = Path(folder)
        (stage/'model').mkdir()
        shutil.copyfile(TOKEN, stage/'model/tokenizer.json')
        for script, title in [('encoder','2 / 3    음성 인코더 변환 중'),('decoder','3 / 3    문장 생성 모델 변환 중')]:
            update(title)
            proc = subprocess.run([PY,'-E','-s','-B','-X','utf8',str(APP/(script+'.py'))],
                cwd=stage, env=dict(os.environ, LOCALSCRIBE_WEIGHTS=str(WEIGHT)),
                capture_output=True, creationflags=subprocess.CREATE_NO_WINDOW)
            if proc.returncode:
                raise RuntimeError(title+' 오류 '+str(proc.returncode)+'\n'+proc.stderr.decode('utf8','replace')[-450:])
        sizes = {f:(stage/f).stat().st_size for f in FILES}
        (MODEL/'model').mkdir(parents=True,exist_ok=True)
        for name in FILES:
            os.replace(stage/name, MODEL/name)
        (MODEL/'ready.json').write_text(json.dumps(dict(sizes,sha=SHA)))
    if not ready():
        raise RuntimeError('변환 파일 확인 실패')

def configure():
    os.environ.update(LOCALSCRIBE_MODEL=str(MODEL), LOCALSCRIBE_CACHE=str(CACHE),
                      LOCALSCRIBE_SPEAKER=str(APP))

def main():
    import threading, queue, runpy
    root = tk.Tk()
    root.withdraw()
    root.title('LocalScribe 0.1  |  시작하기')
    try:
        import openvino as ov
        if not any(d.split('.')[0]=='GPU' for d in ov.Core().available_devices):
            raise RuntimeError('OpenVINO에서 Intel GPU를 찾지 못했습니다. Intel 그래픽 드라이버를 확인하세요. 이 버전은 문장 생성에 GPU가 필요합니다.')
        if not ready():
            root.resizable(False,False)
            panel = tk.Frame(root, bg='white', padx=28, pady=26)
            panel.pack()
            def label(text,size=10,color='#384D55'):
                w=tk.Label(panel,text=text,bg='white',fg=color,font=('맑은 고딕',size),justify='left')
                w.pack(anchor='w',pady=5)
                return w
            label('LocalScribe   /   0.1',11,'#007560')
            label('한국어 음성 모델 준비',17,'#123C3A')
            label('TeamUNIVA Qwen3-ASR-1.7B-KO  ·  4.70 GB\nmodel.safetensors 파일을 model 폴더에 넣어 주세요.\n처음 한 번만 변환합니다. 완료되면 녹취 화면이 열립니다.')
            status=label('모델 파일 대기 중',11,'#007560')
            bar=ttk.Progressbar(panel,mode='indeterminate',length=430)
            bar.pack(fill='x',pady=10)
            row=tk.Frame(panel,bg='white')
            row.pack(fill='x')
            events=queue.Queue()
            def work():
                try:
                    prepare(events.put)
                    events.put(True)
                except Exception as exc:
                    events.put(exc)
            def check():
                try:
                    item=events.get_nowait()
                except queue.Empty:
                    root.after(120,check)
                    return
                if item is True:
                    root.quit()
                    return
                if isinstance(item,Exception):
                    status.config(text='준비 실패  ·  파일 확인 후 다시 시도하세요.')
                    bar.stop()
                    start.config(state='normal')
                    root.protocol('WM_DELETE_WINDOW',root.destroy)
                    messagebox.showerror('모델 준비 오류',str(item),parent=root)
                    return
                status.config(text=item)
                root.after(120,check)
            def begin():
                if not WEIGHT.is_file():
                    status.config(text='model 폴더에서 model.safetensors를 찾지 못했습니다.')
                    return
                start.config(state='disabled')
                root.protocol('WM_DELETE_WINDOW',lambda:messagebox.showinfo('모델 준비','변환이 끝날 때까지 기다려 주세요.'))
                bar.start()
                threading.Thread(target=work,daemon=True).start()
                check()
            ttk.Button(row,text='모델 다운로드 ↗',command=lambda:webbrowser.open(URL)).pack(side='left')
            ttk.Button(row,text='model 폴더 열기',command=lambda:os.startfile(WEIGHT.parent)).pack(side='left',padx=8)
            start=ttk.Button(row,text='확인 및 시작',command=begin)
            start.pack(side='right')
            root.deiconify()
            if WEIGHT.is_file():
                root.after(100,begin)
            root.mainloop()
            if not ready():
                return
        root.destroy()
        configure()
        runpy.run_path(str(APP/'studio.pyw'),run_name='__main__')
    except Exception as exc:
        messagebox.showerror('LocalScribe',str(exc))
        sys.exit(1)

if __name__=='__main__':
    main()
