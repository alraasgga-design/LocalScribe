import sys,json,time,traceback
from pathlib import Path
from contextlib import redirect_stdout
from bisect import bisect_right
def emit(*args):
    print(json.dumps(args),file=sys.__stdout__,flush=True)
def stamp(t):
    s,ms=divmod(round(t*1000),1000)
    m,s=divmod(s,60)
    h,m=divmod(m,60)
    return f'{h:02}:{m:02}:{s:02},{ms:03}'
def segments(x,label):
    from faster_whisper.vad import get_speech_timestamps
    chunks=get_speech_timestamps(x,min_silence_duration_ms=1100,speech_pad_ms=240,max_speech_duration_s=24)
    if not chunks and len(x)>1600 and abs(x).max()>0.002:
        chunks=[dict(start=a,end=min(len(x),a+384000)) for a in range(0,len(x),384000)]
    changes=label.changes if label else []
    for chunk in chunks:
        a,b=chunk['start'],chunk['end']
        for end in changes[bisect_right(changes,a):bisect_right(changes,b)]+[b]:
            if end!=b and min(end-a,b-end)<4000:continue
            if end-a>=800:
                yield a,end,label(a/16000,end/16000) if label else None
            a=end
from results import clean,new_pair,write_row
import wave,io,base64
def preview(x,clip):
    a,b=clip
    s=x[int(a*16000):int(b*16000)]
    buf=io.BytesIO()
    with wave.open(buf,'wb') as w:
        w.setparams((1,2,16000,0,'NONE','NONE'))
        w.writeframes((s.clip(-1,1)*32767).astype('<i2').tobytes())
    return base64.b64encode(buf.getvalue()).decode('ascii')
def review(x,path,job):
    from diar import Voices,labeler
    t=time.perf_counter()
    voices=Voices(x,job['speaker_device'],emit)
    requested=job['count']
    if requested>len(voices.d):
        emit('note','지정한 인원보다 발언 구간이 적어 자동으로 추정합니다.')
        requested=-1
    profile=voices.group(requested)
    emit('note',f"화자 분석 {time.perf_counter()-t:.1f}초  ·  {len(profile['profiles'])}명 "+('추정' if requested<0 else '지정'))
    def show():
        emit('review',path.name,profile['profiles'],profile['votes'],profile['count'],len(voices.d))
    show()
    while True:
        line=sys.stdin.readline()
        if not line:raise EOFError('화자 확인 창을 닫았습니다.')
        cmd=json.loads(line)
        if cmd['action']=='cancel':return False
        if cmd['action']=='regroup':
            profile=voices.group(cmd['count'])
            show()
        elif cmd['action']=='play':
            clip=profile['profiles'][cmd['index']]['clips'][cmd['clip']]
            emit('audio',preview(x,clip))
        elif cmd['action']=='accept':
            tags={p['id']:clean(cmd['tags'].get(p['id'],'')) or '화자 '+p['id'] for p in profile['profiles']}
            emit('note','태그 적용  ·  '+' / '.join(dict.fromkeys(tags.values())))
            return labeler(profile['turns'],tags)

def main(job):
    from faster_whisper.audio import decode_audio
    import psutil
    model=None
    for i,name in enumerate(job['paths']):
        path=Path(name).resolve()
        emit('file',i)
        try:
            emit('status','녹음 읽는 중…')
            x=decode_audio(str(path))
            label=review(x,path,job) if job['count'] else None
            if label is False:
                emit('note','현재 파일을 건너뛰었습니다.')
                continue
            if model is None:
                from improved import Lab
                if job['batch']==8 and psutil.virtual_memory().available<3*2**30:
                    raise RuntimeError('배치 8에 필요한 여유 메모리가 부족합니다. 배치 4를 사용하세요.')
                model=Lab(job['device'],emit,job['batch'])
            emit('status','발언 구간 정리 중…')
            t=time.perf_counter()
            spans=list(segments(x,label))
            if not spans:raise ValueError('인식할 음성 구간이 없습니다.')
            files=new_pair(job['dest'] or path.parent,path.stem+'_QwenAUTO'+('_한영' if job['mixed'] else ''))
            n=0
            with files[0].open('x',encoding='utf-8-sig') as txt,files[1].open('x',encoding='utf-8-sig') as srt:
                for (a,b,who),line in model.stream(x,spans,job['mixed'],job['parallel']):
                    if not line:continue
                    n+=1
                    start,end=stamp(a/16000),stamp(b/16000)
                    text=write_row(txt,srt,n,start,end,who,line)
                    emit('line',start[:8],text,b/len(x))
            if not n:raise ValueError('인식된 음성이 없습니다.')
            emit('note',f'전사 {time.perf_counter()-t:.1f}초  ·  음성 인코딩 {model.seconds:.2f}초  ·  문장 생성 {model.gpu:.1f}초')
            emit('note',f'병렬 중첩 {model.overlap:.2f}초  ·  프로세스 최대 RAM {psutil.Process().memory_info().peak_wset/2**30:.2f} GiB')
            emit('saved',*map(str,files))
        except Exception as e:
            traceback.print_exc()
            emit('error',str(e))
        finally:
            x=None
    emit('done')


if __name__=='__main__':
    try:
        with redirect_stdout(sys.stderr):main(json.loads(sys.stdin.readline()))
    except Exception as exc:
        traceback.print_exc()
        emit('fatal',str(exc))
