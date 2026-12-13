from pathlib import Path
import re

def clean(raw):
    tag=' '.join(raw.split())
    if len(tag)>60 or '-->' in tag:raise ValueError('태그는 60자 이내로 입력하고 --> 는 제외하세요.')
    return tag
def new_pair(folder,base):
    for i in range(1,10000):
        name=base+(f'_{i}' if i>1 else '')
        pair=[Path(folder)/(name+ext) for ext in ('.txt','.srt')]
        if not any(p.exists() for p in pair):return pair
    raise FileExistsError('다른 저장 폴더를 선택하세요.')
def write_row(txt,srt,n,start,end,who,text):
    line=(who+'  ' if who else '')+text
    print(f'[{start[:8]}] {line}',file=txt,flush=True)
    print(f'{n}\n{start} --> {end}\n{line}\n',file=srt,flush=True)
    return line
def load_rows(file):
    s=Path(file).read_text(encoding='utf-8-sig').strip()
    rows=[]
    for block in re.split(r'\n\s*\n',s):
        parts=block.split('\n',2)
        if len(parts)!=3 or ' --> ' not in parts[1]:raise ValueError('Qwen에서 저장한 SRT 파일을 선택하세요.')
        a,b=parts[1].split(' --> ',1)
        match=re.match(r'^(.{1,60}?)  (.+)$',parts[2],re.S)
        if not match:raise ValueError('화자 구분이 있는 Qwen SRT 파일이 필요합니다.')
        rows.append([a,b,match[1],match[2]])
    return rows
def save_copy(path,rows):
    path=Path(path)
    files=new_pair(path.parent,path.stem+'_태그')
    with files[0].open('x',encoding='utf-8-sig') as txt,files[1].open('x',encoding='utf-8-sig') as srt:
        for i,(a,b,who,text) in enumerate(rows,1):
            write_row(txt,srt,i,a,b,who,text)
    return files
