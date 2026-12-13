# LocalScribe

Windows에서 한국어 및 한영 혼합 인터뷰를 전사하고 화자별로 정리하는 Qwen3 AUTO 실험판입니다. 모델을 준비한 뒤 녹음 처리와 태그 편집은 로컬에서 실행됩니다.

## 설치 전 확인 · 0.1.0

> **Windows x64와 OpenVINO에서 인식하는 Intel GPU가 필요합니다.** CPU만 있거나 NVIDIA·AMD GPU만 있는 PC에서는 이 버전을 실행할 수 없습니다. NPU는 선택 사항입니다. 모델을 받기 전에 ZIP을 풀고 `LocalScribe.exe`를 먼저 실행해 보세요.

처음 실행할 때 모델 준비 화면이 뜨면 GPU 인식 단계는 통과한 것입니다. 실제 전사까지 가능한지는 모델 설치 후 짧은 녹음으로 확인하세요. GPU가 감지되지 않으면 Intel 내장 그래픽 활성화 여부와 그래픽 드라이버를 확인하세요.

| 항목 | 필요한 조건과 권장 설정 |
|---|---|
| 운영체제 | Windows x64 전용입니다. Windows 11 x64를 권장합니다. |
| CPU·GPU | 문장 생성은 Intel GPU에서 FP16으로 실행됩니다. 검증한 성능을 목표로 한다면 Core Ultra 5 338H와 Arc B370 조합을 기준으로 보세요. 다른 세대나 GPU의 호환성과 속도는 검증하지 않았습니다. |
| NPU | 음성 인코딩과 화자 분석을 가속합니다. NPU가 없거나 오류가 나면 두 항목을 GPU 또는 CPU로 설정하세요. 문장 생성에는 여전히 Intel GPU가 필요합니다. |
| 시스템 RAM | 16GB 이상을 권장합니다. 16GB 미만은 검증하지 않았습니다. 다른 앱을 함께 많이 사용한다면 32GB를 고려하세요. |
| 저장 공간 | 모델은 약 4.70GB입니다. 다운로드 후에도 Windows 사용자 폴더가 있는 드라이브에 10GiB 이상 남아 있어야 최초 변환이 시작됩니다. 같은 드라이브에 모두 설치한다면 시작 전 20GB 이상을 권장합니다. 배치를 바꾸면 캐시가 추가됩니다. |
| 첫 테스트 | 1~2분 녹음으로 시작하세요. 검증 환경에서는 배치 4를 사용했습니다. 메모리 부족이나 멈춤이 발생하면 다른 앱을 닫고 배치를 2 또는 1로 낮추세요. |

### 검증 환경과 성능 한계

Windows 11 Pro x64(빌드 26300), Intel Core Ultra 5 338H, Arc B370 내장 GPU(드라이버 32.0.101.8356), Intel AI Boost NPU, RAM 16GB, OpenVINO 2026.5.1에서 확인했습니다. 이 구성은 테스트 기준입니다. 동작 가능한 가장 낮은 사양은 아직 확인하지 못했습니다.

[Intel 공식 사양](https://www.intel.com/content/www/us/en/products/sku/245531/intel-core-ultra-5-processor-338h-18m-cache-up-to-4-70-ghz/specifications.html)의 최대 연산량은 GPU 98 TOPS, NPU 47 TOPS입니다. 두 수치는 INT8 기준이므로 FP16 문장 생성 속도를 예측하거나 호환 여부를 판단하는 기준으로 쓸 수 없습니다.

같은 노트북의 Qwen3 AUTO 실험판에서 **65분 13초짜리 2인 대화의 전사에 3분 24.5초**가 걸렸습니다. 모델 변환·초기 준비, 화자 분석, 태깅 대기는 제외한 단일 사례입니다. 프로세스 최대 RAM 5.98GiB에는 Windows와 다른 앱의 메모리가 포함되지 않습니다.

**성능과 정확도는 보장되지 않습니다.** 전원 설정, 발열, 드라이버, 발화량, 언어 혼용과 겹침에 따라 처리 시간과 결과가 달라집니다. AUTO가 인원을 맞혀도 발언을 잘못 배정할 수 있습니다. 기사나 기록에 인용하기 전에 이름·숫자·발언자를 원음과 대조하세요.

## Windows 배포판 0.1.0

1. [Windows x64 ZIP](https://github.com/alraasgga-design/LocalScribe/releases/download/v0.1.0/LocalScribe-0.1.0-Windows-x64.zip) 전체를 압축 해제합니다.
2. [model.safetensors 다운로드 (4.70 GB)](https://huggingface.co/TeamUNIVA/qwen3_asr_1.7b_ko/resolve/a8b7485274ac50e80a685f3813489fed475adc5f/model.safetensors?download=true) 후 파일 이름을 그대로 유지해 LocalScribe.exe 옆의 model 폴더에 넣습니다.
3. LocalScribe.exe를 실행합니다. 모델을 아직 받지 않았다면 첫 화면의 다운로드 버튼을 사용해도 됩니다. Python은 별도 설치할 필요가 없습니다.

최초 실행 시 파일을 검증하고 FP16으로 변환합니다. 변환본과 배치별 캐시는 `%LOCALAPPDATA%\LocalScribe\0.1`에 남습니다. 실행 파일은 코드 서명되지 않았습니다.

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
- Windows 패키지는 `python build_windows.py BASE DEPS TOKENIZER OUTPUT`으로 생성합니다. BASE에는 검수된 임베디드 Python 3.12 환경(runtime, Tk와 의존성 포함), Licenses, Versions.txt, Third-party.txt 및 app 아래 화자 모델이 필요합니다. DEPS는 psutil 7.2.2 설치 폴더, TOKENIZER는 한국어 모델의 tokenizer.json 경로, OUTPUT은 출력 폴더입니다. .NET Framework 4 x64 C# 컴파일러를 사용합니다. 빌드 입력 파일은 별도 관리합니다.
