# LocalScribe

Windows에서 한국어 및 한영 혼합 인터뷰를 전사하고 화자별로 정리하는 Qwen3 AUTO 실험판입니다. 모델을 준비한 뒤 녹음 처리와 태그 편집은 로컬에서 실행됩니다.

## 사용 방법

1. 녹음을 선택하고 언어와 화자 수를 지정합니다. 인원을 모르면 AUTO를 선택합니다.
2. 분석이 끝나면 예시 음성을 듣고 화자별 이름이나 역할을 입력합니다. 인원이 다르면 직접 입력하고 다시 구분합니다.
3. 전사를 시작해 TXT와 SRT를 저장합니다. 결과 태그 수정에서 특정 발언이나 한 화자 전체를 수정하고 사본으로 저장할 수 있습니다.

AUTO는 여러 군집화 기준으로 인원을 추정합니다. 짧은 맞장구, 겹친 말, 잡음 때문에 인원이나 발화자가 틀릴 수 있습니다. 인용 전에 원음을 확인하세요.

## 개발 환경 구성

Windows x64, Python 3.12 및 Tk, OpenVINO가 인식하는 Intel GPU가 필요합니다. 화자 분석과 음성 인코딩은 NPU를 권장합니다. NPU가 없으면 해당 장치를 CPU 또는 GPU로 바꾸세요. 문장 생성은 GPU 전용입니다.

~~~powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -c "import openvino as ov; print(ov.Core().available_devices)"
~~~

### 모델 준비

가중치는 저장소에서 제외했습니다. 아래 파일을 직접 준비하세요. 최초 변환과 배치별 컴파일 캐시에 수 GB씩 필요합니다.

* [TeamUNIVA Qwen3-ASR-1.7B-KO](https://huggingface.co/TeamUNIVA/qwen3_asr_1.7b_ko/tree/a8b7485274ac50e80a685f3813489fed475adc5f)의 model.safetensors와 tokenizer.json을 assets/model 폴더에 저장합니다. Apache 2.0 모델을 로컬에서 FP16 OpenVINO 형식으로 변환합니다.
* 화자 구분을 사용할 때는 [3D-Speaker](https://github.com/modelscope/3D-Speaker)의 speech_eres2net_base_sv_zh-cn_3dspeaker_16k ONNX 파일을 assets/speaker.onnx로, [sherpa-onnx](https://github.com/k2-fsa/sherpa-onnx/releases/tag/speaker-segmentation-models)의 sherpa-onnx-pyannote-segmentation-3-0 모델을 assets/sherpa-onnx-pyannote-segmentation-3-0/model.onnx로 준비합니다. 각 제공처의 사용 조건을 확인하세요.

~~~powershell
Push-Location assets
..\.venv\Scripts\python.exe ..\encoder.py
..\.venv\Scripts\python.exe ..\decoder.py
Pop-Location
.\.venv\Scripts\python.exe studio.pyw
~~~

기존 변환본을 사용할 경우 LOCALSCRIBE_MODEL 환경변수에 encoder.xml/bin, decoder.xml/bin, emb.npy, model/tokenizer.json이 들어 있는 폴더 경로를 지정하세요. LOCALSCRIBE_SPEAKER는 화자 모델 두 개의 공통 상위 폴더입니다.

## 유지관리

- 변경은 작업 브랜치에서 개발하고 테스트 후 main에 반영합니다. 변경 내역은 [CHANGELOG](CHANGELOG.md)에 기록합니다.
- 모델 없이 실행하는 테스트는 `python -m unittest discover -v`입니다. GPU 검증은 별도로 1인, 2인, 4인 음성과 한영 혼합 설정에서 화자 수, 태그 변경, 저장 및 다시 불러오기를 확인합니다.
- 이슈에는 재현 절차와 기기 및 버전만 기입합니다. 녹음, 전사문, 화자 이름, 개인 경로가 포함된 로그는 첨부하지 마세요.
- 다음 작업은 모델 설치 자동화와 장치 호환성 사전 검사입니다. 현재 버전은 소스 배포판입니다.
