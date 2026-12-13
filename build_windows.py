"""Build with the curated Windows runtime and speaker assets described in README."""
from pathlib import Path
import hashlib
import shutil
import subprocess
import sys
import zipfile
import tempfile

src = Path(__file__).resolve().parent
base, deps, tokenizer, output = [Path(a).resolve() for a in sys.argv[1:]]
output.mkdir(parents=True,exist_ok=True)
archive = output/'LocalScribe-0.1.0-Windows-x64.zip'
def digest(p):
    with p.open('rb') as f:
        return hashlib.file_digest(f,'sha256').hexdigest()
if digest(tokenizer) != '0499602714160467f2d68b910651d6216020689f1e016be87a2d0019ee3baeab':
    raise ValueError('tokenizer.json mismatch')
with tempfile.TemporaryDirectory(dir=output) as tmp:
    root=Path(tmp)/'LocalScribe'
    app=root/'app'
    app.mkdir(parents=True)
    ignore=shutil.ignore_patterns('__pycache__','*.pyc','*.pyo','*.log','*.wav','*.mp3','*.srt','*.safetensors','tests','*.npy')
    for name in ['runtime','Licenses','app/sherpa-onnx-pyannote-segmentation-3-0']:
        shutil.copytree(base/name, root/name,ignore=ignore)
    for name in ['psutil','psutil-7.2.2.dist-info']:
        shutil.copytree(deps/name,root/'runtime/Lib/site-packages'/name,ignore=ignore)
    shutil.copy2(base/'app/speaker.onnx',app/'speaker.onnx')
    shutil.copy2(tokenizer,app/'tokenizer.json')
    for name in 'asr.py decoder.py dialogs.py diar.py encoder.py extract.py graph.py improved.py locations.py pipeline.py portable.py predict.py results.py studio.pyw weights.py worker.py'.split():
        shutil.copy2(src/name,app/name)
    (root/'model').mkdir()
    url='https://huggingface.co/TeamUNIVA/qwen3_asr_1.7b_ko/resolve/a8b7485274ac50e80a685f3813489fed475adc5f/model.safetensors?download=true'
    (root/'model'/'여기에 모델 넣기.txt').write_text('model.safetensors 파일을 이 폴더에 넣으세요.\n'+url,encoding='utf-8-sig')
    (root/'시작하기.txt').write_text("""LocalScribe 0.1.0 | Windows x64
1. ZIP 전체를 압축 해제하고 LocalScribe.exe를 실행합니다.
2. 모델 다운로드를 누르고 받은 model.safetensors(약 4.7 GB)를 model 폴더에 넣습니다.
3. 확인 및 시작을 누릅니다. 첫 변환이 끝나면 녹취 화면이 열립니다.
4. 녹음 파일과 언어를 선택하고 AUTO로 시작합니다. 화자 샘플을 듣고 이름을 입력하세요.
5. TXT와 SRT는 기본적으로 녹음 폴더에 저장됩니다. 화자 태그 수정은 새 사본으로 저장됩니다.

Intel GPU와 최신 Intel 그래픽 드라이버가 필요합니다. NPU는 선택 사항입니다.
처음 변환 및 배치별 컴파일에 시간이 걸립니다. 배치 4를 권장합니다.
모델을 받은 후 사용자 드라이브에 10 GiB 이상 확보하세요. 변환본과 캐시는 %LOCALAPPDATA%\\LocalScribe\\0.1에 저장됩니다.
최초 준비 후에는 인터넷 없이 실행할 수 있습니다. 녹취와 화자 구분 결과는 원음과 대조하세요.
실행 오류 시 Microsoft Visual C++ 2015–2022 x64 재배포 패키지 설치 여부를 확인하세요.
모델 직접 다운로드
"""+url,encoding='utf-8-sig')
    (root/'Versions.txt').write_text((base/'Versions.txt').read_text().rstrip()+'\npsutil 7.2.2\n')
    (root/'Third-party.txt').write_text((base/'Third-party.txt').read_text(encoding='utf-8-sig').replace('QwenKO Portable 1.0','LocalScribe 0.1.0').replace('Converted locally','Weights not bundled. Converted locally on first use')+'\npsutil: runtime/Lib/site-packages/psutil-7.2.2.dist-info/LICENSE\n',encoding='utf8')
    subprocess.run([r'C:\Windows\Microsoft.NET\Framework64\v4.0.30319\csc.exe','/nologo','/codepage:65001','/target:winexe','/platform:x64','/out:'+str(root/'LocalScribe.exe'),str(src/'Launch.cs')],check=True)
    with zipfile.ZipFile(archive,'w',zipfile.ZIP_DEFLATED,compresslevel=5) as z:
        for p in sorted(root.rglob('*')):
            if p.is_file():
                if p.stat().st_size>400_000_000 or p.suffix in ('.safetensors','.srt','.mp3','.wav','.npy','.log'):
                    raise ValueError(p)
                z.write(p,p.relative_to(root.parent))
    with zipfile.ZipFile(archive) as z:
        if z.testzip(): raise IOError('ZIP integrity error')
    archive.with_suffix('.zip.sha256').write_text(digest(archive)+'  '+archive.name+'\n',encoding='ascii')
    print(archive,archive.stat().st_size,digest(archive))
